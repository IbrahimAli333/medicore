from datetime import date, datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.field_crypto import is_masked_value, mask_identifier


class PatientBase(BaseModel):
    medical_record_number: Optional[str] = Field(default=None, min_length=1, max_length=64)
    first_name: str = Field(min_length=1, max_length=100)
    middle_name: Optional[str] = Field(default=None, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    date_of_birth: date
    gender: Optional[str] = Field(default=None, max_length=50)
    identity_number: Optional[str] = Field(default=None, max_length=100)
    organization: Optional[str] = Field(default=None, max_length=255)
    social_guarantee_number: Optional[str] = Field(default=None, max_length=100)
    archive_number: Optional[str] = Field(default=None, max_length=100)
    file_number: Optional[str] = Field(default=None, max_length=100)
    blood_group: Optional[str] = Field(default=None, max_length=20)
    workplace: Optional[str] = Field(default=None, max_length=255)
    priority_reason: Optional[str] = Field(default=None, max_length=255)
    preferred_language: Optional[str] = Field(default=None, max_length=80)
    phone: Optional[str] = Field(default=None, max_length=50)
    email: Optional[EmailStr] = None
    address: Optional[str] = None
    address_line1: Optional[str] = Field(default=None, max_length=120)
    address_line2: Optional[str] = Field(default=None, max_length=120)
    city: Optional[str] = Field(default=None, max_length=80)
    state: Optional[str] = Field(default=None, max_length=40)
    postal_code: Optional[str] = Field(default=None, max_length=20)
    country: Optional[str] = Field(default=None, max_length=80)
    emergency_contact_name: Optional[str] = Field(default=None, max_length=120)
    emergency_contact_relationship: Optional[str] = Field(default=None, max_length=60)
    emergency_contact_phone: Optional[str] = Field(default=None, max_length=50)
    insurance_provider_name: Optional[str] = Field(
        default=None,
        max_length=255,
        description="Legacy display-only mirror; use insurance_provider_id for the structured payer link.",
    )
    insurance_policy_number: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Legacy display-only mirror; structured coverage lives in patient insurance policies.",
    )
    insurance_provider_id: Optional[UUID] = None
    primary_doctor_id: Optional[UUID] = None
    allergies: Optional[str] = None
    notes: Optional[str] = None


class PatientCreate(PatientBase):
    @field_validator("identity_number", "social_guarantee_number")
    @classmethod
    def reject_masked_identifiers(cls, value: Optional[str]) -> Optional[str]:
        if is_masked_value(value):
            raise ValueError("Masked identifier values cannot be stored; supply the full value")
        return value


class PatientUpdate(BaseModel):
    first_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    middle_name: Optional[str] = Field(default=None, max_length=100)
    last_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    date_of_birth: Optional[date] = None
    gender: Optional[str] = Field(default=None, max_length=50)
    identity_number: Optional[str] = Field(default=None, max_length=100)
    organization: Optional[str] = Field(default=None, max_length=255)
    social_guarantee_number: Optional[str] = Field(default=None, max_length=100)
    archive_number: Optional[str] = Field(default=None, max_length=100)
    file_number: Optional[str] = Field(default=None, max_length=100)
    blood_group: Optional[str] = Field(default=None, max_length=20)
    workplace: Optional[str] = Field(default=None, max_length=255)
    priority_reason: Optional[str] = Field(default=None, max_length=255)
    preferred_language: Optional[str] = Field(default=None, max_length=80)
    phone: Optional[str] = Field(default=None, max_length=50)
    email: Optional[EmailStr] = None
    address: Optional[str] = None
    address_line1: Optional[str] = Field(default=None, max_length=120)
    address_line2: Optional[str] = Field(default=None, max_length=120)
    city: Optional[str] = Field(default=None, max_length=80)
    state: Optional[str] = Field(default=None, max_length=40)
    postal_code: Optional[str] = Field(default=None, max_length=20)
    country: Optional[str] = Field(default=None, max_length=80)
    emergency_contact_name: Optional[str] = Field(default=None, max_length=120)
    emergency_contact_relationship: Optional[str] = Field(default=None, max_length=60)
    emergency_contact_phone: Optional[str] = Field(default=None, max_length=50)
    insurance_provider_name: Optional[str] = Field(
        default=None,
        max_length=255,
        description="Legacy display-only mirror; use insurance_provider_id for the structured payer link.",
    )
    insurance_policy_number: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Legacy display-only mirror; structured coverage lives in patient insurance policies.",
    )
    insurance_provider_id: Optional[UUID] = None
    primary_doctor_id: Optional[UUID] = None
    status: Optional[str] = Field(default=None, max_length=50)
    allergies: Optional[str] = None
    notes: Optional[str] = None


class PatientRead(PatientBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    hospital_id: UUID
    medical_record_number: str
    status: str
    is_deleted: bool
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    deleted_by_id: Optional[UUID] = None
    deleted_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    @field_validator("identity_number", "social_guarantee_number")
    @classmethod
    def mask_sensitive_identifiers(cls, value: Optional[str]) -> Optional[str]:
        return mask_identifier(value)


class PatientIdentifiersReveal(BaseModel):
    """Unmasked national identifiers; served only by the audited reveal endpoint."""

    model_config = ConfigDict(from_attributes=True)

    identity_number: Optional[str] = None
    social_guarantee_number: Optional[str] = None
