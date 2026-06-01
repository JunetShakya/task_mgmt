from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import RoleName, TaskStatus, VALID_STATUS_TRANSITIONS
from app.core.exceptions import (
    BadRequestException,
    ForbiddenException,
    NotFoundException,
    UnprocessableEntityException,
)
from app.models.task import Task
from app.models.user import User
from app.schemas.task import (
    TaskAssignRequest,
    TaskCreateRequest,
    TaskFilterParams,
    TaskStatusUpdateRequest,
    TaskUpdateRequest,
)
from app.services.user_service import UserService


class TaskService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    async def get_by_id(self, task_id: int) -> Task | None:
        result = await self.db.execute(select(Task).where(Task.id == task_id))
        return result.scalar_one_or_none()

    async def get_or_404(self, task_id: int) -> Task:
        task = await self.get_by_id(task_id)
        if task is None:
            raise NotFoundException("Task")
        return task

    def _build_base_query(self, actor: User, filters: TaskFilterParams) -> select:
        role = actor.role.name

        query = select(Task)

        # Scope by role
        if role == RoleName.USER.value:
            query = query.where(Task.assigned_to == actor.id)
        elif role == RoleName.MANAGER.value:
            query = query.where(
                or_(Task.assigned_to == actor.id, Task.created_by == actor.id)
            )
        # ADMIN: no additional scoping

        # Optional filters
        if filters.status:
            query = query.where(Task.status == filters.status)
        if filters.assigned_to and role == RoleName.ADMIN.value:
            query = query.where(Task.assigned_to == filters.assigned_to)
        if filters.search:
            query = query.where(Task.title.ilike(f"%{filters.search}%"))

        return query.order_by(Task.created_at.desc())

    async def list_tasks(self, actor: User, filters: TaskFilterParams) -> tuple[list[Task], int]:
        from sqlalchemy import func

        query = self._build_base_query(actor, filters)

        # Count
        count_result = await self.db.execute(
            select(func.count()).select_from(query.subquery())
        )
        total = count_result.scalar_one()

        # Page
        offset = (filters.page - 1) * filters.page_size
        result = await self.db.execute(query.offset(offset).limit(filters.page_size))
        tasks = list(result.scalars().all())

        return tasks, total

    # ------------------------------------------------------------------
    # Mutations
    # ------------------------------------------------------------------

    async def create_task(self, actor: User, data: TaskCreateRequest) -> Task:
        if actor.role.name not in (RoleName.ADMIN.value, RoleName.MANAGER.value):
            raise ForbiddenException("Only ADMIN or MANAGER can create tasks.")

        if data.assigned_to:
            await self._validate_assignee(data.assigned_to)

        task = Task(
            title=data.title,
            description=data.description,
            due_date=data.due_date,
            assigned_to=data.assigned_to,
            created_by=actor.id,
            status=TaskStatus.PENDING,
        )
        self.db.add(task)
        await self.db.flush()
        await self.db.refresh(task, ["assignee", "creator"])
        return task

    async def update_task(self, actor: User, task_id: int, data: TaskUpdateRequest) -> Task:
        task = await self.get_or_404(task_id)
        self._assert_can_update(actor, task)

        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(task, field, value)

        self.db.add(task)
        await self.db.flush()
        await self.db.refresh(task, ["assignee", "creator"])
        return task

    async def update_status(
        self, actor: User, task_id: int, data: TaskStatusUpdateRequest
    ) -> Task:
        task = await self.get_or_404(task_id)

        # Permission check
        role = actor.role.name
        if role == RoleName.USER.value and task.assigned_to != actor.id:
            raise ForbiddenException("You can only update the status of tasks assigned to you.")
        if role == RoleName.MANAGER.value:
            if task.assigned_to != actor.id and task.created_by != actor.id:
                raise ForbiddenException(
                    "Managers can only update tasks they created or are assigned to."
                )

        # Status transition validation
        allowed = VALID_STATUS_TRANSITIONS.get(task.status, set())
        if data.status not in allowed:
            raise UnprocessableEntityException(
                f"Cannot transition from '{task.status.value}' to '{data.status.value}'. "
                f"Allowed: {[s.value for s in allowed] or 'none (terminal state)'}."
            )

        task.status = data.status
        self.db.add(task)
        await self.db.flush()
        await self.db.refresh(task, ["assignee", "creator"])
        return task

    async def assign_task(self, actor: User, task_id: int, data: TaskAssignRequest) -> Task:
        if actor.role.name not in (RoleName.ADMIN.value, RoleName.MANAGER.value):
            raise ForbiddenException("Only ADMIN or MANAGER can assign tasks.")

        task = await self.get_or_404(task_id)

        # MANAGER can only assign tasks they created
        if actor.role.name == RoleName.MANAGER.value and task.created_by != actor.id:
            raise ForbiddenException("Managers can only assign tasks they created.")

        await self._validate_assignee(data.assigned_to)
        task.assigned_to = data.assigned_to

        self.db.add(task)
        await self.db.flush()
        await self.db.refresh(task, ["assignee", "creator"])
        return task

    async def delete_task(self, actor: User, task_id: int) -> None:
        if actor.role.name != RoleName.ADMIN.value:
            raise ForbiddenException("Only ADMIN can delete tasks.")
        task = await self.get_or_404(task_id)
        await self.db.delete(task)
        await self.db.flush()

    async def get_task_for_actor(self, actor: User, task_id: int) -> Task:
        """Retrieve a single task, scoped by actor's role."""
        task = await self.get_or_404(task_id)
        role = actor.role.name

        if role == RoleName.USER.value and task.assigned_to != actor.id:
            raise ForbiddenException("You do not have access to this task.")
        if role == RoleName.MANAGER.value:
            if task.assigned_to != actor.id and task.created_by != actor.id:
                raise ForbiddenException("You do not have access to this task.")
        # ADMIN: unrestricted

        return task

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _assert_can_update(self, actor: User, task: Task) -> None:
        role = actor.role.name
        if role == RoleName.ADMIN.value:
            return
        if role == RoleName.MANAGER.value:
            if task.assigned_to != actor.id and task.created_by != actor.id:
                raise ForbiddenException(
                    "Managers can only update tasks they created or are assigned to."
                )
            return
        raise ForbiddenException(
            "USERs cannot update task fields directly. Use the status endpoint instead."
        )

    async def _validate_assignee(self, user_id: int) -> User:
        user_service = UserService(self.db)
        user = await user_service.get_by_id(user_id)
        if user is None:
            raise BadRequestException(f"Assignee with id={user_id} does not exist.")
        if not user.is_active:
            raise BadRequestException(f"Cannot assign to a deactivated user (id={user_id}).")
        return user
