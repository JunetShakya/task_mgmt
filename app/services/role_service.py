from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import RoleName
from app.models.role import Role


class RoleService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_name(self, name: RoleName) -> Role | None:
        result = await self.db.execute(
            select(Role).where(Role.name == name.value)
        )
        return result.scalar_one_or_none()

    async def get_or_create(self, name: RoleName, description: str = "") -> Role:
        role = await self.get_by_name(name)
        if role is None:
            role = Role(name=name.value, description=description)
            self.db.add(role)
            await self.db.flush()
        return role

    async def seed_roles(self) -> None:
        descriptions = {
            RoleName.ADMIN: "Full system access",
            RoleName.MANAGER: "Can create and manage tasks",
            RoleName.USER: "Can view and update assigned tasks",
        }
        for role_name, description in descriptions.items():
            await self.get_or_create(role_name, description)
