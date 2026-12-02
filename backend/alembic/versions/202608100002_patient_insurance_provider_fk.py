"""patient insurance provider fk

Consolidates the duplicate payer models: patients now link to
``insurance_providers`` (the payer source of truth used by policies and
claims) instead of the deprecated ``insurance_companies`` directory.

Data pass (no-op on an empty database): for every patient with an
``insurance_company_id``, an ``insurance_providers`` row in the same
hospital is found by name or created from the company record, and the new
FK is pointed at it. The old column is then dropped. The
``insurance_companies`` table itself is kept (deprecated) for now.

Revision ID: 202608100002
Revises: 202608100001
Create Date: 2026-08-10
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "202608100002"
down_revision: Optional[str] = "202608100001"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

# Head-state expectation consumed by tests/db/test_migrations.py; supersedes
# the insurance_company variant from 202606130027.
PATIENT_INSURANCE_FK_INDEXES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "patients",
        "ix_patients_hospital_insurance_provider_id",
        ("hospital_id", "insurance_provider_id"),
    ),
)


def upgrade() -> None:
    op.add_column("patients", sa.Column("insurance_provider_id", UUID(as_uuid=True), nullable=True))
    op.create_index("ix_patients_insurance_provider_id", "patients", ["insurance_provider_id"])
    op.create_index(
        "ix_patients_hospital_insurance_provider_id",
        "patients",
        ["hospital_id", "insurance_provider_id"],
    )
    op.create_foreign_key(
        "fk_patients_insurance_provider_id",
        "patients",
        "insurance_providers",
        ["insurance_provider_id"],
        ["id"],
        ondelete="SET NULL",
    )

    connection = op.get_bind()
    linked = connection.execute(
        sa.text(
            "SELECT DISTINCT p.hospital_id AS hospital_id, c.id AS company_id, c.name, c.payer_id, "
            "c.phone, c.email, c.address, c.is_active "
            "FROM patients p JOIN insurance_companies c ON c.id = p.insurance_company_id"
        )
    ).fetchall()
    for row in linked:
        provider_by_name = connection.execute(
            sa.text(
                "SELECT id, payer_id FROM insurance_providers "
                "WHERE hospital_id = :hospital_id AND name = :name"
            ),
            {"hospital_id": row.hospital_id, "name": row.name},
        ).first()
        provider_by_payer_id = None
        if row.payer_id is not None:
            provider_by_payer_id = connection.execute(
                sa.text(
                    "SELECT id FROM insurance_providers "
                    "WHERE hospital_id = :hospital_id AND payer_id = :payer_id"
                ),
                {"hospital_id": row.hospital_id, "payer_id": row.payer_id},
            ).first()

        if (
            provider_by_name is not None
            and provider_by_payer_id is not None
            and provider_by_name.id != provider_by_payer_id.id
        ):
            raise RuntimeError(
                f"Cannot consolidate insurance company {row.company_id}: "
                "name and payer ID match different provider rows"
            )

        if provider_by_payer_id is not None:
            # A payer ID is the stronger identity signal; this also handles
            # renamed providers without violating the tenant payer-ID unique
            # constraint during the data migration.
            provider_id = provider_by_payer_id.id
        elif provider_by_name is not None:
            if (
                row.payer_id is not None
                and provider_by_name.payer_id is not None
                and provider_by_name.payer_id != row.payer_id
            ):
                raise RuntimeError(
                    f"Cannot consolidate insurance company {row.company_id}: "
                    "the matching provider name has a different payer ID"
                )
            provider_id = provider_by_name.id
            if row.payer_id is not None and provider_by_name.payer_id is None:
                connection.execute(
                    sa.text("UPDATE insurance_providers SET payer_id = :payer_id WHERE id = :id"),
                    {"payer_id": row.payer_id, "id": provider_id},
                )
        else:
            provider_id = None

        if provider_id is None:
            provider_id = uuid.uuid4()
            connection.execute(
                sa.text(
                    "INSERT INTO insurance_providers "
                    "(id, hospital_id, name, payer_id, phone, email, address, is_active, created_at, updated_at) "
                    "VALUES (:id, :hospital_id, :name, :payer_id, :phone, :email, :address, :is_active, now(), now())"
                ),
                {
                    "id": provider_id,
                    "hospital_id": row.hospital_id,
                    "name": row.name,
                    "payer_id": row.payer_id,
                    "phone": row.phone,
                    "email": row.email,
                    "address": row.address,
                    "is_active": row.is_active,
                },
            )
        connection.execute(
            sa.text(
                "UPDATE patients SET insurance_provider_id = :provider_id "
                "WHERE hospital_id = :hospital_id AND insurance_company_id = :company_id"
            ),
            {"provider_id": provider_id, "hospital_id": row.hospital_id, "company_id": row.company_id},
        )

    # Dropping the column also removes ix_patients_hospital_insurance_company_id
    # (202606130027) and the column's own index.
    op.drop_column("patients", "insurance_company_id")


def downgrade() -> None:
    op.add_column(
        "patients",
        sa.Column("insurance_company_id", UUID(as_uuid=True), nullable=True),
    )
    op.create_index("ix_patients_insurance_company_id", "patients", ["insurance_company_id"])
    op.create_index(
        "ix_patients_hospital_insurance_company_id",
        "patients",
        ["hospital_id", "insurance_company_id"],
    )
    op.create_foreign_key(
        "fk_patients_insurance_company_id",
        "patients",
        "insurance_companies",
        ["insurance_company_id"],
        ["id"],
        ondelete="SET NULL",
    )

    connection = op.get_bind()
    # Best-effort reverse mapping by payer name within the same hospital.
    connection.execute(
        sa.text(
            "UPDATE patients p SET insurance_company_id = c.id "
            "FROM insurance_providers ip JOIN insurance_companies c "
            "ON c.hospital_id = ip.hospital_id AND c.name = ip.name "
            "WHERE p.insurance_provider_id = ip.id AND p.hospital_id = ip.hospital_id"
        )
    )

    op.drop_constraint("fk_patients_insurance_provider_id", "patients", type_="foreignkey")
    op.drop_index("ix_patients_hospital_insurance_provider_id", table_name="patients")
    op.drop_index("ix_patients_insurance_provider_id", table_name="patients")
    op.drop_column("patients", "insurance_provider_id")
