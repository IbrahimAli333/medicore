from __future__ import annotations

from datetime import date
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.db.session import get_db
from app.models.enums import CareSetting, Permission
from app.models.user import User
from app.modules.common.pagination import pagination_params
from app.modules.inventory.schemas import (
    InventoryAdjust,
    InventoryAllocate,
    InventoryAuditEventRead,
    InventoryCategoryCreate,
    InventoryCategoryRead,
    InventoryCategoryUpdate,
    InventoryConsume,
    InventoryDashboardRead,
    InventoryDepartmentOptionRead,
    InventoryItemCreate,
    InventoryItemRead,
    InventoryItemType,
    InventoryItemUpdate,
    InventoryLocationType,
    InventoryMovementRead,
    InventoryMovementType,
    InventoryQuarantineExpired,
    InventoryReceive,
    InventoryReturn,
    InventoryStockLocationCreate,
    InventoryStockLocationRead,
    InventoryStockLocationUpdate,
    InventoryStockLotRead,
    InventoryStockStatus,
    InventoryStockTransferCreate,
    InventoryStockTransferDecision,
    InventoryStockTransferRead,
    InventoryTransfer,
    InventoryTransferStatus,
    InventoryUnitCreate,
    InventoryUnitRead,
    InventoryUnitUpdate,
    InventoryVendorCreate,
    InventoryVendorRead,
    InventoryVendorUpdate,
    PurchaseOrderCancel,
    PurchaseOrderCreate,
    PurchaseOrderRead,
    PurchaseOrderReceive,
    PurchaseOrderStatus,
    PurchaseOrderUpdate,
)
from app.modules.inventory.service import InventoryService

router = APIRouter(prefix="/inventory", tags=["inventory"])


@router.get("/dashboard", response_model=InventoryDashboardRead)
def inventory_dashboard(
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.inventory_view)),
) -> InventoryDashboardRead:
    return InventoryService(db).dashboard()


@router.get("/department-options", response_model=list[InventoryDepartmentOptionRead])
def list_department_options(
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.inventory_view)),
) -> list[InventoryDepartmentOptionRead]:
    return InventoryService(db).list_department_options()


@router.get("/locations", response_model=list[InventoryStockLocationRead])
def list_stock_locations(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    department_id: Optional[UUID] = None,
    care_setting: Optional[CareSetting] = None,
    location_type: Optional[InventoryLocationType] = None,
    is_active: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_view)),
):
    skip, limit = pagination
    return InventoryService(db).list_locations(
        skip=skip,
        limit=limit,
        q=q,
        department_id=department_id,
        care_setting=care_setting.value if care_setting else None,
        location_type=location_type.value if location_type else None,
        is_active=is_active,
        current_user=current_user,
    )


@router.post("/locations", response_model=InventoryStockLocationRead, status_code=status.HTTP_201_CREATED)
def create_stock_location(
    payload: InventoryStockLocationCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).create_location(payload, current_user, request)


@router.get("/locations/{location_id}", response_model=InventoryStockLocationRead)
def read_stock_location(
    location_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_view)),
):
    return InventoryService(db).get_location(location_id, current_user, request)


@router.patch("/locations/{location_id}", response_model=InventoryStockLocationRead)
def update_stock_location(
    location_id: UUID,
    payload: InventoryStockLocationUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).update_location(location_id, payload, current_user, request)


@router.get("/locations/{location_id}/stock", response_model=list[InventoryStockLotRead])
def stock_by_location(
    location_id: UUID,
    pagination: tuple[int, int] = Depends(pagination_params),
    status_filter: Optional[InventoryStockStatus] = Query(default=None, alias="status"),
    available_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_view)),
):
    skip, limit = pagination
    service = InventoryService(db)
    service.get_location(location_id, current_user)
    return service.list_stock_lots(
        skip=skip,
        limit=limit,
        q=None,
        item_id=None,
        department_id=None,
        location_id=location_id,
        care_setting=None,
        status_filter=status_filter.value if status_filter else None,
        expiring_before=None,
        available_only=available_only,
        current_user=current_user,
    )


