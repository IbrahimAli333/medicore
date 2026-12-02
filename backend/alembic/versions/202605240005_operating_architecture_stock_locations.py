"""operating architecture stock locations and transfers

Revision ID: 202605240005
Revises: 202605240004
Create Date: 2026-05-24
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202605240005"
down_revision: Optional[str] = "202605240004"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None


CARE_BY_CODE = {
    "CARD": "cardiology",
    "ER": "emergency",
    "FIN": "billing",
    "BILL": "billing",
    "INS": "billing",
    "LAB": "laboratory",
    "RAD": "radiology",
    "PHARM": "pharmacy",
    "HR": "administration",
    "RECP": "ambulator",
}


def _care_setting(code: str, name: str) -> str:
    code_upper = (code or "").upper()
    name_lower = (name or "").lower()
    if code_upper in CARE_BY_CODE:
        return CARE_BY_CODE[code_upper]
    if "trauma" in name_lower:
        return "traumatology"
    if "dent" in name_lower:
        return "dentistry"
    if "surg" in name_lower:
        return "operating_room"
    if "icu" in name_lower or "intensive" in name_lower:
        return "icu"
    if "pharm" in name_lower:
        return "pharmacy"
    if "lab" in name_lower:
        return "laboratory"
    if "radio" in name_lower or "imag" in name_lower:
        return "radiology"
    if "card" in name_lower:
        return "cardiology"
    return "administration"


def _location_type(care_setting: str) -> str:
    return {
        "pharmacy": "pharmacy",
        "laboratory": "lab_stock",
        "radiology": "radiology_stock",
        "emergency": "emergency_stock",
        "operating_room": "operating_room",
        "icu": "ward_stock",
        "ward": "ward_stock",
    }.get(care_setting, "department_depot")


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE user_role ADD VALUE IF NOT EXISTS 'department_manager'")

    op.add_column("departments", sa.Column("care_setting", sa.String(length=50), nullable=True))
    op.create_index(op.f("ix_departments_care_setting"), "departments", ["care_setting"], unique=False)
    op.add_column("staff_profiles", sa.Column("care_setting", sa.String(length=50), nullable=True))
    op.create_index(op.f("ix_staff_profiles_care_setting"), "staff_profiles", ["care_setting"], unique=False)
    op.add_column("appointments", sa.Column("care_setting", sa.String(length=50), nullable=True))
    op.create_index(op.f("ix_appointments_care_setting"), "appointments", ["care_setting"], unique=False)
    op.add_column("visits", sa.Column("care_setting", sa.String(length=50), nullable=True))
    op.create_index(op.f("ix_visits_care_setting"), "visits", ["care_setting"], unique=False)

    conn = op.get_bind()
    departments = conn.execute(sa.text("SELECT id, code, name FROM departments")).mappings().all()
    for department in departments:
        conn.execute(
            sa.text("UPDATE departments SET care_setting = :care_setting WHERE id = :id"),
            {"id": department["id"], "care_setting": _care_setting(department["code"], department["name"])},
        )
    op.alter_column("departments", "care_setting", existing_type=sa.String(length=50), nullable=False)
    op.execute(
        """
        UPDATE staff_profiles
        SET care_setting = departments.care_setting
        FROM departments
        WHERE staff_profiles.department_id = departments.id
        """
    )
    op.execute("UPDATE appointments SET care_setting = COALESCE(departments.care_setting, 'ambulator') FROM departments WHERE appointments.department_id = departments.id")
    op.execute("UPDATE appointments SET care_setting = 'ambulator' WHERE care_setting IS NULL")
    op.alter_column("appointments", "care_setting", existing_type=sa.String(length=50), nullable=False)
    op.execute("UPDATE visits SET care_setting = COALESCE(departments.care_setting, 'ambulator') FROM departments WHERE visits.department_id = departments.id")
    op.execute("UPDATE visits SET care_setting = 'ambulator' WHERE care_setting IS NULL")
    op.alter_column("visits", "care_setting", existing_type=sa.String(length=50), nullable=False)

    op.create_table(
        "inventory_stock_locations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("care_setting", sa.String(length=50), nullable=False),
        sa.Column("location_type", sa.String(length=50), nullable=False),
        sa.Column("manager_staff_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["manager_staff_id"], ["staff_profiles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code", name="uq_inventory_stock_locations_code"),
    )
    for column in ("code", "created_by_id", "department_id", "is_active", "location_type", "manager_staff_id", "name", "updated_by_id"):
        op.create_index(op.f(f"ix_inventory_stock_locations_{column}"), "inventory_stock_locations", [column], unique=False)
    op.create_index("ix_inventory_stock_locations_department_active", "inventory_stock_locations", ["department_id", "is_active"], unique=False)
    op.create_index("ix_inventory_stock_locations_care_type", "inventory_stock_locations", ["care_setting", "location_type"], unique=False)

    location_rows: list[dict] = [
        {
            "id": uuid.uuid4(),
            "name": "Central Warehouse",
            "code": "CENTRAL-WH",
            "department_id": None,
            "care_setting": "administration",
            "location_type": "central_warehouse",
            "is_active": True,
            "notes": "Default central warehouse depot.",
        },
        {
            "id": uuid.uuid4(),
            "name": "Central Pharmacy",
            "code": "CENTRAL-PHARM",
            "department_id": None,
            "care_setting": "pharmacy",
            "location_type": "pharmacy",
            "is_active": True,
            "notes": "Default central pharmacy depot.",
        },
    ]
    department_location: dict[str, uuid.UUID] = {}
    for department in departments:
        care = _care_setting(department["code"], department["name"])
        location_id = uuid.uuid4()
        department_location[str(department["id"])] = location_id
        location_rows.append(
            {
                "id": location_id,
                "name": f"{department['name']} Depo",
                "code": f"{department['code']}-DEPO".upper(),
                "department_id": department["id"],
                "care_setting": care,
                "location_type": _location_type(care),
                "is_active": True,
                "notes": "Department stock depot.",
            }
        )

    stock_locations = sa.table(
        "inventory_stock_locations",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("name", sa.String),
        sa.column("code", sa.String),
        sa.column("department_id", postgresql.UUID(as_uuid=True)),
        sa.column("care_setting", sa.String),
        sa.column("location_type", sa.String),
        sa.column("is_active", sa.Boolean),
        sa.column("notes", sa.Text),
    )
    op.bulk_insert(stock_locations, location_rows)
    central_warehouse_id = location_rows[0]["id"]

    op.add_column("inventory_stock_lots", sa.Column("location_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("inventory_stock_lots", sa.Column("care_setting", sa.String(length=50), nullable=True))
    op.create_foreign_key(
        "fk_inventory_stock_lots_location_id",
        "inventory_stock_lots",
        "inventory_stock_locations",
        ["location_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(op.f("ix_inventory_stock_lots_location_id"), "inventory_stock_lots", ["location_id"], unique=False)
    op.create_index(op.f("ix_inventory_stock_lots_care_setting"), "inventory_stock_lots", ["care_setting"], unique=False)
    op.create_index("ix_inventory_stock_lots_location_status", "inventory_stock_lots", ["location_id", "status"], unique=False)
    op.create_index("ix_inventory_stock_lots_care_status", "inventory_stock_lots", ["care_setting", "status"], unique=False)
    op.drop_constraint("uq_inventory_stock_lot_identity", "inventory_stock_lots", type_="unique")
    op.create_unique_constraint(
        "uq_inventory_stock_lot_identity",
        "inventory_stock_lots",
        ["item_id", "location_id", "lot_number", "batch_number", "serial_number"],
    )

    for department_id, location_id in department_location.items():
        conn.execute(
            sa.text(
                """
                UPDATE inventory_stock_lots
                SET location_id = :location_id
                WHERE department_id = :department_id
                """
            ),
            {"location_id": location_id, "department_id": department_id},
        )
    conn.execute(
        sa.text("UPDATE inventory_stock_lots SET location_id = :location_id WHERE location_id IS NULL"),
        {"location_id": central_warehouse_id},
    )
    op.execute(
        """
        UPDATE inventory_stock_lots
        SET care_setting = inventory_stock_locations.care_setting
        FROM inventory_stock_locations
        WHERE inventory_stock_lots.location_id = inventory_stock_locations.id
        """
    )

    op.add_column("inventory_stock_movements", sa.Column("source_location_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("inventory_stock_movements", sa.Column("destination_location_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("inventory_stock_movements", sa.Column("care_setting", sa.String(length=50), nullable=True))
    op.create_foreign_key("fk_inventory_stock_movements_source_location_id", "inventory_stock_movements", "inventory_stock_locations", ["source_location_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_inventory_stock_movements_destination_location_id", "inventory_stock_movements", "inventory_stock_locations", ["destination_location_id"], ["id"], ondelete="SET NULL")
    op.create_index(op.f("ix_inventory_stock_movements_source_location_id"), "inventory_stock_movements", ["source_location_id"], unique=False)
    op.create_index(op.f("ix_inventory_stock_movements_destination_location_id"), "inventory_stock_movements", ["destination_location_id"], unique=False)
    op.create_index(op.f("ix_inventory_stock_movements_care_setting"), "inventory_stock_movements", ["care_setting"], unique=False)
    op.create_index("ix_inventory_stock_movements_source_location_time", "inventory_stock_movements", ["source_location_id", "performed_at"], unique=False)
    op.create_index("ix_inventory_stock_movements_destination_location_time", "inventory_stock_movements", ["destination_location_id", "performed_at"], unique=False)
    op.execute(
        """
        UPDATE inventory_stock_movements
        SET source_location_id = inventory_stock_lots.location_id,
            destination_location_id = inventory_stock_lots.location_id,
            care_setting = inventory_stock_lots.care_setting
        FROM inventory_stock_lots
        WHERE inventory_stock_movements.stock_lot_id = inventory_stock_lots.id
        """
    )

    op.create_table(
        "inventory_stock_transfers",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("transfer_number", sa.String(length=80), nullable=False),
        sa.Column("from_location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("to_location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_stock_lot_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("destination_stock_lot_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("quantity", sa.Numeric(12, 2), nullable=False),
        sa.Column("lot_number", sa.String(length=120), nullable=True),
        sa.Column("batch_number", sa.String(length=120), nullable=True),
        sa.Column("expiration_date", sa.Date(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("comments", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("requested_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejected_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("cancel_reason", sa.Text(), nullable=True),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["approved_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["cancelled_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["completed_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["destination_stock_lot_id"], ["inventory_stock_lots.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["from_location_id"], ["inventory_stock_locations.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["item_id"], ["inventory_items.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["rejected_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["requested_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_stock_lot_id"], ["inventory_stock_lots.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["to_location_id"], ["inventory_stock_locations.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in (
        "approved_by_id",
        "batch_number",
        "cancelled_at",
        "cancelled_by_id",
        "completed_at",
        "completed_by_id",
        "created_by_id",
        "destination_stock_lot_id",
        "expiration_date",
        "from_location_id",
        "item_id",
        "lot_number",
        "rejected_at",
        "rejected_by_id",
        "requested_at",
        "requested_by_id",
        "source_stock_lot_id",
        "status",
        "to_location_id",
        "transfer_number",
        "updated_by_id",
    ):
        op.create_index(op.f(f"ix_inventory_stock_transfers_{column}"), "inventory_stock_transfers", [column], unique=column == "transfer_number")
    op.create_index("ix_inventory_stock_transfers_status_created", "inventory_stock_transfers", ["status", "created_at"], unique=False)
    op.create_index("ix_inventory_stock_transfers_from_status", "inventory_stock_transfers", ["from_location_id", "status"], unique=False)
    op.create_index("ix_inventory_stock_transfers_to_status", "inventory_stock_transfers", ["to_location_id", "status"], unique=False)
    op.create_index("ix_inventory_stock_transfers_item_status", "inventory_stock_transfers", ["item_id", "status"], unique=False)

    op.add_column("inventory_audit_events", sa.Column("transfer_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key("fk_inventory_audit_events_transfer_id", "inventory_audit_events", "inventory_stock_transfers", ["transfer_id"], ["id"], ondelete="SET NULL")
    op.create_index(op.f("ix_inventory_audit_events_transfer_id"), "inventory_audit_events", ["transfer_id"], unique=False)

    stock_modules = ("doctor", "nurse", "lab_technician", "radiology_technician", "radiologist", "pharmacist", "department_manager")
    roles_sql = ", ".join(f"'{role}'" for role in stock_modules)
    staff_rows = conn.execute(
        sa.text(
            f"""
            SELECT sp.id
            FROM staff_profiles sp
            JOIN users u ON u.id = sp.user_id
            WHERE u.role::text IN ({roles_sql})
            """
        )
    ).mappings().all()
    for staff in staff_rows:
        existing = conn.execute(
            sa.text(
                """
                SELECT id
                FROM staff_module_assignments
                WHERE staff_profile_id = :staff_profile_id AND module_key = 'inventory'
                """
            ),
            {"staff_profile_id": staff["id"]},
        ).first()
        if existing:
            conn.execute(
                sa.text(
                    """
                    UPDATE staff_module_assignments
                    SET is_active = TRUE, updated_at = now()
                    WHERE staff_profile_id = :staff_profile_id AND module_key = 'inventory'
                    """
                ),
                {"staff_profile_id": staff["id"]},
            )
        else:
            conn.execute(
                sa.text(
                    """
                    INSERT INTO staff_module_assignments (id, staff_profile_id, module_key, is_active, created_at, updated_at)
                    VALUES (:id, :staff_profile_id, 'inventory', TRUE, now(), now())
                    """
                ),
                {"id": uuid.uuid4(), "staff_profile_id": staff["id"]},
            )


def downgrade() -> None:
    op.drop_index(op.f("ix_inventory_audit_events_transfer_id"), table_name="inventory_audit_events")
    op.drop_constraint("fk_inventory_audit_events_transfer_id", "inventory_audit_events", type_="foreignkey")
    op.drop_column("inventory_audit_events", "transfer_id")
    op.drop_table("inventory_stock_transfers")
    op.drop_index("ix_inventory_stock_movements_destination_location_time", table_name="inventory_stock_movements")
    op.drop_index("ix_inventory_stock_movements_source_location_time", table_name="inventory_stock_movements")
    op.drop_index(op.f("ix_inventory_stock_movements_care_setting"), table_name="inventory_stock_movements")
    op.drop_index(op.f("ix_inventory_stock_movements_destination_location_id"), table_name="inventory_stock_movements")
    op.drop_index(op.f("ix_inventory_stock_movements_source_location_id"), table_name="inventory_stock_movements")
    op.drop_constraint("fk_inventory_stock_movements_destination_location_id", "inventory_stock_movements", type_="foreignkey")
    op.drop_constraint("fk_inventory_stock_movements_source_location_id", "inventory_stock_movements", type_="foreignkey")
    op.drop_column("inventory_stock_movements", "care_setting")
    op.drop_column("inventory_stock_movements", "destination_location_id")
    op.drop_column("inventory_stock_movements", "source_location_id")
    op.drop_constraint("uq_inventory_stock_lot_identity", "inventory_stock_lots", type_="unique")
    op.create_unique_constraint(
        "uq_inventory_stock_lot_identity",
        "inventory_stock_lots",
        ["item_id", "department_id", "lot_number", "batch_number", "serial_number"],
    )
    op.drop_index("ix_inventory_stock_lots_care_status", table_name="inventory_stock_lots")
    op.drop_index("ix_inventory_stock_lots_location_status", table_name="inventory_stock_lots")
    op.drop_index(op.f("ix_inventory_stock_lots_care_setting"), table_name="inventory_stock_lots")
    op.drop_index(op.f("ix_inventory_stock_lots_location_id"), table_name="inventory_stock_lots")
    op.drop_constraint("fk_inventory_stock_lots_location_id", "inventory_stock_lots", type_="foreignkey")
    op.drop_column("inventory_stock_lots", "care_setting")
    op.drop_column("inventory_stock_lots", "location_id")
    op.drop_table("inventory_stock_locations")
    op.drop_index(op.f("ix_visits_care_setting"), table_name="visits")
    op.drop_column("visits", "care_setting")
    op.drop_index(op.f("ix_appointments_care_setting"), table_name="appointments")
    op.drop_column("appointments", "care_setting")
    op.drop_index(op.f("ix_staff_profiles_care_setting"), table_name="staff_profiles")
    op.drop_column("staff_profiles", "care_setting")
    op.drop_index(op.f("ix_departments_care_setting"), table_name="departments")
    op.drop_column("departments", "care_setting")

    op.execute("UPDATE users SET role = 'hr_staff' WHERE role::text = 'department_manager'")
    op.execute("ALTER TYPE user_role RENAME TO user_role_old")
    op.execute(
        """
        CREATE TYPE user_role AS ENUM (
            'admin', 'doctor', 'nurse', 'receptionist', 'finance_staff',
            'billing_officer', 'insurance_officer', 'lab_technician',
            'radiology_technician', 'radiologist', 'pharmacist',
            'inventory_manager', 'hr_staff'
        )
        """
    )
    op.execute("ALTER TABLE users ALTER COLUMN role TYPE user_role USING role::text::user_role")
    op.execute("DROP TYPE user_role_old")
