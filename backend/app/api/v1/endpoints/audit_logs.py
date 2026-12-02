from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_hospital, require_permissions
from app.crud.audit_log import get_audit_logs
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.models.enums import Permission
from app.models.hospital import Hospital
from app.models.user import User
from app.schemas.audit_log import AuditLogRead

router = APIRouter(prefix="/audit-logs", tags=["audit-logs"])


@router.get("", response_model=list[AuditLogRead])
def list_audit_logs(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    _: User = Depends(require_permissions(Permission.audit_logs_view)),
) -> list[AuditLog]:
    return get_audit_logs(db, hospital_id=current_hospital.id, skip=skip, limit=limit)
