import math
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import TaskStatus
from app.db.session import get_db
from app.schemas.common import MessageResponse, PaginatedResponse, PaginationMeta
from app.schemas.task import (
    TaskAssignRequest,
    TaskCreateRequest,
    TaskFilterParams,
    TaskResponse,
    TaskStatusUpdateRequest,
    TaskUpdateRequest,
)
from app.services.task_service import TaskService
from app.utils.deps import CurrentUser

router = APIRouter(prefix="/tasks", tags=["Tasks"])


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a task (ADMIN / MANAGER)",
)
async def create_task(
    payload: TaskCreateRequest,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TaskResponse:
    service = TaskService(db)
    task = await service.create_task(current_user, payload)
    return TaskResponse.model_validate(task)


@router.get(
    "",
    response_model=PaginatedResponse[TaskResponse],
    summary="List tasks (scoped by role)",
)
async def list_tasks(
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    status: TaskStatus | None = Query(None),
    assigned_to: int | None = Query(None),
    search: str | None = Query(None, max_length=255),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> PaginatedResponse[TaskResponse]:
    filters = TaskFilterParams(
        status=status,
        assigned_to=assigned_to,
        search=search,
        page=page,
        page_size=page_size,
    )
    service = TaskService(db)
    tasks, total = await service.list_tasks(current_user, filters)

    return PaginatedResponse(
        data=[TaskResponse.model_validate(t) for t in tasks],
        meta=PaginationMeta(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=max(1, math.ceil(total / page_size)),
        ),
    )


@router.get(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Get a task by ID (scoped by role)",
)
async def get_task(
    task_id: int,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TaskResponse:
    service = TaskService(db)
    task = await service.get_task_for_actor(current_user, task_id)
    return TaskResponse.model_validate(task)


@router.patch(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Update task fields (ADMIN / MANAGER)",
)
async def update_task(
    task_id: int,
    payload: TaskUpdateRequest,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TaskResponse:
    service = TaskService(db)
    task = await service.update_task(current_user, task_id, payload)
    return TaskResponse.model_validate(task)


@router.patch(
    "/{task_id}/status",
    response_model=TaskResponse,
    summary="Update task status (all roles, with permission checks)",
)
async def update_task_status(
    task_id: int,
    payload: TaskStatusUpdateRequest,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TaskResponse:
    service = TaskService(db)
    task = await service.update_status(current_user, task_id, payload)
    return TaskResponse.model_validate(task)


@router.patch(
    "/{task_id}/assign",
    response_model=TaskResponse,
    summary="Assign a task to a user (ADMIN / MANAGER)",
)
async def assign_task(
    task_id: int,
    payload: TaskAssignRequest,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TaskResponse:
    service = TaskService(db)
    task = await service.assign_task(current_user, task_id, payload)
    return TaskResponse.model_validate(task)


@router.delete(
    "/{task_id}",
    response_model=MessageResponse,
    summary="Delete a task (ADMIN only)",
)
async def delete_task(
    task_id: int,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    service = TaskService(db)
    await service.delete_task(current_user, task_id)
    return MessageResponse(message="Task deleted successfully.")
