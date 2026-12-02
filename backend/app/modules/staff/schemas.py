from datetime import date, datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import CareSetting, UserRole
from app.schemas.user import UserCreate


class StaffStatus(str, Enum):
    active = "active"
    suspended = "suspended"
    on_leave = "on_leave"
    terminated = "terminated"


class StaffProfileBase(BaseModel):
    user_id: UUID
    department_id: Optional[UUID] = None
    care_setting: Optional[CareSetting] = None
    title: Optional[str] = Field(default=None, max_length=120)
    specialization: Optional[str] = Field(default=None, max_length=255)
    employee_id: str = Field(min_length=1, max_length=100)
    phone: Optional[str] = Field(default=None, max_length=50)
    emergency_contact: Optional[str] = None
    hire_date: Optional[date] = None
    status: StaffStatus = StaffStatus.active
    is_active: bool = True


class StaffProfileCreate(StaffProfileBase):
    pass


class StaffAccountProfileCreate(BaseModel):
    department_id: Optional[UUID] = None
    care_setting: Optional[CareSetting] = None
    title: Optional[str] = Field(default=None, max_length=120)
    specialization: Optional[str] = Field(default=None, max_length=255)
    employee_id: str = Field(min_length=1, max_length=100)
    phone: Optional[str] = Field(default=None, max_length=50)
    emergency_contact: Optional[str] = None
    hire_date: Optional[date] = None
    status: StaffStatus = StaffStatus.active
    is_active: bool = True


class StaffAccountCreate(BaseModel):
    user: UserCreate
    profile: StaffAccountProfileCreate


class StaffProfileUpdate(BaseModel):
    department_id: Optional[UUID] = None
    care_setting: Optional[CareSetting] = None
    title: Optional[str] = Field(default=None, max_length=120)
    specialization: Optional[str] = Field(default=None, max_length=255)
    employee_id: Optional[str] = Field(default=None, min_length=1, max_length=100)
    phone: Optional[str] = Field(default=None, max_length=50)
    emergency_contact: Optional[str] = None
    hire_date: Optional[date] = None
    status: Optional[StaffStatus] = None
    is_active: Optional[bool] = None


class StaffModuleAssignmentBase(BaseModel):
    module_key: str = Field(min_length=1, max_length=80)
    is_active: bool = True


class StaffModuleAssignmentCreate(StaffModuleAssignmentBase):
    pass


class StaffModuleAssignmentRead(StaffModuleAssignmentBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    staff_profile_id: UUID
    assigned_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class StaffPatientAssignmentBase(BaseModel):
    patient_id: UUID
    relationship_type: str = Field(default="care_team", min_length=1, max_length=80)
    is_active: bool = True
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None


class StaffPatientAssignmentCreate(StaffPatientAssignmentBase):
    pass


class StaffPatientAssignmentUpdate(BaseModel):
    relationship_type: Optional[str] = Field(default=None, min_length=1, max_length=80)
    is_active: Optional[bool] = None
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None


class StaffPatientAssignmentRead(StaffPatientAssignmentBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    staff_profile_id: UUID
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class StaffUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    full_name: str
    role: UserRole
    is_active: bool


class StaffDepartmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str


class StaffProfileRead(StaffProfileBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    user: StaffUserRead
    department: Optional[StaffDepartmentRead] = None
    module_assignments: list[StaffModuleAssignmentRead] = Field(default_factory=list)
    patient_assignments: list[StaffPatientAssignmentRead] = Field(default_factory=list)
