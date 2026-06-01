import logging
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.services.role_service import RoleService
from app.services.user_service import UserService

from app.db.base import Base
from app.db.session import engine

logger = logging.getLogger(__name__)


async def init_db(db: AsyncSession) -> None:
    """Seed roles and create the first admin user if they don't exist."""

    # 1. CREATE TABLES FIRST
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # 2. SEED ROLES
    role_service = RoleService(db)
    await role_service.seed_roles()
    logger.info("Roles seeded.")

    # 3. CREATE ADMIN USER
    user_service = UserService(db)
    admin = await user_service.create_admin(
        full_name=settings.FIRST_ADMIN_NAME,
        email=settings.FIRST_ADMIN_EMAIL,
        password=settings.FIRST_ADMIN_PASSWORD,
    )

    logger.info("Admin user ready: %s (id=%s)", admin.email, admin.id)