"""billing tariff integrity phase 1

Revision ID: 202608100003
Revises: 202608100002
Create Date: 2026-08-27
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "202608100003"
down_revision: Optional[str] = "202608100002"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None


def _actor_fk(table_name: str, field: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["hospital_id", field],
        ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
        name=f"fk_tenant_{table_name}_{field}",
    )


def upgrade() -> None:
    op.create_table(
        "billing_service_catalog_items",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("hospital_id", UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("revenue_category", sa.String(length=100), nullable=False),
        sa.Column("item_type", sa.String(length=30), nullable=False, server_default="service"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_by_id", UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        _actor_fk("billing_service_catalog_items", "created_by_id"),
        _actor_fk("billing_service_catalog_items", "updated_by_id"),
        sa.CheckConstraint(
            "item_type in ('service', 'implant', 'medication', 'supply', 'other')",
            name="ck_billing_service_catalog_items_item_type",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hospital_id", "id", name="uq_billing_service_catalog_items_hospital_identity"),
        sa.UniqueConstraint("hospital_id", "code", name="uq_billing_service_catalog_items_hospital_code"),
    )
    op.create_index("ix_billing_service_catalog_items_hospital_id", "billing_service_catalog_items", ["hospital_id"])
    op.create_index("ix_billing_service_catalog_items_code", "billing_service_catalog_items", ["code"])
    op.create_index("ix_billing_service_catalog_items_revenue_category", "billing_service_catalog_items", ["revenue_category"])
    op.create_index("ix_billing_service_catalog_items_item_type", "billing_service_catalog_items", ["item_type"])
    op.create_index("ix_billing_service_catalog_items_is_active", "billing_service_catalog_items", ["is_active"])
    op.create_index(
        "ix_billing_service_catalog_items_hospital_active_name",
        "billing_service_catalog_items",
        ["hospital_id", "is_active", "name"],
    )
    for field in ("created_by_id", "updated_by_id"):
        op.create_index(f"ix_billing_service_catalog_items_{field}", "billing_service_catalog_items", [field])
        op.create_index(
            f"ix_billing_service_catalog_items_hospital_{field}",
            "billing_service_catalog_items",
            ["hospital_id", field],
        )

    op.create_table(
        "billing_tariff_plans",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("hospital_id", UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="AZN"),
        sa.Column("state", sa.String(length=20), nullable=False, server_default="draft"),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("activated_by_id", UUID(as_uuid=True), nullable=True),
        sa.Column("retired_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retired_by_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_by_id", UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"], ondelete="RESTRICT"),
        *(
            sa.ForeignKeyConstraint([field], ["users.id"], ondelete="SET NULL")
            for field in ("activated_by_id", "retired_by_id", "created_by_id", "updated_by_id")
        ),
        *(
            _actor_fk("billing_tariff_plans", field)
            for field in ("activated_by_id", "retired_by_id", "created_by_id", "updated_by_id")
        ),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_billing_tariff_plans_currency"),
        sa.CheckConstraint("state in ('draft', 'active', 'retired')", name="ck_billing_tariff_plans_state"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hospital_id", "id", name="uq_billing_tariff_plans_hospital_identity"),
        sa.UniqueConstraint("hospital_id", "code", name="uq_billing_tariff_plans_hospital_code"),
    )
    op.create_index("ix_billing_tariff_plans_hospital_id", "billing_tariff_plans", ["hospital_id"])
    op.create_index("ix_billing_tariff_plans_code", "billing_tariff_plans", ["code"])
    op.create_index("ix_billing_tariff_plans_state", "billing_tariff_plans", ["state"])
    op.create_index(
        "ix_billing_tariff_plans_hospital_state_name",
        "billing_tariff_plans",
        ["hospital_id", "state", "name"],
    )
    for field in ("activated_by_id", "retired_by_id", "created_by_id", "updated_by_id"):
        op.create_index(f"ix_billing_tariff_plans_{field}", "billing_tariff_plans", [field])
        op.create_index(
            f"ix_billing_tariff_plans_hospital_{field}",
            "billing_tariff_plans",
            ["hospital_id", field],
        )

    op.create_table(
        "billing_tariff_rates",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("hospital_id", UUID(as_uuid=True), nullable=False),
        sa.Column("tariff_plan_id", UUID(as_uuid=True), nullable=False),
        sa.Column("catalog_item_id", UUID(as_uuid=True), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("state", sa.String(length=20), nullable=False, server_default="draft"),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_by_id", UUID(as_uuid=True), nullable=True),
        sa.Column("retired_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retired_by_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_by_id", UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tariff_plan_id"], ["billing_tariff_plans.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["catalog_item_id"], ["billing_service_catalog_items.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["hospital_id", "tariff_plan_id"],
            ["billing_tariff_plans.hospital_id", "billing_tariff_plans.id"],
            name="fk_tenant_billing_tariff_rates_tariff_plan_id",
        ),
        sa.ForeignKeyConstraint(
            ["hospital_id", "catalog_item_id"],
            ["billing_service_catalog_items.hospital_id", "billing_service_catalog_items.id"],
            name="fk_tenant_billing_tariff_rates_catalog_item_id",
        ),
        *(
            sa.ForeignKeyConstraint([field], ["users.id"], ondelete="SET NULL")
            for field in ("published_by_id", "retired_by_id", "created_by_id", "updated_by_id")
        ),
        *(
            _actor_fk("billing_tariff_rates", field)
            for field in ("published_by_id", "retired_by_id", "created_by_id", "updated_by_id")
        ),
        sa.CheckConstraint("version > 0", name="ck_billing_tariff_rates_version_positive"),
        sa.CheckConstraint("unit_price > 0", name="ck_billing_tariff_rates_unit_price_positive"),
        sa.CheckConstraint("effective_to is null or effective_to > effective_from", name="ck_billing_tariff_rates_window"),
        sa.CheckConstraint("state in ('draft', 'published', 'retired')", name="ck_billing_tariff_rates_state"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hospital_id", "id", name="uq_billing_tariff_rates_hospital_identity"),
        sa.UniqueConstraint(
            "hospital_id",
            "tariff_plan_id",
            "catalog_item_id",
            "version",
            name="uq_billing_tariff_rates_hospital_plan_item_version",
        ),
    )
    for column in ("hospital_id", "tariff_plan_id", "catalog_item_id", "effective_from", "effective_to", "state"):
        op.create_index(f"ix_billing_tariff_rates_{column}", "billing_tariff_rates", [column])
    op.create_index(
        "ix_billing_tariff_rates_resolution",
        "billing_tariff_rates",
        ["hospital_id", "tariff_plan_id", "catalog_item_id", "state", "effective_from", "effective_to"],
    )
    op.create_index(
        "ix_billing_tariff_rates_hospital_catalog_item_id",
        "billing_tariff_rates",
        ["hospital_id", "catalog_item_id"],
    )
    for field in ("published_by_id", "retired_by_id", "created_by_id", "updated_by_id"):
        op.create_index(f"ix_billing_tariff_rates_{field}", "billing_tariff_rates", [field])
        op.create_index(
            f"ix_billing_tariff_rates_hospital_{field}",
            "billing_tariff_rates",
            ["hospital_id", field],
        )

    for name, type_ in (
        ("service_catalog_item_id", UUID(as_uuid=True)),
        ("tariff_plan_id", UUID(as_uuid=True)),
        ("tariff_rate_id", UUID(as_uuid=True)),
        ("catalog_code_snapshot", sa.String(length=50)),
        ("catalog_name_snapshot", sa.String(length=255)),
        ("tariff_code_snapshot", sa.String(length=50)),
        ("tariff_version_snapshot", sa.Integer()),
        ("tariff_effective_from_snapshot", sa.DateTime(timezone=True)),
    ):
        op.add_column("billing_line_items", sa.Column(name, type_, nullable=True))

    for column, target, constraint in (
        ("service_catalog_item_id", "billing_service_catalog_items", "fk_billing_line_items_service_catalog_item_id"),
        ("tariff_plan_id", "billing_tariff_plans", "fk_billing_line_items_tariff_plan_id"),
        ("tariff_rate_id", "billing_tariff_rates", "fk_billing_line_items_tariff_rate_id"),
    ):
        op.create_foreign_key(constraint, "billing_line_items", target, [column], ["id"], ondelete="RESTRICT")
        op.create_index(f"ix_billing_line_items_{column}", "billing_line_items", [column])
        op.create_foreign_key(
            f"fk_tenant_billing_line_items_{column}",
            "billing_line_items",
            target,
            ["hospital_id", column],
            ["hospital_id", "id"],
        )
        op.create_index(f"ix_billing_line_items_hospital_{column}", "billing_line_items", ["hospital_id", column])

    op.execute(
        sa.text(
            """
            create function enforce_billing_tariff_rate_integrity()
            returns trigger as $$
            begin
                if tg_op = 'DELETE' then
                    if old.state in ('published', 'retired') then
                        raise exception 'published and retired tariff rates cannot be deleted' using errcode = '23514';
                    end if;
                    return old;
                end if;

                if old.state in ('published', 'retired') and (
                    new.tariff_plan_id is distinct from old.tariff_plan_id or
                    new.catalog_item_id is distinct from old.catalog_item_id or
                    new.version is distinct from old.version or
                    new.effective_from is distinct from old.effective_from or
                    new.effective_to is distinct from old.effective_to or
                    new.unit_price is distinct from old.unit_price
                ) and current_setting('app.billing_tariff_lifecycle', true) is distinct from 'on' then
                    raise exception 'published tariff financial fields are immutable' using errcode = '23514';
                end if;
                return new;
            end;
            $$ language plpgsql;

            create trigger trg_billing_tariff_rates_immutable
            before update or delete on billing_tariff_rates
            for each row execute function enforce_billing_tariff_rate_integrity();

            create function prevent_billing_tariff_rate_overlap()
            returns trigger as $$
            begin
                if new.state = 'published' and exists (
                    select 1 from billing_tariff_rates existing
                    where existing.hospital_id = new.hospital_id
                      and existing.tariff_plan_id = new.tariff_plan_id
                      and existing.catalog_item_id = new.catalog_item_id
                      and existing.state = 'published'
                      and existing.id <> new.id
                      and new.effective_from < coalesce(existing.effective_to, 'infinity'::timestamptz)
                      and existing.effective_from < coalesce(new.effective_to, 'infinity'::timestamptz)
                ) then
                    raise exception 'published tariff rate windows cannot overlap' using errcode = '23P01';
                end if;
                return new;
            end;
            $$ language plpgsql;

            create trigger trg_billing_tariff_rates_no_overlap
            before insert or update on billing_tariff_rates
            for each row execute function prevent_billing_tariff_rate_overlap();

            create function enforce_draft_billing_line_mutation()
            returns trigger as $$
            declare target_invoice_id uuid;
            declare invoice_state text;
            begin
                target_invoice_id := case when tg_op = 'DELETE' then old.invoice_id else new.invoice_id end;
                select status into invoice_state from billing_invoices where id = target_invoice_id;
                if invoice_state is distinct from 'draft' then
                    raise exception 'issued invoice lines are immutable' using errcode = '23514';
                end if;
                if tg_op = 'DELETE' then return old; end if;
                return new;
            end;
            $$ language plpgsql;

            create trigger trg_billing_line_items_draft_mutation_only
            before insert or update or delete on billing_line_items
            for each row execute function enforce_draft_billing_line_mutation();
            """
        )
    )


def downgrade() -> None:
    op.execute("drop trigger if exists trg_billing_line_items_draft_mutation_only on billing_line_items")
    op.execute("drop function if exists enforce_draft_billing_line_mutation()")
    op.execute("drop trigger if exists trg_billing_tariff_rates_no_overlap on billing_tariff_rates")
    op.execute("drop function if exists prevent_billing_tariff_rate_overlap()")
    op.execute("drop trigger if exists trg_billing_tariff_rates_immutable on billing_tariff_rates")
    op.execute("drop function if exists enforce_billing_tariff_rate_integrity()")

    for column in ("tariff_rate_id", "tariff_plan_id", "service_catalog_item_id"):
        op.drop_index(f"ix_billing_line_items_hospital_{column}", table_name="billing_line_items")
        op.drop_constraint(f"fk_tenant_billing_line_items_{column}", "billing_line_items", type_="foreignkey")
    for column in (
        "tariff_effective_from_snapshot",
        "tariff_version_snapshot",
        "tariff_code_snapshot",
        "catalog_name_snapshot",
        "catalog_code_snapshot",
        "tariff_rate_id",
        "tariff_plan_id",
        "service_catalog_item_id",
    ):
        op.drop_column("billing_line_items", column)

    op.drop_table("billing_tariff_rates")
    op.drop_table("billing_tariff_plans")
    op.drop_table("billing_service_catalog_items")
