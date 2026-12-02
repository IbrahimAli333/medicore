from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import CareSetting


class InventoryItemType(str, Enum):
    medication = "medication"
    consumable = "consumable"
    equipment = "equipment"
    supply = "supply"


class InventoryStockStatus(str, Enum):
    available = "available"
    quarantined = "quarantined"
    expired = "expired"
    depleted = "depleted"


class InventoryMovementType(str, Enum):
    receive = "receive"
    transfer = "transfer"
    allocate = "allocate"
    consume = "consume"
    return_stock = "return"
    adjust = "adjust"
    quarantine_expired = "quarantine_expired"
    pharmacy_dispense = "pharmacy_dispense"
    laboratory_usage = "laboratory_usage"
    imaging_usage = "imaging_usage"


class InventoryLocationType(str, Enum):
    central_warehouse = "central_warehouse"
    pharmacy = "pharmacy"
    department_depot = "department_depot"
    operating_room = "operating_room"
    ward_stock = "ward_stock"
    emergency_stock = "emergency_stock"
    lab_stock = "lab_stock"
    radiology_stock = "radiology_stock"


class InventoryTransferStatus(str, Enum):
    draft = "draft"
    requested = "requested"
    approved = "approved"
    in_transit = "in_transit"
    completed = "completed"
    rejected = "rejected"
    cancelled = "cancelled"


class PurchaseOrderStatus(str, Enum):
    draft = "draft"
    submitted = "submitted"
    approved = "approved"
    partially_received = "partially_received"
    completed = "completed"
    cancelled = "cancelled"


