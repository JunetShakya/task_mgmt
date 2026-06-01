from fastapi import HTTPException, status


class AppException(HTTPException):
    """Base application exception."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(status_code=status_code, detail=detail)


class NotFoundException(AppException):
    def __init__(self, resource: str = "Resource") -> None:
        super().__init__(status.HTTP_404_NOT_FOUND, f"{resource} not found.")


class ConflictException(AppException):
    def __init__(self, detail: str = "Resource already exists.") -> None:
        super().__init__(status.HTTP_409_CONFLICT, detail)


class UnauthorizedException(AppException):
    def __init__(self, detail: str = "Could not validate credentials.") -> None:
        super().__init__(status.HTTP_401_UNAUTHORIZED, detail)


class ForbiddenException(AppException):
    def __init__(self, detail: str = "You do not have permission to perform this action.") -> None:
        super().__init__(status.HTTP_403_FORBIDDEN, detail)


class BadRequestException(AppException):
    def __init__(self, detail: str = "Bad request.") -> None:
        super().__init__(status.HTTP_400_BAD_REQUEST, detail)


class UnprocessableEntityException(AppException):
    def __init__(self, detail: str = "Unprocessable entity.") -> None:
        super().__init__(status.HTTP_422_UNPROCESSABLE_ENTITY, detail)
