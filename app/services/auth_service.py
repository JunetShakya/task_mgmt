from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import UnauthorizedException
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_password,
)
from app.models.user import User
from app.schemas.auth import AccessTokenResponse, TokenResponse
from app.schemas.user import UserLoginRequest, UserRegisterRequest, UserResponse
from app.services.user_service import UserService


class AuthService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.user_service = UserService(db)

    async def register(self, data: UserRegisterRequest) -> TokenResponse:
        user = await self.user_service.register(data)
        return self._build_token_response(user)

    async def login(self, data: UserLoginRequest) -> TokenResponse:
        user = await self.user_service.get_by_email(data.email)
        if user is None or not verify_password(data.password, user.hashed_password):
            raise UnauthorizedException("Invalid email or password.")
        if not user.is_active:
            raise UnauthorizedException("Account is deactivated.")
        return self._build_token_response(user)

    async def refresh(self, refresh_token: str) -> AccessTokenResponse:
        try:
            payload = decode_token(refresh_token)
        except JWTError:
            raise UnauthorizedException("Invalid or expired refresh token.")

        if payload.get("type") != "refresh":
            raise UnauthorizedException("Provided token is not a refresh token.")

        user_id = payload.get("sub")
        if not user_id:
            raise UnauthorizedException("Token payload is malformed.")

        user = await self.user_service.get_by_id(int(user_id))
        if user is None or not user.is_active:
            raise UnauthorizedException("User no longer exists or is deactivated.")

        return AccessTokenResponse(access_token=create_access_token(user.id))

    def _build_token_response(self, user: User) -> TokenResponse:
        return TokenResponse(
            access_token=create_access_token(user.id),
            refresh_token=create_refresh_token(user.id),
            user=UserResponse.model_validate(user),
        )
