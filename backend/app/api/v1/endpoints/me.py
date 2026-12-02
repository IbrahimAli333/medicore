from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_active_user
from app.crud.hospital import list_user_hospital_memberships
from app.db.session import get_db, list_user_active_staff_profiles_across_tenants
from app.models.user import User
from app.schemas.hospital import UserHospitalRead

router = APIRouter(prefix="/me", tags=["me"])


@router.get("/hospitals", response_model=list[UserHospitalRead])
def list_my_hospitals(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> list[UserHospitalRead]:
    memberships = list_user_hospital_memberships(db, user_id=current_user.id, active_only=False)
    profiles = list_user_active_staff_profiles_across_tenants(
        db,
        user_id=current_user.id,
        hospital_ids=[membership.hospital_id for membership in memberships],
    ) if memberships else []
    profiles_by_hospital = {profile.hospital_id: profile for profile in profiles}
    return [
        UserHospitalRead(
            id=membership.hospital.id,
            name=membership.hospital.name,
            short_name=membership.hospital.short_name,
            timezone=membership.hospital.timezone,
            country=membership.hospital.country,
            is_active=membership.hospital.is_active,
            created_at=membership.hospital.created_at,
            updated_at=membership.hospital.updated_at,
            role=membership.role,
            is_default=membership.is_default,
            membership_is_active=membership.is_active,
            staff_care_setting=(
                profiles_by_hospital[membership.hospital_id].care_setting
                if membership.hospital_id in profiles_by_hospital
                else None
            ),
            assigned_modules=sorted(
                assignment.module_key
                for assignment in profiles_by_hospital[membership.hospital_id].module_assignments
                if assignment.is_active
            ) if membership.hospital_id in profiles_by_hospital else [],
        )
        for membership in memberships
    ]
