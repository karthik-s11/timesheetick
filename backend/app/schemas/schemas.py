from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field, validator
from decimal import Decimal


# Role Schemas
class RoleBase(BaseModel):
    name: str


class RoleResponse(BaseModel):
    id: int
    name: str

    class Config:
        from_attributes = True


class RoleValueResponse(BaseModel):
    id: str
    value: str


# User Schemas
class UserBase(BaseModel):
    name: str
    email: EmailStr


class UserCreate(UserBase):
    password: Optional[str] = None
    username: Optional[str] = None
    parent_id: Optional[int] = None
    roles: List[str] = []


class UserUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    username: Optional[str] = None
    status: Optional[bool] = None
    parent_id: Optional[int] = None
    timezone: Optional[str] = None


class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    username: Optional[str] = None
    status: bool
    parent_id: Optional[int]
    manager_name: Optional[str] = None
    timezone: Optional[str] = None
    created_at: datetime
    roles: List[RoleValueResponse] = []

    class Config:
        from_attributes = True


class UserProfileResponse(BaseModel):
    id: int
    name: str
    email: str
    username: Optional[str] = None
    status: bool
    parent_id: Optional[int]
    manager_name: Optional[str] = None
    timezone: Optional[str] = None
    created_at: datetime
    roles: List[RoleValueResponse] = []

    class Config:
        from_attributes = True


# Auth Schemas
class LoginRequest(BaseModel):
    identifier: str  # accepts email or username
    password: str


class RegisterRequest(BaseModel):
    name: str
    email: EmailStr
    password: str


class FirstLoginOTPRequest(BaseModel):
    identifier: str
    otp: str
    new_password: str


class TokenResponse(BaseModel):
    token: str
    profile: UserProfileResponse


class LoginResponse(BaseModel):
    status: str
    statusCode: int
    message: str
    data: Optional[TokenResponse]
    errors: List[str] = []


# Project Schemas
class ProjectBase(BaseModel):
    name: str
    client: str
    manager_ids: List[int]
    reporting_area: Optional[str] = None


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    client: Optional[str] = None
    status: Optional[bool] = None
    manager_ids: Optional[List[int]] = None
    reporting_area: Optional[str] = None


class ProjectResponse(BaseModel):
    id: int
    name: str
    client: str
    status: bool
    manager_ids: List[int] = []
    managers: List[UserResponse] = []
    reporting_area: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class ProjectMemberAdd(BaseModel):
    user_id: int
    bill_rate: Optional[Decimal] = None


class ProjectMemberResponse(BaseModel):
    project_id: int
    project_name: str
    user_id: int
    user_name: str
    user_email: str
    user_username: Optional[str] = None
    bill_rate: Optional[Decimal]

    class Config:
        from_attributes = True


# Time Entry Schemas
class TimeEntryBase(BaseModel):
    project_id: Optional[int] = None
    activity_type: Optional[str] = None
    work_date: date
    hours: Decimal = Field(..., ge=0.5, le=24.0)
    notes: str = Field(..., min_length=1, max_length=1000)
    late_entry_reason: Optional[str] = None

    @validator('hours')
    def validate_hours_increment(cls, v):
        if v % Decimal('0.5') != 0:
            raise ValueError('Hours must be in increments of 0.5')
        return v


class TimeEntryCreate(TimeEntryBase):
    user_id: Optional[int] = None
    status: Optional[str] = "PENDING"


class TimeEntryUpdate(BaseModel):
    project_id: Optional[int] = None
    activity_type: Optional[str] = None
    work_date: Optional[date] = None
    hours: Optional[Decimal] = Field(None, ge=0.5, le=24.0)
    notes: Optional[str] = None
    status: Optional[str] = None
    late_entry_reason: Optional[str] = None

    @validator('hours')
    def validate_hours_increment(cls, v):
        if v is not None:
            if v % Decimal('0.5') != 0:
                raise ValueError('Hours must be in increments of 0.5')
        return v
    
    class Config:
        json_encoders = {
            Decimal: lambda v: float(v) if v is not None else None
        }


class TimeEntryCommentResponse(BaseModel):
    id: int
    time_entry_id: int
    user_id: int
    user_name: str
    comment: str
    created_at: datetime

    class Config:
        from_attributes = True


class TimeEntryCommentCreate(BaseModel):
    comment: str


class TimeEntryResponse(BaseModel):
    id: int
    user_id: int
    user_name: str
    project_id: Optional[int]
    project_name: str
    activity_type: Optional[str] = None
    work_date: date
    hours: Decimal
    notes: Optional[str]
    status: str
    approved_by_id: Optional[int]
    approved_by_name: Optional[str] = None
    approval_date: Optional[datetime]
    rejection_reason: Optional[str]
    resubmission_notes: Optional[str]
    late_entry_reason: Optional[str] = None
    created_at: datetime
    comments: List[TimeEntryCommentResponse] = []

    class Config:
        from_attributes = True


class TimeEntryApproval(BaseModel):
    status: str  # APPROVED or REJECTED
    rejection_reason: Optional[str] = None


class TimeEntryRejection(BaseModel):
    rejection_reason: str


class TimeEntryBulkApproval(BaseModel):
    entry_ids: List[int]


class TimeEntryBulkRejection(BaseModel):
    entry_ids: List[int]
    rejection_reason: str


class TimeEntryResubmit(BaseModel):
    hours: Optional[Decimal] = Field(None, ge=0.5, le=24.0)
    notes: Optional[str] = None
    resubmission_notes: Optional[str] = None

    @validator('hours')
    def validate_hours_increment(cls, v):
        if v is not None:
            if v % Decimal('0.5') != 0:
                raise ValueError('Hours must be in increments of 0.5')
        return v


# Report Schemas
class ReportFilter(BaseModel):
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    project_id: Optional[int] = None
    user_id: Optional[int] = None
    reporting_area: Optional[str] = None


class DailySummary(BaseModel):
    date: date
    total_hours: Decimal
    entries: List[TimeEntryResponse]


class ProjectSummary(BaseModel):
    project_id: int
    project_name: str
    client: str
    reporting_area: Optional[str]
    total_hours: Decimal
    user_summaries: List[dict]


class UserHoursSummary(BaseModel):
    user_id: int
    user_name: str
    total_hours: Decimal
    project_breakdown: List[dict]


# Pagination
class PaginatedResponse(BaseModel):
    total: int
    page: int
    size: int


# Notification Schemas
class NotificationResponse(BaseModel):
    id: int
    user_id: int
    title: str
    message: str
    type: Optional[str]
    is_read: bool
    is_cleared: bool
    link: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class NotificationSummary(BaseModel):
    notifications: List[NotificationResponse]
    unread_count: int


# Standard API Response
class APIResponse(BaseModel):
    status: str
    statusCode: int
    message: str
    data: Optional[dict] = None
    errors: List[str] = []


# Feedback Schemas
class FeedbackCreate(BaseModel):
    name: str
    email: EmailStr
    category: str
    message: str
