import math
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.common import MessageResponse, PaginatedResponse, PaginationMeta
from app.schemas.user import UserResponse, UserUpdateRequest
from app.services.user_service import UserService
from app.utils.deps import AdminRequired, CurrentUser

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user profile",
)
async def get_me(current_user: CurrentUser) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.patch(
    "/me",
    response_model=UserResponse,
    summary="Update own profile",
)
async def update_me(
    payload: UserUpdateRequest,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserResponse:
    # Users cannot change their own active status
    payload.is_active = None
    service = UserService(db)
    user = await service.update(current_user.id, payload)
    return UserResponse.model_validate(user)


@router.get(
    "",
    response_model=PaginatedResponse[UserResponse],
    summary="List all users (ADMIN only)",
    dependencies=[AdminRequired],
)
async def list_users(
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[UserResponse]:
    service = UserService(db)
    users = await service.list_users()

    # Simple slice-based pagination (could use DB-level for large datasets)
    total = len(users)
    offset = (page - 1) * page_size
    page_users = users[offset: offset + page_size]

    return PaginatedResponse(
        data=[UserResponse.model_validate(u) for u in page_users],
        meta=PaginationMeta(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=max(1, math.ceil(total / page_size)),
        ),
    )


@router.get(
    "/{user_id}",
    response_model=UserResponse,
    summary="Get user by ID (ADMIN only)",
    dependencies=[AdminRequired],
)
async def get_user(
    user_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserResponse:
    from app.core.exceptions import NotFoundException

    service = UserService(db)
    user = await service.get_by_id(user_id)
    if user is None:
        raise NotFoundException("User")
    return UserResponse.model_validate(user)


@router.patch(
    "/{user_id}",
    response_model=UserResponse,
    summary="Update a user (ADMIN only)",
    dependencies=[AdminRequired],
)
async def update_user(
    user_id: int,
    payload: UserUpdateRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserResponse:
    service = UserService(db)
    user = await service.update(user_id, payload)
    return UserResponse.model_validate(user)


@router.delete(
    "/{user_id}",
    response_model=MessageResponse,
    summary="Deactivate a user (ADMIN only)",
    dependencies=[AdminRequired],
)
async def deactivate_user(
    user_id: int,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    from app.core.exceptions import BadRequestException

    if user_id == current_user.id:
        raise BadRequestException("You cannot deactivate your own account.")

    service = UserService(db)
    await service.update(user_id, UserUpdateRequest(is_active=False))
    return MessageResponse(message="User deactivated successfully.")
