"""make module audit event tables immutable

Revision ID: 202606120001
Revises: 202606110003
Create Date: 2026-06-12
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op

revision: str = "202606120001"
down_revision: Optional[str] = "202606110003"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

MODULE_AUDIT_EVENT_TABLES: tuple[str, ...] = (
    "billing_audit_events",
    "insurance_audit_events",
    "lab_audit_events",
    "imaging_audit_events",
    "pharmacy_audit_events",
    "inventory_audit_events",
    "inpatient_audit_events",
    "ed_audit_events",
    "surgery_audit_events",
    "clinical_audit_events",
    "ai_audit_events",
)


def _trigger_name(table_name: str) -> str:
    return f"trg_{table_name}_immutable"


def upgrade() -> None:
    op.execute(
        sa.text(
            """
            create or replace function prevent_module_audit_events_mutation()
            returns trigger as $$
            begin
                if current_setting('app.module_audit_events_mutable', true) = 'on' then
                    if tg_op = 'DELETE' then
                        return old;
                    end if;
                    return new;
                end if;

                raise exception '% rows are immutable', tg_table_name
                    using errcode = '23514';
            end;
            $$ language plpgsql;
            """
        )
    )

    for table_name in MODULE_AUDIT_EVENT_TABLES:
        op.execute(
            sa.text(
                f"""
                create trigger {_trigger_name(table_name)}
                before update or delete on {table_name}
                for each row execute function prevent_module_audit_events_mutation();
                """
            )
        )


def downgrade() -> None:
    for table_name in reversed(MODULE_AUDIT_EVENT_TABLES):
        op.execute(sa.text(f"drop trigger if exists {_trigger_name(table_name)} on {table_name}"))

    op.execute(sa.text("drop function if exists prevent_module_audit_events_mutation()"))
