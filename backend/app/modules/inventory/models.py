from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.enums import CareSetting
from app.models.tenant import TenantScopedMixin


class InventoryCategory(TenantScopedMixin, Base):
    __tablename__ = "inventory_categories"
    __table_args__ = (
        UniqueConstraint("hospital_id", "code", name="uq_inventory_categories_hospital_code"),
        Index("ix_inventory_categories_active_name", "is_active", "name"),
        Index("ix_inventory_categories_type_active", "item_type", "is_active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    item_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    items = relationship("InventoryItem", back_populates="category")


class InventoryUnit(TenantScopedMixin, Base):
    __tablename__ = "inventory_units"
    __table_args__ = (
        UniqueConstraint("hospital_id", "code", name="uq_inventory_units_hospital_code"),
        Index("ix_inventory_units_active_name", "is_active", "name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    abbreviation: Mapped[str] = mapped_column(String(32), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    items = relationship("InventoryItem", back_populates="unit")


class InventoryVendor(TenantScopedMixin, Base):
    __tablename__ = "inventory_vendors"
    __table_args__ = (
        UniqueConstraint("hospital_id", "code", name="uq_inventory_vendors_hospital_code"),
        Index("ix_inventory_vendors_active_name", "is_active", "name"),
        Index("ix_inventory_vendors_rating_active", "quality_rating", "is_active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    contact_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    phone: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    payment_terms: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    lead_time_days: Mapped[int] = mapped_column(nullable=False, default=0)
    quality_rating: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    items = relationship("InventoryItem", back_populates="preferred_vendor")
    purchase_orders = relationship("InventoryPurchaseOrder", back_populates="vendor")


class InventoryItem(TenantScopedMixin, Base):
    __tablename__ = "inventory_items"
    __table_args__ = (
        UniqueConstraint("hospital_id", "item_code", name="uq_inventory_items_hospital_item_code"),
        UniqueConstraint("hospital_id", "barcode", name="uq_inventory_items_hospital_barcode"),
        Index("ix_inventory_items_type_active_name", "item_type", "is_active", "name"),
        Index("ix_inventory_items_category_active", "category_id", "is_active"),
        Index("ix_inventory_items_vendor_active", "preferred_vendor_id", "is_active"),
        Index("ix_inventory_items_medication_active", "medication_id", "is_active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    item_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    item_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    category_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_categories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    unit_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_units.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    preferred_vendor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_vendors.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    medication_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pharmacy_medication_catalog.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    sku: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    barcode: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    manufacturer: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    model_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    track_lot: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    track_expiration: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    reusable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    chargeable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    billing_code: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)
    low_stock_threshold: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    reorder_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    standard_unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    metadata_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    category = relationship("InventoryCategory", back_populates="items")
    unit = relationship("InventoryUnit", back_populates="items")
    preferred_vendor = relationship("InventoryVendor", back_populates="items")
    medication = relationship("MedicationCatalog")
    stock_lots = relationship("InventoryStockLot", back_populates="item")
    movements = relationship("InventoryStockMovement", back_populates="item")
    purchase_order_lines = relationship("InventoryPurchaseOrderLine", back_populates="item")


class InventoryStockLocation(TenantScopedMixin, Base):
    __tablename__ = "inventory_stock_locations"
    __table_args__ = (
        UniqueConstraint("hospital_id", "code", name="uq_inventory_stock_locations_hospital_code"),
        Index("ix_inventory_stock_locations_department_active", "department_id", "is_active"),
        Index("ix_inventory_stock_locations_care_type", "care_setting", "location_type"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    care_setting: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default=CareSetting.administration.value,
        index=True,
    )
    location_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    manager_staff_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("staff_profiles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    department = relationship("Department", back_populates="stock_locations")
    manager_staff = relationship("StaffProfile")
    stock_lots = relationship("InventoryStockLot", back_populates="location")
    outgoing_transfers = relationship(
        "InventoryStockTransfer",
        back_populates="from_location",
        foreign_keys="InventoryStockTransfer.from_location_id",
    )
    incoming_transfers = relationship(
        "InventoryStockTransfer",
        back_populates="to_location",
        foreign_keys="InventoryStockTransfer.to_location_id",
    )


class InventoryStockLot(TenantScopedMixin, Base):
    __tablename__ = "inventory_stock_lots"
    __table_args__ = (
        UniqueConstraint(
            "hospital_id",
            "item_id",
            "department_id",
            "location_id",
            "lot_number",
            "batch_number",
            "serial_number",
            name="uq_inventory_stock_lot_identity",
            postgresql_nulls_not_distinct=True,
        ),
        Index("ix_inventory_stock_lots_item_status", "item_id", "status"),
        Index("ix_inventory_stock_lots_location_status", "location_id", "status"),
        Index("ix_inventory_stock_lots_department_status", "department_id", "status"),
        Index("ix_inventory_stock_lots_care_status", "care_setting", "status"),
        Index("ix_inventory_stock_lots_expiration_status", "expiration_date", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_items.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    location_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_stock_locations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    care_setting: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    vendor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_vendors.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    purchase_order_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_purchase_orders.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    purchase_order_line_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_purchase_order_lines.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    lot_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    batch_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    serial_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    expiration_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    received_date: Mapped[date] = mapped_column(Date, nullable=False, default=date.today, index=True)
    quantity_on_hand: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    quantity_reserved: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="available", index=True)
    quarantine_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    item = relationship("InventoryItem", back_populates="stock_lots")
    department = relationship("Department")
    location = relationship("InventoryStockLocation", back_populates="stock_lots")
    vendor = relationship("InventoryVendor")
    purchase_order = relationship("InventoryPurchaseOrder")
    purchase_order_line = relationship("InventoryPurchaseOrderLine")
    movements = relationship("InventoryStockMovement", back_populates="stock_lot")

    @property
    def quantity_available(self) -> Decimal:
        return self.quantity_on_hand - self.quantity_reserved


class InventoryStockMovement(TenantScopedMixin, Base):
    __tablename__ = "inventory_stock_movements"
    __table_args__ = (
        Index("ix_inventory_stock_movements_item_time", "item_id", "performed_at"),
        Index("ix_inventory_stock_movements_lot_time", "stock_lot_id", "performed_at"),
        Index("ix_inventory_stock_movements_type_time", "movement_type", "performed_at"),
        Index("ix_inventory_stock_movements_reference", "reference_type", "reference_id"),
        Index("ix_inventory_stock_movements_department_time", "department_id", "performed_at"),
        Index("ix_inventory_stock_movements_source_location_time", "source_location_id", "performed_at"),
        Index("ix_inventory_stock_movements_destination_location_time", "destination_location_id", "performed_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_items.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    stock_lot_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_stock_lots.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    movement_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    source_department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    destination_department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    source_location_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_stock_locations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    destination_location_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_stock_locations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    care_setting: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    lot_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    batch_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    expiration_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    reference_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)
    reference_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)
    billing_line_item_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("billing_line_items.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    performed_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    performed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    item = relationship("InventoryItem", back_populates="movements")
    stock_lot = relationship("InventoryStockLot", back_populates="movements")
    department = relationship("Department", foreign_keys=[department_id])
    source_department = relationship("Department", foreign_keys=[source_department_id])
    destination_department = relationship("Department", foreign_keys=[destination_department_id])
    source_location = relationship("InventoryStockLocation", foreign_keys=[source_location_id])
    destination_location = relationship("InventoryStockLocation", foreign_keys=[destination_location_id])
    performed_by = relationship("User")
    billing_line_item = relationship("BillingLineItem")


class InventoryStockTransfer(TenantScopedMixin, Base):
    __tablename__ = "inventory_stock_transfers"
    __table_args__ = (
        UniqueConstraint("hospital_id", "transfer_number", name="uq_inventory_stock_transfers_hospital_transfer_number"),
        Index("ix_inventory_stock_transfers_status_created", "status", "created_at"),
        Index("ix_inventory_stock_transfers_from_status", "from_location_id", "status"),
        Index("ix_inventory_stock_transfers_to_status", "to_location_id", "status"),
        Index("ix_inventory_stock_transfers_item_status", "item_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    transfer_number: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    from_location_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_stock_locations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    to_location_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_stock_locations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_items.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    source_stock_lot_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_stock_lots.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    destination_stock_lot_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_stock_lots.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    lot_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    batch_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    expiration_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    comments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="draft", index=True)
    requested_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    requested_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    approved_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    rejected_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    rejected_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    completed_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    cancelled_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancel_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    from_location = relationship(
        "InventoryStockLocation",
        foreign_keys=[from_location_id],
        back_populates="outgoing_transfers",
    )
    to_location = relationship(
        "InventoryStockLocation",
        foreign_keys=[to_location_id],
        back_populates="incoming_transfers",
    )
    item = relationship("InventoryItem")
    source_stock_lot = relationship("InventoryStockLot", foreign_keys=[source_stock_lot_id])
    destination_stock_lot = relationship("InventoryStockLot", foreign_keys=[destination_stock_lot_id])
    requested_by = relationship("User", foreign_keys=[requested_by_id])
    approved_by = relationship("User", foreign_keys=[approved_by_id])
    rejected_by = relationship("User", foreign_keys=[rejected_by_id])
    completed_by = relationship("User", foreign_keys=[completed_by_id])
    cancelled_by = relationship("User", foreign_keys=[cancelled_by_id])
    created_by = relationship("User", foreign_keys=[created_by_id])


class InventoryPurchaseOrder(TenantScopedMixin, Base):
    __tablename__ = "inventory_purchase_orders"
    __table_args__ = (
        UniqueConstraint("hospital_id", "po_number", name="uq_inventory_purchase_orders_hospital_po_number"),
        Index("ix_inventory_purchase_orders_vendor_status", "vendor_id", "status"),
        Index("ix_inventory_purchase_orders_status_ordered", "status", "ordered_at"),
        Index("ix_inventory_purchase_orders_expected_status", "expected_at", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    po_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    vendor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_vendors.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="draft", index=True)
    requested_by_department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    ordered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    expected_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    approved_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    cancel_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    subtotal_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    vendor = relationship("InventoryVendor", back_populates="purchase_orders")
    requested_by_department = relationship("Department")
    approved_by = relationship("User", foreign_keys=[approved_by_id])
    lines = relationship(
        "InventoryPurchaseOrderLine",
        back_populates="purchase_order",
        cascade="all, delete-orphan",
        order_by="InventoryPurchaseOrderLine.created_at",
    )
    audit_events = relationship(
        "InventoryAuditEvent",
        back_populates="purchase_order",
        foreign_keys="InventoryAuditEvent.purchase_order_id",
    )


class InventoryPurchaseOrderLine(TenantScopedMixin, Base):
    __tablename__ = "inventory_purchase_order_lines"
    __table_args__ = (
        Index("ix_inventory_purchase_order_lines_po_status", "purchase_order_id", "status"),
        Index("ix_inventory_purchase_order_lines_item_status", "item_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    purchase_order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_purchase_orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_items.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    quantity_ordered: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    quantity_received: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    line_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="open", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    purchase_order = relationship("InventoryPurchaseOrder", back_populates="lines")
    item = relationship("InventoryItem", back_populates="purchase_order_lines")


class InventoryAuditEvent(TenantScopedMixin, Base):
    __tablename__ = "inventory_audit_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["hospital_id", "actor_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_inventory_audit_events_actor_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "item_id"],
            ["inventory_items.hospital_id", "inventory_items.id"],
            name="fk_tenant_inventory_audit_events_item_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "stock_lot_id"],
            ["inventory_stock_lots.hospital_id", "inventory_stock_lots.id"],
            name="fk_tenant_inventory_audit_events_stock_lot_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "movement_id"],
            ["inventory_stock_movements.hospital_id", "inventory_stock_movements.id"],
            name="fk_tenant_inventory_audit_events_movement_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "purchase_order_id"],
            ["inventory_purchase_orders.hospital_id", "inventory_purchase_orders.id"],
            name="fk_tenant_inventory_audit_events_purchase_order_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "transfer_id"],
            ["inventory_stock_transfers.hospital_id", "inventory_stock_transfers.id"],
            name="fk_tenant_inventory_audit_events_transfer_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "vendor_id"],
            ["inventory_vendors.hospital_id", "inventory_vendors.id"],
            name="fk_tenant_inventory_audit_events_vendor_id",
        ),
        Index("ix_inventory_audit_events_entity", "entity_type", "entity_id"),
        Index("ix_inventory_audit_events_item_created", "item_id", "created_at"),
        Index("ix_inventory_audit_events_stock_created", "stock_lot_id", "created_at"),
        Index("ix_inventory_audit_events_po_created", "purchase_order_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    item_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_items.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    stock_lot_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_stock_lots.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    movement_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_stock_movements.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    purchase_order_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_purchase_orders.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    transfer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_stock_transfers.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    vendor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_vendors.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    details: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    actor = relationship("User", foreign_keys=[actor_id])
    item = relationship("InventoryItem", foreign_keys=[item_id])
    stock_lot = relationship("InventoryStockLot", foreign_keys=[stock_lot_id])
    movement = relationship("InventoryStockMovement", foreign_keys=[movement_id])
    purchase_order = relationship("InventoryPurchaseOrder", back_populates="audit_events", foreign_keys=[purchase_order_id])
    transfer = relationship("InventoryStockTransfer", foreign_keys=[transfer_id])
    vendor = relationship("InventoryVendor", foreign_keys=[vendor_id])