@router.get("/categories", response_model=list[InventoryCategoryRead])
def list_categories(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    item_type: Optional[InventoryItemType] = None,
    is_active: Optional[bool] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.inventory_view)),
):
    skip, limit = pagination
    return InventoryService(db).list_categories(
        skip=skip,
        limit=limit,
        q=q,
        item_type=item_type.value if item_type else None,
        is_active=is_active,
    )


@router.post("/categories", response_model=InventoryCategoryRead, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: InventoryCategoryCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).create_category(payload, current_user.id, request)


@router.patch("/categories/{category_id}", response_model=InventoryCategoryRead)
def update_category(
    category_id: UUID,
    payload: InventoryCategoryUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).update_category(category_id, payload, current_user.id, request)


@router.get("/units", response_model=list[InventoryUnitRead])
def list_units(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    is_active: Optional[bool] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.inventory_view)),
):
    skip, limit = pagination
    return InventoryService(db).list_units(skip=skip, limit=limit, q=q, is_active=is_active)


@router.post("/units", response_model=InventoryUnitRead, status_code=status.HTTP_201_CREATED)
def create_unit(
    payload: InventoryUnitCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).create_unit(payload, current_user.id, request)


@router.patch("/units/{unit_id}", response_model=InventoryUnitRead)
def update_unit(
    unit_id: UUID,
    payload: InventoryUnitUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).update_unit(unit_id, payload, current_user.id, request)


@router.get("/vendors", response_model=list[InventoryVendorRead])
def list_vendors(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    is_active: Optional[bool] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.inventory_view)),
):
    skip, limit = pagination
    return InventoryService(db).list_vendors(skip=skip, limit=limit, q=q, is_active=is_active)


@router.post("/vendors", response_model=InventoryVendorRead, status_code=status.HTTP_201_CREATED)
def create_vendor(
    payload: InventoryVendorCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).create_vendor(payload, current_user.id, request)


@router.get("/vendors/{vendor_id}", response_model=InventoryVendorRead)
def read_vendor(
    vendor_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.inventory_view)),
):
    return InventoryService(db).get_vendor(vendor_id)


@router.patch("/vendors/{vendor_id}", response_model=InventoryVendorRead)
def update_vendor(
    vendor_id: UUID,
    payload: InventoryVendorUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).update_vendor(vendor_id, payload, current_user.id, request)


@router.get("/items", response_model=list[InventoryItemRead])
def list_items(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    item_type: Optional[InventoryItemType] = None,
    category_id: Optional[UUID] = None,
    vendor_id: Optional[UUID] = None,
    medication_id: Optional[UUID] = None,
    is_active: Optional[bool] = None,
    low_stock: Optional[bool] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.inventory_view)),
):
    skip, limit = pagination
    return InventoryService(db).list_items(
        skip=skip,
        limit=limit,
        q=q,
        item_type=item_type.value if item_type else None,
        category_id=category_id,
        vendor_id=vendor_id,
        medication_id=medication_id,
        is_active=is_active,
        low_stock=low_stock,
    )


@router.post("/items", response_model=InventoryItemRead, status_code=status.HTTP_201_CREATED)
def create_item(
    payload: InventoryItemCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).create_item(payload, current_user.id, request)


@router.get("/items/{item_id}", response_model=InventoryItemRead)
def read_item(
    item_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.inventory_view)),
):
    return InventoryService(db).get_item(item_id)


@router.patch("/items/{item_id}", response_model=InventoryItemRead)
def update_item(
    item_id: UUID,
    payload: InventoryItemUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).update_item(item_id, payload, current_user.id, request)


@router.delete("/items/{item_id}", response_model=InventoryItemRead)
def deactivate_item(
    item_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).deactivate_item(item_id, current_user.id, request)


