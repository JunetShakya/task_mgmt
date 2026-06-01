from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import RoleName
from app.core.exceptions import ConflictException, NotFoundException
from app.core.security import hash_password
from app.models.user import User
from app.schemas.user import UserRegisterRequest, UserUpdateRequest
from app.services.role_service import RoleService


class UserService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, user_id: int) -> User | None:
        result = await self.db.execute(
            select(User).where(User.id == user_id).options(selectinload(User.role))
        )
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        result = await self.db.execute(
            select(User).where(User.email == email.lower()).options(selectinload(User.role))
        )
        return result.scalar_one_or_none()

    async def list_users(self) -> list[User]:
        result = await self.db.execute(
            select(User).options(selectinload(User.role)).order_by(User.id)
        )
        return list(result.scalars().all())

    async def register(self, data: UserRegisterRequest) -> User:
        existing = await self.get_by_email(data.email)
        if existing:
            raise ConflictException("A user with this email already exists.")

        role_service = RoleService(self.db)
        default_role = await role_service.get_by_name(RoleName.USER)
        if default_role is None:
            raise RuntimeError("Default USER role is not seeded. Contact an administrator.")

        user = User(
            full_name=data.full_name,
            email=data.email.lower(),
            hashed_password=hash_password(data.password),
            role_id=default_role.id,
        )
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user, ["role"])
        return user

    async def create_admin(
        self, full_name: str, email: str, password: str
    ) -> User:
        """Used during application startup to seed the first admin."""
        existing = await self.get_by_email(email)
        if existing:
            return existing

        role_service = RoleService(self.db)
        admin_role = await role_service.get_by_name(RoleName.ADMIN)
        if admin_role is None:
            raise RuntimeError("ADMIN role is not seeded.")

        user = User(
            full_name=full_name,
            email=email.lower(),
            hashed_password=hash_password(password),
            role_id=admin_role.id,
        )
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user, ["role"])
        return user

    async def update(self, user_id: int, data: UserUpdateRequest) -> User:
        user = await self.get_by_id(user_id)
        if user is None:
            raise NotFoundException("User")

        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(user, field, value)

        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user, ["role"])
        return user
