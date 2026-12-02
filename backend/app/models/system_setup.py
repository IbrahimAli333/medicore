from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, SmallInteger, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

SETUP_STATE_ID = 1


class SystemSetupState(Base):
    """Single row recording that first-admin setup has been completed.

    The row's existence is what closes POST /auth/bootstrap-admin for good.
    It is never deleted by the application.
    """

    __tablename__ = "system_setup_state"
    __table_args__ = (CheckConstraint(f"id = {SETUP_STATE_ID}", name="ck_system_setup_state_singleton"),)

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, default=SETUP_STATE_ID)
    first_admin_completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    first_admin_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