@router.get("/stock", response_model=list[InventoryStockLotRead])
def list_stock_lots(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    item_id: Optional[UUID] = None,
    department_id: Optional[UUID] = None,
    location_id: Optional[UUID] = None,
    care_setting: Optional[CareSetting] = None,
    status_filter: Optional[InventoryStockStatus] = Query(default=None, alias="status"),
    expiring_before: Optional[date] = None,
    available_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_view)),
):
    skip, limit = pagination
    return InventoryService(db).list_stock_lots(
        skip=skip,
        limit=limit,
        q=q,
        item_id=item_id,
        department_id=department_id,
        location_id=location_id,
        care_setting=care_setting.value if care_setting else None,
        status_filter=status_filter.value if status_filter else None,
        expiring_before=expiring_before,
        available_only=available_only,
        current_user=current_user,
    )


@router.get("/stock/{stock_lot_id}", response_model=InventoryStockLotRead)
def read_stock_lot(
    stock_lot_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_view)),
):
    return InventoryService(db).get_stock_lot(stock_lot_id, current_user, request)


@router.get("/movements", response_model=list[InventoryMovementRead])
def list_movements(
    pagination: tuple[int, int] = Depends(pagination_params),
    item_id: Optional[UUID] = None,
    stock_lot_id: Optional[UUID] = None,
    department_id: Optional[UUID] = None,
    location_id: Optional[UUID] = None,
    movement_type: Optional[InventoryMovementType] = None,
    reference_type: Optional[str] = None,
    reference_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_view)),
):
    skip, limit = pagination
    return InventoryService(db).list_movements(
        skip=skip,
        limit=limit,
        item_id=item_id,
        stock_lot_id=stock_lot_id,
        department_id=department_id,
        location_id=location_id,
        movement_type=movement_type.value if movement_type else None,
        reference_type=reference_type,
        reference_id=reference_id,
        current_user=current_user,
    )


@router.post("/receive", response_model=InventoryStockLotRead)
def receive_inventory(
    payload: InventoryReceive,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).receive_inventory(payload, current_user, request)


@router.post("/transfer", response_model=InventoryStockLotRead)
def transfer_inventory(
    payload: InventoryTransfer,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).transfer_stock(payload, current_user, request)


@router.get("/transfers", response_model=list[InventoryStockTransferRead])
def list_stock_transfers(
    pagination: tuple[int, int] = Depends(pagination_params),
    status_filter: Optional[InventoryTransferStatus] = Query(default=None, alias="status"),
    item_id: Optional[UUID] = None,
    from_location_id: Optional[UUID] = None,
    to_location_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_view)),
):
    skip, limit = pagination
    return InventoryService(db).list_transfers(
        skip=skip,
        limit=limit,
        status_filter=status_filter.value if status_filter else None,
        item_id=item_id,
        from_location_id=from_location_id,
        to_location_id=to_location_id,
        current_user=current_user,
    )


@router.post("/transfers", response_model=InventoryStockTransferRead, status_code=status.HTTP_201_CREATED)
def create_stock_transfer(
    payload: InventoryStockTransferCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_view)),
):
    return InventoryService(db).create_transfer(payload, current_user, request)


@router.get("/transfers/{transfer_id}", response_model=InventoryStockTransferRead)
def read_stock_transfer(
    transfer_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_view)),
):
    return InventoryService(db).get_transfer(transfer_id, current_user, request)


@router.post("/transfers/{transfer_id}/request", response_model=InventoryStockTransferRead)
def request_stock_transfer(
    transfer_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_view)),
):
    return InventoryService(db).request_transfer(transfer_id, current_user, request)


@router.post("/transfers/{transfer_id}/approve", response_model=InventoryStockTransferRead)
def approve_stock_transfer(
    transfer_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).approve_transfer(transfer_id, current_user, request)


@router.post("/transfers/{transfer_id}/reject", response_model=InventoryStockTransferRead)
def reject_stock_transfer(
    transfer_id: UUID,
    payload: InventoryStockTransferDecision,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).reject_transfer(transfer_id, payload, current_user, request)


@router.post("/transfers/{transfer_id}/dispatch", response_model=InventoryStockTransferRead)
def dispatch_stock_transfer(
    transfer_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).dispatch_transfer(transfer_id, current_user, request)


@router.post("/transfers/{transfer_id}/complete", response_model=InventoryStockTransferRead)
def complete_stock_transfer(
    transfer_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).complete_transfer(transfer_id, current_user, request)


