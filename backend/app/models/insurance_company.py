from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.models.tenant import TenantScopedMixin


class InsuranceCompany(TenantScopedMixin, Base):
    """DEPRECATED payer directory.

    Superseded by ``app.modules.insurance.models.InsuranceProvider`` — the
    single source of truth for payers. Patients now link to
    ``insurance_providers``; this table remains only until its removal
    migration and must not gain new references.
    """

    __tablename__ = "insurance_companies"
    __table_args__ = (
        UniqueConstraint("hospital_id", "name", name="uq_insurance_companies_hospital_name"),
        UniqueConstraint("hospital_id", "payer_id", name="uq_insurance_companies_hospital_payer_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    payer_id: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