class InventoryCategoryBase(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    item_type: Optional[InventoryItemType] = None
    description: Optional[str] = None
    is_active: bool = True


class InventoryCategoryCreate(InventoryCategoryBase):
    pass


class InventoryCategoryUpdate(BaseModel):
    code: Optional[str] = Field(default=None, min_length=1, max_length=64)
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    item_type: Optional[InventoryItemType] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class InventoryCategoryRead(InventoryCategoryBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class InventoryUnitBase(BaseModel):
    code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=120)
    abbreviation: str = Field(min_length=1, max_length=32)
    is_active: bool = True


class InventoryUnitCreate(InventoryUnitBase):
    pass


class InventoryUnitUpdate(BaseModel):
    code: Optional[str] = Field(default=None, min_length=1, max_length=32)
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    abbreviation: Optional[str] = Field(default=None, min_length=1, max_length=32)
    is_active: Optional[bool] = None


class InventoryUnitRead(InventoryUnitBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class InventoryVendorBase(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    contact_name: Optional[str] = Field(default=None, max_length=255)
    email: Optional[str] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=80)
    address: Optional[str] = None
    payment_terms: Optional[str] = Field(default=None, max_length=120)
    lead_time_days: int = Field(default=0, ge=0, le=365)
    quality_rating: Optional[str] = Field(default=None, max_length=50)
    is_active: bool = True


class InventoryVendorCreate(InventoryVendorBase):
    pass


class InventoryVendorUpdate(BaseModel):
    code: Optional[str] = Field(default=None, min_length=1, max_length=64)
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    contact_name: Optional[str] = Field(default=None, max_length=255)
    email: Optional[str] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=80)
    address: Optional[str] = None
    payment_terms: Optional[str] = Field(default=None, max_length=120)
    lead_time_days: Optional[int] = Field(default=None, ge=0, le=365)
    quality_rating: Optional[str] = Field(default=None, max_length=50)
    is_active: Optional[bool] = None


class InventoryVendorRead(InventoryVendorBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class InventoryDepartmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    care_setting: Optional[CareSetting] = None


class InventoryDepartmentOptionRead(BaseModel):
    """Minimal active department identity exposed to inventory workflows."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str


class InventoryUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    role: str


class InventoryStaffRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: str
    title: Optional[str] = None
    user: Optional[InventoryUserRead] = None


class InventoryStockLocationBase(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    code: str = Field(min_length=1, max_length=80)
    department_id: Optional[UUID] = None
    care_setting: CareSetting = CareSetting.administration
    location_type: InventoryLocationType
    manager_staff_id: Optional[UUID] = None
    is_active: bool = True
    notes: Optional[str] = None


class InventoryStockLocationCreate(InventoryStockLocationBase):
    pass


class InventoryStockLocationUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    code: Optional[str] = Field(default=None, min_length=1, max_length=80)
    department_id: Optional[UUID] = None
    care_setting: Optional[CareSetting] = None
    location_type: Optional[InventoryLocationType] = None
    manager_staff_id: Optional[UUID] = None
    is_active: Optional[bool] = None
    notes: Optional[str] = None


class InventoryStockLocationRead(InventoryStockLocationBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    department: Optional[InventoryDepartmentRead] = None
    manager_staff: Optional[InventoryStaffRead] = None
    stock_value: Decimal = Decimal("0.00")
    available_quantity: Decimal = Decimal("0.00")
    low_stock_count: int = 0
    expiring_count: int = 0


class InventoryMedicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    form: str
    strength: str
    route: str


class InventoryItemBase(BaseModel):
    item_code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None
    item_type: InventoryItemType
    category_id: Optional[UUID] = None
    unit_id: Optional[UUID] = None
    preferred_vendor_id: Optional[UUID] = None
    medication_id: Optional[UUID] = None
    sku: Optional[str] = Field(default=None, max_length=100)
    barcode: Optional[str] = Field(default=None, max_length=128)
    manufacturer: Optional[str] = Field(default=None, max_length=255)
    model_number: Optional[str] = Field(default=None, max_length=120)
    track_lot: bool = True
    track_expiration: bool = False
    reusable: bool = False
    chargeable: bool = False
    billing_code: Optional[str] = Field(default=None, max_length=80)
    low_stock_threshold: Decimal = Field(default=Decimal("0.00"), ge=0)
    reorder_quantity: Decimal = Field(default=Decimal("0.00"), ge=0)
    standard_unit_cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    metadata_json: Optional[dict[str, Any]] = None
    is_active: bool = True

    @model_validator(mode="after")
    def validate_medication_link(self) -> "InventoryItemBase":
        if self.medication_id and self.item_type != InventoryItemType.medication:
            raise ValueError("medication_id requires item_type=medication")
        return self


class InventoryItemCreate(InventoryItemBase):
    pass


class InventoryItemUpdate(BaseModel):
    item_code: Optional[str] = Field(default=None, min_length=1, max_length=64)
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = None
    item_type: Optional[InventoryItemType] = None
    category_id: Optional[UUID] = None
    unit_id: Optional[UUID] = None
    preferred_vendor_id: Optional[UUID] = None
    medication_id: Optional[UUID] = None
    sku: Optional[str] = Field(default=None, max_length=100)
    barcode: Optional[str] = Field(default=None, max_length=128)
    manufacturer: Optional[str] = Field(default=None, max_length=255)
    model_number: Optional[str] = Field(default=None, max_length=120)
    track_lot: Optional[bool] = None
    track_expiration: Optional[bool] = None
    reusable: Optional[bool] = None
    chargeable: Optional[bool] = None
    billing_code: Optional[str] = Field(default=None, max_length=80)
    low_stock_threshold: Optional[Decimal] = Field(default=None, ge=0)
    reorder_quantity: Optional[Decimal] = Field(default=None, ge=0)
    standard_unit_cost: Optional[Decimal] = Field(default=None, ge=0)
    metadata_json: Optional[dict[str, Any]] = None
    is_active: Optional[bool] = None


class InventoryItemRead(InventoryItemBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    category: Optional[InventoryCategoryRead] = None
    unit: Optional[InventoryUnitRead] = None
    preferred_vendor: Optional[InventoryVendorRead] = None
    medication: Optional[InventoryMedicationRead] = None
    current_stock: Decimal = Decimal("0.00")
    reserved_stock: Decimal = Decimal("0.00")


class InventoryStockLotRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    item_id: UUID
    department_id: Optional[UUID] = None
    location_id: Optional[UUID] = None
    care_setting: Optional[CareSetting] = None
    vendor_id: Optional[UUID] = None
    purchase_order_id: Optional[UUID] = None
    purchase_order_line_id: Optional[UUID] = None
    lot_number: Optional[str] = None
    batch_number: Optional[str] = None
    serial_number: Optional[str] = None
    expiration_date: Optional[date] = None
    received_date: date
    quantity_on_hand: Decimal
    quantity_reserved: Decimal
    quantity_available: Decimal
    unit_cost: Decimal
    status: InventoryStockStatus
    quarantine_reason: Optional[str] = None
    notes: Optional[str] = None
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    item: Optional[InventoryItemRead] = None
    department: Optional[InventoryDepartmentRead] = None
    location: Optional[InventoryStockLocationRead] = None
    vendor: Optional[InventoryVendorRead] = None


class InventoryMovementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    item_id: UUID
    stock_lot_id: Optional[UUID] = None
    movement_type: InventoryMovementType
    quantity: Decimal
    unit_cost: Decimal
    department_id: Optional[UUID] = None
    source_department_id: Optional[UUID] = None
    destination_department_id: Optional[UUID] = None
    source_location_id: Optional[UUID] = None
    destination_location_id: Optional[UUID] = None
    care_setting: Optional[CareSetting] = None
    lot_number: Optional[str] = None
    batch_number: Optional[str] = None
    expiration_date: Optional[date] = None
    reference_type: Optional[str] = None
    reference_id: Optional[str] = None
    billing_line_item_id: Optional[UUID] = None
    reason: Optional[str] = None
    notes: Optional[str] = None
    performed_by_id: Optional[UUID] = None
    performed_at: datetime
    created_at: datetime
    item: Optional[InventoryItemRead] = None
    department: Optional[InventoryDepartmentRead] = None
    source_department: Optional[InventoryDepartmentRead] = None
    destination_department: Optional[InventoryDepartmentRead] = None
    source_location: Optional[InventoryStockLocationRead] = None
    destination_location: Optional[InventoryStockLocationRead] = None
    performed_by: Optional[InventoryUserRead] = None


class InventoryReceive(BaseModel):
    item_id: UUID
    quantity: Decimal = Field(gt=0)
    department_id: Optional[UUID] = None
    location_id: Optional[UUID] = None
    care_setting: Optional[CareSetting] = None
    vendor_id: Optional[UUID] = None
    purchase_order_id: Optional[UUID] = None
    purchase_order_line_id: Optional[UUID] = None
    lot_number: Optional[str] = Field(default=None, max_length=120)
    batch_number: Optional[str] = Field(default=None, max_length=120)
    serial_number: Optional[str] = Field(default=None, max_length=120)
    expiration_date: Optional[date] = None
    received_date: Optional[date] = None
    unit_cost: Optional[Decimal] = Field(default=None, ge=0)
    notes: Optional[str] = None


class InventoryTransfer(BaseModel):
    stock_lot_id: UUID
    quantity: Decimal = Field(gt=0)
    destination_department_id: UUID
    notes: Optional[str] = None


class InventoryStockTransferCreate(BaseModel):
    from_location_id: UUID
    to_location_id: UUID
    item_id: UUID
    stock_lot_id: Optional[UUID] = None
    lot_number: Optional[str] = Field(default=None, max_length=120)
    batch_number: Optional[str] = Field(default=None, max_length=120)
    quantity: Decimal = Field(gt=0)
    reason: str = Field(min_length=1)
    comments: Optional[str] = None
    submit: bool = False


class InventoryStockTransferDecision(BaseModel):
    reason: Optional[str] = None
    comments: Optional[str] = None


class InventoryStockTransferRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    transfer_number: str
    from_location_id: UUID
    to_location_id: UUID
    item_id: UUID
    source_stock_lot_id: Optional[UUID] = None
    destination_stock_lot_id: Optional[UUID] = None
    quantity: Decimal
    lot_number: Optional[str] = None
    batch_number: Optional[str] = None
    expiration_date: Optional[date] = None
    reason: str
    comments: Optional[str] = None
    status: InventoryTransferStatus
    requested_by_id: Optional[UUID] = None
    requested_at: Optional[datetime] = None
    approved_by_id: Optional[UUID] = None
    approved_at: Optional[datetime] = None
    rejected_by_id: Optional[UUID] = None
    rejected_at: Optional[datetime] = None
    completed_by_id: Optional[UUID] = None
    completed_at: Optional[datetime] = None
    cancelled_by_id: Optional[UUID] = None
    cancelled_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    cancel_reason: Optional[str] = None
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    from_location: Optional[InventoryStockLocationRead] = None
    to_location: Optional[InventoryStockLocationRead] = None
    item: Optional[InventoryItemRead] = None
    source_stock_lot: Optional[InventoryStockLotRead] = None
    destination_stock_lot: Optional[InventoryStockLotRead] = None
    requested_by: Optional[InventoryUserRead] = None
    approved_by: Optional[InventoryUserRead] = None
    rejected_by: Optional[InventoryUserRead] = None
    completed_by: Optional[InventoryUserRead] = None
    cancelled_by: Optional[InventoryUserRead] = None


class InventoryAllocate(BaseModel):
    stock_lot_id: UUID
    quantity: Decimal = Field(gt=0)
    department_id: UUID
    notes: Optional[str] = None


class InventoryConsume(BaseModel):
    item_id: UUID
    quantity: Decimal = Field(gt=0)
    department_id: Optional[UUID] = None
    location_id: Optional[UUID] = None
    stock_lot_id: Optional[UUID] = None
    movement_type: InventoryMovementType = InventoryMovementType.consume
    reference_type: Optional[str] = Field(default=None, max_length=80)
    reference_id: Optional[str] = Field(default=None, max_length=80)
    billing_line_item_id: Optional[UUID] = None
    reason: Optional[str] = None
    notes: Optional[str] = None


class InventoryReturn(BaseModel):
    item_id: UUID
    quantity: Decimal = Field(gt=0)
    department_id: Optional[UUID] = None
    location_id: Optional[UUID] = None
    stock_lot_id: Optional[UUID] = None
    lot_number: Optional[str] = Field(default=None, max_length=120)
    batch_number: Optional[str] = Field(default=None, max_length=120)
    expiration_date: Optional[date] = None
    reason: Optional[str] = None
    notes: Optional[str] = None


class InventoryAdjust(BaseModel):
    stock_lot_id: UUID
    quantity_delta: Decimal
    reason: str = Field(min_length=1)
    notes: Optional[str] = None

    @model_validator(mode="after")
    def validate_non_zero(self) -> "InventoryAdjust":
        if self.quantity_delta == 0:
            raise ValueError("quantity_delta must not be zero")
        return self


class InventoryQuarantineExpired(BaseModel):
    before: Optional[date] = None
    reason: str = "Expired stock quarantine"


class PurchaseOrderLineCreate(BaseModel):
    item_id: UUID
    description: Optional[str] = Field(default=None, max_length=255)
    quantity_ordered: Decimal = Field(gt=0)
    unit_cost: Decimal = Field(default=Decimal("0.00"), ge=0)


class PurchaseOrderCreate(BaseModel):
    vendor_id: UUID
    requested_by_department_id: Optional[UUID] = None
    expected_at: Optional[datetime] = None
    notes: Optional[str] = None
    lines: list[PurchaseOrderLineCreate] = Field(min_length=1)


class PurchaseOrderUpdate(BaseModel):
    vendor_id: Optional[UUID] = None
    requested_by_department_id: Optional[UUID] = None
    expected_at: Optional[datetime] = None
    notes: Optional[str] = None
    lines: Optional[list[PurchaseOrderLineCreate]] = None


class PurchaseOrderReceiveLine(BaseModel):
    line_id: UUID
    quantity_received: Decimal = Field(gt=0)
    department_id: Optional[UUID] = None
    location_id: Optional[UUID] = None
    lot_number: Optional[str] = Field(default=None, max_length=120)
    batch_number: Optional[str] = Field(default=None, max_length=120)
    serial_number: Optional[str] = Field(default=None, max_length=120)
    expiration_date: Optional[date] = None
    unit_cost: Optional[Decimal] = Field(default=None, ge=0)
    notes: Optional[str] = None


class PurchaseOrderReceive(BaseModel):
    received_at: Optional[datetime] = None
    lines: list[PurchaseOrderReceiveLine] = Field(min_length=1)


class PurchaseOrderCancel(BaseModel):
    reason: str = Field(min_length=1)


class PurchaseOrderLineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    purchase_order_id: UUID
    item_id: UUID
    description: str
    quantity_ordered: Decimal
    quantity_received: Decimal
    unit_cost: Decimal
    line_total: Decimal
    status: str
    created_at: datetime
    updated_at: datetime
    item: Optional[InventoryItemRead] = None


class PurchaseOrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    po_number: str
    vendor_id: UUID
    status: PurchaseOrderStatus
    requested_by_department_id: Optional[UUID] = None
    ordered_at: Optional[datetime] = None
    expected_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    approved_at: Optional[datetime] = None
    approved_by_id: Optional[UUID] = None
    completed_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    cancel_reason: Optional[str] = None
    subtotal_amount: Decimal
    notes: Optional[str] = None
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    vendor: Optional[InventoryVendorRead] = None
    requested_by_department: Optional[InventoryDepartmentRead] = None
    approved_by: Optional[InventoryUserRead] = None
    lines: list[PurchaseOrderLineRead] = Field(default_factory=list)


class InventoryAuditEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_id: Optional[UUID] = None
    entity_type: str
    entity_id: Optional[str] = None
    action: str
    item_id: Optional[UUID] = None
    stock_lot_id: Optional[UUID] = None
    movement_id: Optional[UUID] = None
    purchase_order_id: Optional[UUID] = None
    transfer_id: Optional[UUID] = None
    vendor_id: Optional[UUID] = None
    details: Optional[dict[str, Any]] = None
    created_at: datetime
    actor: Optional[InventoryUserRead] = None


class LowStockAlert(BaseModel):
    item_id: UUID
    item_code: str
    item_name: str
    item_type: InventoryItemType
    location_id: Optional[UUID] = None
    location_name: Optional[str] = None
    department_name: Optional[str] = None
    current_stock: Decimal
    reserved_stock: Decimal
    low_stock_threshold: Decimal
    reorder_quantity: Decimal
    unit: Optional[str] = None


class ExpiringInventoryAlert(BaseModel):
    stock_lot_id: UUID
    item_id: UUID
    item_name: str
    lot_number: Optional[str] = None
    batch_number: Optional[str] = None
    department_name: Optional[str] = None
    expiration_date: date
    quantity_available: Decimal


class InventoryValuationBucket(BaseModel):
    label: str
    value: Decimal
    quantity: Decimal


class UsageTrendBucket(BaseModel):
    bucket: date
    quantity: Decimal
    value: Decimal


class VendorMetric(BaseModel):
    vendor_id: UUID
    vendor_name: str
    purchase_orders: int
    completed_orders: int
    total_spend: Decimal
    average_lead_time_days: Optional[Decimal] = None


class DepartmentConsumptionMetric(BaseModel):
    department_id: Optional[UUID] = None
    department_name: str
    quantity: Decimal
    value: Decimal


class InventoryDashboardRead(BaseModel):
    total_items: int
    active_items: int
    low_stock_count: int
    expiring_count: int
    inventory_value: Decimal
    reserved_stock_value: Decimal
    open_purchase_orders: int
    pending_approvals: int
    vendor_count: int
    usage_30d: Decimal
    low_stock_alerts: list[LowStockAlert]
    expiring_inventory: list[ExpiringInventoryAlert]
    valuation_by_type: list[InventoryValuationBucket]
    usage_trends: list[UsageTrendBucket]
    vendor_metrics: list[VendorMetric]
    department_consumption: list[DepartmentConsumptionMetric]