@router.post("/transfers/{transfer_id}/cancel", response_model=InventoryStockTransferRead)
def cancel_stock_transfer(
    transfer_id: UUID,
    payload: InventoryStockTransferDecision,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_view)),
):
    return InventoryService(db).cancel_transfer(transfer_id, payload, current_user, request)


@router.post("/allocate", response_model=InventoryStockLotRead)
def allocate_inventory(
    payload: InventoryAllocate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).transfer_inventory(payload, current_user, request, allocate=True)


@router.post("/consume", response_model=list[InventoryMovementRead])
def consume_inventory(
    payload: InventoryConsume,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).consume_inventory(payload, current_user, request)


@router.post("/return", response_model=InventoryStockLotRead)
def return_inventory(
    payload: InventoryReturn,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).return_inventory(payload, current_user, request)


@router.post("/adjust", response_model=InventoryStockLotRead)
def adjust_inventory(
    payload: InventoryAdjust,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).adjust_inventory(payload, current_user, request)


@router.post("/quarantine-expired", response_model=list[InventoryStockLotRead])
def quarantine_expired(
    payload: InventoryQuarantineExpired,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).quarantine_expired_stock(payload, current_user, request)


@router.get("/purchase-orders", response_model=list[PurchaseOrderRead])
def list_purchase_orders(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    vendor_id: Optional[UUID] = None,
    status_filter: Optional[PurchaseOrderStatus] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.inventory_view)),
):
    skip, limit = pagination
    return InventoryService(db).list_purchase_orders(
        skip=skip,
        limit=limit,
        q=q,
        vendor_id=vendor_id,
        status_filter=status_filter.value if status_filter else None,
    )


@router.post("/purchase-orders", response_model=PurchaseOrderRead, status_code=status.HTTP_201_CREATED)
def create_purchase_order(
    payload: PurchaseOrderCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).create_purchase_order(payload, current_user.id, request)


@router.get("/purchase-orders/{purchase_order_id}", response_model=PurchaseOrderRead)
def read_purchase_order(
    purchase_order_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.inventory_view)),
):
    return InventoryService(db).get_purchase_order(purchase_order_id)


@router.patch("/purchase-orders/{purchase_order_id}", response_model=PurchaseOrderRead)
def update_purchase_order(
    purchase_order_id: UUID,
    payload: PurchaseOrderUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).update_purchase_order(purchase_order_id, payload, current_user.id, request)


@router.post("/purchase-orders/{purchase_order_id}/submit", response_model=PurchaseOrderRead)
def submit_purchase_order(
    purchase_order_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).submit_purchase_order(purchase_order_id, current_user.id, request)


@router.post("/purchase-orders/{purchase_order_id}/approve", response_model=PurchaseOrderRead)
def approve_purchase_order(
    purchase_order_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).approve_purchase_order(purchase_order_id, current_user.id, request)


@router.post("/purchase-orders/{purchase_order_id}/receive", response_model=PurchaseOrderRead)
def receive_purchase_order(
    purchase_order_id: UUID,
    payload: PurchaseOrderReceive,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).receive_purchase_order(purchase_order_id, payload, current_user, request)


@router.post("/purchase-orders/{purchase_order_id}/cancel", response_model=PurchaseOrderRead)
def cancel_purchase_order(
    purchase_order_id: UUID,
    payload: PurchaseOrderCancel,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inventory_manage)),
):
    return InventoryService(db).cancel_purchase_order(purchase_order_id, payload, current_user.id, request)


@router.get("/audit-events", response_model=list[InventoryAuditEventRead])
def list_audit_events(
    pagination: tuple[int, int] = Depends(pagination_params),
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    item_id: Optional[UUID] = None,
    stock_lot_id: Optional[UUID] = None,
    purchase_order_id: Optional[UUID] = None,
    vendor_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.inventory_view)),
):
    skip, limit = pagination
    return InventoryService(db).list_audit_events(
        skip=skip,
        limit=limit,
        entity_type=entity_type,
        entity_id=entity_id,
        item_id=item_id,
        stock_lot_id=stock_lot_id,
        purchase_order_id=purchase_order_id,
        vendor_id=vendor_id,
    )
