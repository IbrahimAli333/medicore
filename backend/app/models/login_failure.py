from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

LOGIN_FAILURE_REASONS = ("invalid_password", "inactive_account", "unknown_account", "rate_limited")


class AuthLoginFailure(Base):
    """One failed sign-in attempt, kept for admin review.

    Global (no hospital): sign-in happens before a hospital is chosen. Never
    stores the password or the typed email; ``email_fingerprint`` is the same
    keyed hash the audit log uses, so attempts against unknown accounts can be
    grouped without keeping what was typed.
    """

    __tablename__ = "auth_login_failures"
    __table_args__ = (
        CheckConstraint(
            "reason IN ('invalid_password', 'inactive_account', 'unknown_account', 'rate_limited')",
            name="ck_auth_login_failures_reason",
        ),
        Index("ix_auth_login_failures_user_created", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    email_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(String(32), nullable=False)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )
