from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from backend.models import ReportStatus


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=255)


class UserRead(UserCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime


class ReportCreate(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=10, max_length=2000)
    address: str = Field(min_length=3, max_length=255)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    photo_path: str | None = Field(default=None, max_length=500)
    user_id: int | None = None


class ReportStatusUpdate(BaseModel):
    status: ReportStatus


class ReportRead(ReportCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: ReportStatus
    created_at: datetime
    updated_at: datetime
    photo_paths: list[str] = Field(default_factory=list)


class AdminReportItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    address: str
    latitude: float
    longitude: float
    photo_paths: list[str] = Field(default_factory=list)
    status: ReportStatus
    user_id: int | None
    created_at: datetime
    updated_at: datetime


class AdminReportDetail(AdminReportItem):
    pass


class AdminStats(BaseModel):
    total: int
    new: int
    in_progress: int
    resolved: int
