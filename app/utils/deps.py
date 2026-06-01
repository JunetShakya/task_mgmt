from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import RoleName
from app.core.exceptions import ForbiddenException, UnauthorizedException
from app.core.security import decode_token
from app.db.session import get_db
from app.models.user import User
from app.services.user_service import UserService

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    if not credentials:
        raise UnauthorizedException("No authentication token provided.")

    try:
        payload = decode_token(credentials.credentials)
    except JWTError:
        raise UnauthorizedException("Invalid or expired token.")

    if payload.get("type") != "access":
        raise UnauthorizedException("Invalid token type.")

    user_id: str | None = payload.get("sub")
    if user_id is None:
        raise UnauthorizedException("Token payload is malformed.")

    service = UserService(db)
    user = await service.get_by_id(int(user_id))
    if user is None:
        raise UnauthorizedException("User no longer exists.")
    if not user.is_active:
        raise ForbiddenException("User account is deactivated.")

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: RoleName):
    """Factory that returns a dependency enforcing one of the given roles."""

    async def _check(current_user: CurrentUser) -> User:
        if current_user.role.name not in [r.value for r in roles]:
            raise ForbiddenException(
                f"This action requires one of the following roles: "
                f"{', '.join(r.value for r in roles)}."
            )
        return current_user

    return Depends(_check)


AdminRequired = require_roles(RoleName.ADMIN)
ManagerRequired = require_roles(RoleName.MANAGER)
AdminOrManagerRequired = require_roles(RoleName.ADMIN, RoleName.MANAGER)
