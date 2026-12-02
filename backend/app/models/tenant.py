from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, declared_attr, mapped_column, relationship


class TenantScopedMixin:
    @declared_attr
    def hospital_id(cls) -> Mapped[uuid.UUID]:
        return mapped_column(
            UUID(as_uuid=True),
            ForeignKey("hospitals.id", ondelete="RESTRICT"),
            nullable=False,
            index=True,
        )

    @declared_attr
    def hospital(cls):
        return relationship("Hospital")
