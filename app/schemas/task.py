from datetime import date, datetime
from pydantic import BaseModel, Field

from app.core.enums import TaskStatus
from app.schemas.user import UserBriefResponse


class TaskCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: str | None = Field(None, max_length=5000)
    due_date: date | None = None
    assigned_to: int | None = None


class TaskUpdateRequest(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = Field(None, max_length=5000)
    due_date: date | None = None


class TaskStatusUpdateRequest(BaseModel):
    status: TaskStatus


class TaskAssignRequest(BaseModel):
    assigned_to: int


class TaskResponse(BaseModel):
    id: int
    title: str
    description: str | None
    status: TaskStatus
    due_date: date | None
    assignee: UserBriefResponse | None
    creator: UserBriefResponse
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TaskFilterParams(BaseModel):
    status: TaskStatus | None = None
    assigned_to: int | None = None
    search: str | None = Field(None, max_length=255)
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)
