"""expand enterprise user roles

Revision ID: 202605220003
Revises: 202605220002
Create Date: 2026-05-22
"""

from collections.abc import Sequence
from typing import Optional, Union

from alembic import op

revision: str = "202605220003"
down_revision: Optional[str] = "202605220002"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

NEW_ROLE_VALUES = (
    "nurse",
    "finance_staff",
    "billing_officer",
    "insurance_officer",
    "lab_technician",
    "radiology_technician",
    "pharmacist",
    "inventory_manager",
    "hr_staff",
)

OLD_ROLE_VALUES = ("admin", "receptionist", "doctor")


def upgrade() -> None:
    for role in NEW_ROLE_VALUES:
        op.execute(f"ALTER TYPE user_role ADD VALUE IF NOT EXISTS '{role}'")


def downgrade() -> None:
    roles_sql = ", ".join(f"'{role}'" for role in NEW_ROLE_VALUES)
    old_roles_sql = ", ".join(f"'{role}'" for role in OLD_ROLE_VALUES)

    op.execute(f"UPDATE users SET role = 'receptionist' WHERE role::text IN ({roles_sql})")
    op.execute("ALTER TYPE user_role RENAME TO user_role_old")
    op.execute(f"CREATE TYPE user_role AS ENUM ({old_roles_sql})")
    op.execute("ALTER TABLE users ALTER COLUMN role TYPE user_role USING role::text::user_role")
    op.execute("DROP TYPE user_role_old")
