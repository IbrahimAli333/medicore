from __future__ import annotations

import secrets
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Optional
from uuid import UUID

from fastapi import HTTPException, Request, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.enums import UserRole
from app.models.user import User
from app.modules.billing.models import BillingLineItem
from app.modules.departments.models import Department
from app.modules.inventory.models import (
    InventoryCategory,
    InventoryItem,
    InventoryPurchaseOrder,
    InventoryPurchaseOrderLine,
    InventoryStockLocation,
    InventoryStockLot,
    InventoryStockMovement,
    InventoryStockTransfer,
    InventoryUnit,
    InventoryVendor,
)
from app.modules.inventory.repository import InventoryRepository
from app.modules.inventory.schemas import (
    DepartmentConsumptionMetric,
    ExpiringInventoryAlert,
    InventoryAdjust,
    InventoryAllocate,
    InventoryCategoryCreate,
    InventoryCategoryUpdate,
    InventoryConsume,
    InventoryDashboardRead,
    InventoryItemCreate,
    InventoryItemType,
    InventoryItemUpdate,
    InventoryLocationType,
    InventoryMovementType,
    InventoryQuarantineExpired,
    InventoryReceive,
    InventoryReturn,
    InventoryStockLocationCreate,
    InventoryStockLocationUpdate,
    InventoryStockTransferCreate,
    InventoryStockTransferDecision,
    InventoryTransferStatus,
    InventoryUnitCreate,
    InventoryUnitUpdate,
    InventoryValuationBucket,
    InventoryVendorCreate,
    InventoryVendorUpdate,
    LowStockAlert,
    PurchaseOrderCancel,
    PurchaseOrderCreate,
    PurchaseOrderReceive,
    PurchaseOrderStatus,
    PurchaseOrderUpdate,
    UsageTrendBucket,
    VendorMetric,
)
from app.modules.notifications.events import (
    record_inventory_low_stock,
    record_inventory_transfer_update,
)
from app.modules.pharmacy.models import MedicationCatalog
from app.modules.staff.models import StaffProfile
from app.services.access_control import deny_access
from app.services.audit import record_audit_log


class InventoryService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = InventoryRepository(db)

    def list_department_options(self) -> list[Department]:
        return list(
            self.db.scalars(
                select(Department)
                .where(
                    Department.is_active.is_(True),
                    Department.is_deleted.is_(False),
                )
                .order_by(Department.name)
                .limit(200)
            ).all()
        )

    def _audit(
        self,
        request: Optional[Request],
        *,
        actor_id: Optional[UUID],
        action: str,
        entity_type: str,
        entity_id: Optional[UUID | str],
        item_id: Optional[UUID] = None,
        stock_lot_id: Optional[UUID] = None,
        movement_id: Optional[UUID] = None,
        purchase_order_id: Optional[UUID] = None,
        transfer_id: Optional[UUID] = None,
        vendor_id: Optional[UUID] = None,
        details: Optional[dict[str, Any]] = None,
        commit_audit_event: bool = True,
    ) -> None:
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            request=request,
            details=details,
        )
        self.repository.add_audit_event(
            actor_id=actor_id,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id else None,
            action=action,
            item_id=item_id,
            stock_lot_id=stock_lot_id,
            movement_id=movement_id,
            purchase_order_id=purchase_order_id,
            transfer_id=transfer_id,
            vendor_id=vendor_id,
            details=details,
            commit=commit_audit_event,
        )

    def _validate_department(self, department_id: Optional[UUID]) -> Optional[Department]:
        if not department_id:
            return None
        department = self.db.get(Department, department_id)
        if not department:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
        return department

    def _validate_staff(self, staff_id: Optional[UUID]) -> Optional[StaffProfile]:
        if not staff_id:
            return None
        staff = self.db.get(StaffProfile, staff_id)
        if not staff:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Responsible staff not found")
        return staff

    def _location_scope_ids(self, current_user: User) -> Optional[set[UUID]]:
        if current_user.role in {UserRole.admin, UserRole.inventory_manager}:
            return None
        staff = current_user.staff_profile
        conditions = []
        if current_user.role == UserRole.pharmacist:
            conditions.append(InventoryStockLocation.care_setting == "pharmacy")
            conditions.append(InventoryStockLocation.location_type == "pharmacy")
        if staff and staff.department_id:
            conditions.append(InventoryStockLocation.department_id == staff.department_id)
        if not conditions:
            return set()
        statement = select(InventoryStockLocation.id).where(
            InventoryStockLocation.is_active.is_(True),
            or_(*conditions),
        )
        return set(self.db.scalars(statement).all())

    def _can_manage_location(self, current_user: User, location: InventoryStockLocation) -> bool:
        if current_user.role in {UserRole.admin, UserRole.inventory_manager}:
            return True
        staff = current_user.staff_profile
        if current_user.role == UserRole.pharmacist:
            return location.care_setting == "pharmacy" or location.location_type == "pharmacy"
        if current_user.role == UserRole.department_manager and staff and staff.department_id:
            return location.department_id == staff.department_id
        return False

    def _can_request_location(self, current_user: User, location: InventoryStockLocation) -> bool:
        if self._can_manage_location(current_user, location):
            return True
        staff = current_user.staff_profile
        return bool(staff and staff.department_id and location.department_id == staff.department_id)

    def _deny_location(self, current_user: User, request: Optional[Request], *, location_id: Optional[UUID], reason: str) -> None:
        deny_access(
            self.db,
            current_user,
            request,
            reason=reason,
            entity_type="inventory_stock_location",
            entity_id=location_id or "new",
        )

    def _ensure_can_manage_location(
        self,
        current_user: User,
        request: Optional[Request],
        location: Optional[InventoryStockLocation],
        *,
        reason: str,
    ) -> None:
        if location and self._can_manage_location(current_user, location):
            return
        if location is None and current_user.role in {UserRole.admin, UserRole.inventory_manager}:
            return
        self._deny_location(current_user, request, location_id=location.id if location else None, reason=reason)

    def _ensure_can_manage_lot(
        self,
        current_user: User,
        request: Optional[Request],
        lot: InventoryStockLot,
        *,
        reason: str,
    ) -> None:
        self._ensure_can_manage_location(current_user, request, lot.location, reason=reason)

    def _effective_location_for_stock_input(
        self,
        *,
        department_id: Optional[UUID],
        location_id: Optional[UUID],
    ) -> Optional[InventoryStockLocation]:
        location = self._validate_location(location_id)
        if location:
            return location
        return self._default_location_for_department(department_id)

    def _validate_location(self, location_id: Optional[UUID]) -> Optional[InventoryStockLocation]:
        if not location_id:
            return None
        location = self.repository.get_location(location_id)
        if not location:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stock location not found")
        return location

    def _default_location_for_department(self, department_id: Optional[UUID]) -> Optional[InventoryStockLocation]:
        statement = select(InventoryStockLocation).where(InventoryStockLocation.is_active.is_(True))
        if department_id:
            statement = statement.where(InventoryStockLocation.department_id == department_id)
        else:
            statement = statement.where(InventoryStockLocation.department_id.is_(None))
        statement = statement.order_by(InventoryStockLocation.location_type.asc(), InventoryStockLocation.name.asc())
        return self.db.scalar(statement)

    def _validate_vendor(self, vendor_id: Optional[UUID]) -> Optional[InventoryVendor]:
        if not vendor_id:
            return None
        vendor = self.repository.get_vendor(vendor_id)
        if not vendor:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vendor not found")
        return vendor

    def _validate_category(self, category_id: Optional[UUID]) -> Optional[InventoryCategory]:
        if not category_id:
            return None
        category = self.repository.get_category(category_id)
        if not category:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
        return category

    def _validate_unit(self, unit_id: Optional[UUID]) -> Optional[InventoryUnit]:
        if not unit_id:
            return None
        unit = self.repository.get_unit(unit_id)
        if not unit:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unit not found")
        return unit

    def _validate_medication(self, medication_id: Optional[UUID]) -> Optional[MedicationCatalog]:
        if not medication_id:
            return None
        medication = self.db.get(MedicationCatalog, medication_id)
        if not medication:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medication not found")
        return medication

    def _validate_billing_line_item(self, billing_line_item_id: Optional[UUID]) -> None:
        if billing_line_item_id and not self.db.get(BillingLineItem, billing_line_item_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Billing line item not found")

    def _validate_item(self, item_id: UUID, *, active_only: bool = False) -> InventoryItem:
        item = self.repository.get_item(item_id)
        if not item or (active_only and not item.is_active):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory item not found")
        return item

    def _decimal_from_text(self, value: str | int | float | Decimal | None, *, fallback: Decimal = Decimal("1.00")) -> Decimal:
        if value is None:
            return fallback
        if isinstance(value, Decimal):
            return value
        try:
            text = str(value).strip().split()[0]
            return Decimal(text)
        except (InvalidOperation, IndexError):
            return fallback

    def _generate_po_number(self) -> str:
        today = datetime.now(timezone.utc)
        for _ in range(10):
            po_number = f"PO-{today:%Y%m%d}-{secrets.token_hex(3).upper()}"
            if not self.repository.get_purchase_order_by_number(po_number):
                return po_number
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Could not generate purchase order number")

    def _generate_transfer_number(self) -> str:
        today = datetime.now(timezone.utc)
        for _ in range(10):
            transfer_number = f"TR-{today:%Y%m%d}-{secrets.token_hex(3).upper()}"
            if not self.repository.get_transfer_by_number(transfer_number):
                return transfer_number
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Could not generate transfer number")

    def list_categories(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        item_type: Optional[str],
        is_active: Optional[bool],
    ) -> list[InventoryCategory]:
        return self.repository.list_categories(skip=skip, limit=limit, q=q, item_type=item_type, is_active=is_active)

    def create_category(self, payload: InventoryCategoryCreate, actor_id: UUID, request: Request) -> InventoryCategory:
        if self.repository.get_category_by_code(payload.code):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Category code already exists")
        category = InventoryCategory(
            code=payload.code,
            name=payload.name,
            item_type=payload.item_type.value if payload.item_type else None,
            description=payload.description,
            is_active=payload.is_active,
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        self.db.add(category)
        self.db.commit()
        self.db.refresh(category)
        self._audit(
            request,
            actor_id=actor_id,
            action="create_inventory_category",
            entity_type="inventory_category",
            entity_id=category.id,
            details={"code": category.code, "name": category.name},
        )
        return category

    def update_category(self, category_id: UUID, payload: InventoryCategoryUpdate, actor_id: UUID, request: Request) -> InventoryCategory:
        category = self.repository.get_category(category_id)
        if not category:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
        values = payload.model_dump(exclude_unset=True)
        if "code" in values and values["code"] and values["code"] != category.code and self.repository.get_category_by_code(values["code"]):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Category code already exists")
        for field, value in values.items():
            if hasattr(value, "value"):
                value = value.value
            setattr(category, field, value)
        category.updated_by_id = actor_id
        self.db.add(category)
        self.db.commit()
        self.db.refresh(category)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_inventory_category",
            entity_type="inventory_category",
            entity_id=category.id,
            details={"code": category.code, "name": category.name},
        )
        return category

    def list_units(self, *, skip: int, limit: int, q: Optional[str], is_active: Optional[bool]) -> list[InventoryUnit]:
        return self.repository.list_units(skip=skip, limit=limit, q=q, is_active=is_active)

    def create_unit(self, payload: InventoryUnitCreate, actor_id: UUID, request: Request) -> InventoryUnit:
        if self.repository.get_unit_by_code(payload.code):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Unit code already exists")
        unit = InventoryUnit(
            code=payload.code,
            name=payload.name,
            abbreviation=payload.abbreviation,
            is_active=payload.is_active,
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        self.db.add(unit)
        self.db.commit()
        self.db.refresh(unit)
        self._audit(
            request,
            actor_id=actor_id,
            action="create_inventory_unit",
            entity_type="inventory_unit",
            entity_id=unit.id,
            details={"code": unit.code, "name": unit.name},
        )
        return unit

    def update_unit(self, unit_id: UUID, payload: InventoryUnitUpdate, actor_id: UUID, request: Request) -> InventoryUnit:
        unit = self.repository.get_unit(unit_id)
        if not unit:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unit not found")
        values = payload.model_dump(exclude_unset=True)
        if "code" in values and values["code"] and values["code"] != unit.code and self.repository.get_unit_by_code(values["code"]):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Unit code already exists")
        for field, value in values.items():
            setattr(unit, field, value)
        unit.updated_by_id = actor_id
        self.db.add(unit)
        self.db.commit()
        self.db.refresh(unit)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_inventory_unit",
            entity_type="inventory_unit",
            entity_id=unit.id,
            details={"code": unit.code, "name": unit.name},
        )
        return unit

    def list_vendors(self, *, skip: int, limit: int, q: Optional[str], is_active: Optional[bool]) -> list[InventoryVendor]:
        return self.repository.list_vendors(skip=skip, limit=limit, q=q, is_active=is_active)

    def get_vendor(self, vendor_id: UUID) -> InventoryVendor:
        vendor = self.repository.get_vendor(vendor_id)
        if not vendor:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vendor not found")
        return vendor

    def create_vendor(self, payload: InventoryVendorCreate, actor_id: UUID, request: Request) -> InventoryVendor:
        if self.repository.get_vendor_by_code(payload.code):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Vendor code already exists")
        vendor = InventoryVendor(
            **payload.model_dump(),
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        self.db.add(vendor)
        self.db.commit()
        self.db.refresh(vendor)
        self._audit(
            request,
            actor_id=actor_id,
            action="create_inventory_vendor",
            entity_type="inventory_vendor",
            entity_id=vendor.id,
            vendor_id=vendor.id,
            details={"code": vendor.code, "name": vendor.name},
        )
        return vendor

    def update_vendor(self, vendor_id: UUID, payload: InventoryVendorUpdate, actor_id: UUID, request: Request) -> InventoryVendor:
        vendor = self.get_vendor(vendor_id)
        values = payload.model_dump(exclude_unset=True)
        if "code" in values and values["code"] and values["code"] != vendor.code and self.repository.get_vendor_by_code(values["code"]):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Vendor code already exists")
        for field, value in values.items():
            setattr(vendor, field, value)
        vendor.updated_by_id = actor_id
        self.db.add(vendor)
        self.db.commit()
        self.db.refresh(vendor)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_inventory_vendor",
            entity_type="inventory_vendor",
            entity_id=vendor.id,
            vendor_id=vendor.id,
            details={"code": vendor.code, "name": vendor.name},
        )
        return vendor

    def list_items(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        item_type: Optional[str],
        category_id: Optional[UUID],
        vendor_id: Optional[UUID],
        medication_id: Optional[UUID],
        is_active: Optional[bool],
        low_stock: Optional[bool],
    ) -> list[InventoryItem]:
        return self.repository.list_items(
            skip=skip,
            limit=limit,
            q=q,
            item_type=item_type,
            category_id=category_id,
            vendor_id=vendor_id,
            medication_id=medication_id,
            is_active=is_active,
            low_stock=low_stock,
        )

    def get_item(self, item_id: UUID) -> InventoryItem:
        return self._validate_item(item_id)

    def create_item(self, payload: InventoryItemCreate, actor_id: UUID, request: Request) -> InventoryItem:
        if self.repository.get_item_by_code(payload.item_code):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Item code already exists")
        if payload.barcode and self.repository.get_item_by_barcode(payload.barcode):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Barcode already exists")
        self._validate_category(payload.category_id)
        self._validate_unit(payload.unit_id)
        self._validate_vendor(payload.preferred_vendor_id)
        self._validate_medication(payload.medication_id)
        values = payload.model_dump()
        values["item_type"] = payload.item_type.value
        item = InventoryItem(**values, created_by_id=actor_id, updated_by_id=actor_id)
        self.db.add(item)
        self.db.commit()
        self.db.refresh(item)
        item = self.get_item(item.id)
        self._audit(
            request,
            actor_id=actor_id,
            action="create_inventory_item",
            entity_type="inventory_item",
            entity_id=item.id,
            item_id=item.id,
            vendor_id=item.preferred_vendor_id,
            details={"item_code": item.item_code, "name": item.name, "item_type": item.item_type},
        )
        return item

    def update_item(self, item_id: UUID, payload: InventoryItemUpdate, actor_id: UUID, request: Request) -> InventoryItem:
        item = self.get_item(item_id)
        values = payload.model_dump(exclude_unset=True)
        if "item_code" in values and values["item_code"] and values["item_code"] != item.item_code and self.repository.get_item_by_code(values["item_code"]):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Item code already exists")
        if "barcode" in values and values["barcode"] and values["barcode"] != item.barcode and self.repository.get_item_by_barcode(values["barcode"]):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Barcode already exists")
        self._validate_category(values.get("category_id"))
        self._validate_unit(values.get("unit_id"))
        self._validate_vendor(values.get("preferred_vendor_id"))
        self._validate_medication(values.get("medication_id"))
        item_type = values.get("item_type", item.item_type)
        if hasattr(item_type, "value"):
            item_type = item_type.value
        medication_id = values.get("medication_id", item.medication_id)
        if medication_id and item_type != InventoryItemType.medication.value:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="medication_id requires item_type=medication")
        for field, value in values.items():
            if hasattr(value, "value"):
                value = value.value
            setattr(item, field, value)
        item.updated_by_id = actor_id
        self.db.add(item)
        self.db.commit()
        item = self.get_item(item.id)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_inventory_item",
            entity_type="inventory_item",
            entity_id=item.id,
            item_id=item.id,
            vendor_id=item.preferred_vendor_id,
            details={"item_code": item.item_code, "name": item.name},
        )
        return item

    def deactivate_item(self, item_id: UUID, actor_id: UUID, request: Request) -> InventoryItem:
        item = self.get_item(item_id)
        item.is_active = False
        item.updated_by_id = actor_id
        self.db.add(item)
        self.db.commit()
        item = self.get_item(item.id)
        self._audit(
            request,
            actor_id=actor_id,
            action="deactivate_inventory_item",
            entity_type="inventory_item",
            entity_id=item.id,
            item_id=item.id,
            details={"item_code": item.item_code, "name": item.name},
        )
        return item

    def list_locations(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        department_id: Optional[UUID],
        care_setting: Optional[str],
        location_type: Optional[str],
        is_active: Optional[bool],
        current_user: User,
    ) -> list[InventoryStockLocation]:
        locations = self.repository.list_locations(
            skip=skip,
            limit=limit,
            q=q,
            department_id=department_id,
            care_setting=care_setting,
            location_type=location_type,
            is_active=is_active,
            location_ids=self._location_scope_ids(current_user),
        )
        return self.repository.attach_location_totals(locations)

    def get_location(
        self,
        location_id: UUID,
        current_user: Optional[User] = None,
        request: Optional[Request] = None,
    ) -> InventoryStockLocation:
        location = self.repository.get_location(location_id)
        if not location:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stock location not found")
        if current_user:
            scope_ids = self._location_scope_ids(current_user)
            if scope_ids is not None and location.id not in scope_ids:
                self._deny_location(current_user, request, location_id=location.id, reason="inventory_location_scope_denied")
        return self.repository.attach_location_totals([location])[0]

    def create_location(
        self,
        payload: InventoryStockLocationCreate,
        current_user: User,
        request: Request,
    ) -> InventoryStockLocation:
        if self.repository.get_location_by_code(payload.code):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Stock location code already exists")
        department = self._validate_department(payload.department_id)
        self._validate_staff(payload.manager_staff_id)
        location = InventoryStockLocation(
            name=payload.name,
            code=payload.code.upper(),
            department_id=department.id if department else None,
            care_setting=payload.care_setting.value,
            location_type=payload.location_type.value,
            manager_staff_id=payload.manager_staff_id,
            is_active=payload.is_active,
            notes=payload.notes,
            created_by_id=current_user.id,
            updated_by_id=current_user.id,
        )
        if not self._can_manage_location(current_user, location):
            self._deny_location(current_user, request, location_id=location.id, reason="inventory_location_manage_denied")
        self.db.add(location)
        self.db.commit()
        self.db.refresh(location)
        self._audit(
            request,
            actor_id=current_user.id,
            action="create_inventory_stock_location",
            entity_type="inventory_stock_location",
            entity_id=location.id,
            details={"code": location.code, "name": location.name, "location_type": location.location_type},
        )
        return self.get_location(location.id, current_user, request)

    def update_location(
        self,
        location_id: UUID,
        payload: InventoryStockLocationUpdate,
        current_user: User,
        request: Request,
    ) -> InventoryStockLocation:
        location = self.get_location(location_id, current_user, request)
        if not self._can_manage_location(current_user, location):
            self._deny_location(current_user, request, location_id=location.id, reason="inventory_location_manage_denied")
        values = payload.model_dump(exclude_unset=True)
        if "code" in values and values["code"] and values["code"].upper() != location.code:
            if self.repository.get_location_by_code(values["code"]):
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Stock location code already exists")
            values["code"] = values["code"].upper()
        if "department_id" in values:
            self._validate_department(values["department_id"])
        if "manager_staff_id" in values:
            self._validate_staff(values["manager_staff_id"])
        for field, value in values.items():
            if hasattr(value, "value"):
                value = value.value
            setattr(location, field, value)
        location.updated_by_id = current_user.id
        self.db.add(location)
        self.db.commit()
        self.db.refresh(location)
        self._audit(
            request,
            actor_id=current_user.id,
            action="update_inventory_stock_location",
            entity_type="inventory_stock_location",
            entity_id=location.id,
            details={"code": location.code, "name": location.name},
        )
        return self.get_location(location.id, current_user, request)

    def list_stock_lots(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        item_id: Optional[UUID],
        department_id: Optional[UUID],
        location_id: Optional[UUID] = None,
        care_setting: Optional[str] = None,
        status_filter: Optional[str] = None,
        expiring_before: Optional[date] = None,
        available_only: bool = False,
        current_user: Optional[User] = None,
    ) -> list[InventoryStockLot]:
        return self.repository.list_stock_lots(
            skip=skip,
            limit=limit,
            q=q,
            item_id=item_id,
            department_id=department_id,
            location_id=location_id,
            care_setting=care_setting,
            status_filter=status_filter,
            expiring_before=expiring_before,
            available_only=available_only,
            location_ids=self._location_scope_ids(current_user) if current_user else None,
        )

    def get_stock_lot(
        self,
        stock_lot_id: UUID,
        current_user: Optional[User] = None,
        request: Optional[Request] = None,
    ) -> InventoryStockLot:
        lot = self.repository.get_stock_lot(stock_lot_id)
        if not lot:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stock lot not found")
        if current_user and lot.location_id:
            scope_ids = self._location_scope_ids(current_user)
            if scope_ids is not None and lot.location_id not in scope_ids:
                self._deny_location(current_user, request, location_id=lot.location_id, reason="inventory_stock_scope_denied")
        return lot

    def _alert_low_stock_if_needed(self, item_id: UUID, actor_id: Optional[UUID]) -> None:
        item = self.repository.get_item(item_id)
        if not item or item.low_stock_threshold <= 0:
            return
        current_stock = getattr(item, "current_stock", Decimal("0.00"))
        if current_stock <= item.low_stock_threshold:
            record_inventory_low_stock(
                self.db,
                item=item,
                current_stock=current_stock,
                threshold=item.low_stock_threshold,
                actor_id=actor_id,
            )

    def _record_movement(
        self,
        *,
        item_id: UUID,
        stock_lot_id: Optional[UUID],
        movement_type: str,
        quantity: Decimal,
        unit_cost: Decimal,
        department_id: Optional[UUID],
        source_department_id: Optional[UUID] = None,
        destination_department_id: Optional[UUID] = None,
        source_location_id: Optional[UUID] = None,
        destination_location_id: Optional[UUID] = None,
        care_setting: Optional[str] = None,
        lot_number: Optional[str] = None,
        batch_number: Optional[str] = None,
        expiration_date: Optional[date] = None,
        reference_type: Optional[str] = None,
        reference_id: Optional[str] = None,
        billing_line_item_id: Optional[UUID] = None,
        reason: Optional[str] = None,
        notes: Optional[str] = None,
        actor_id: Optional[UUID] = None,
        performed_at: Optional[datetime] = None,
    ) -> InventoryStockMovement:
        movement = InventoryStockMovement(
            item_id=item_id,
            stock_lot_id=stock_lot_id,
            movement_type=movement_type,
            quantity=quantity,
            unit_cost=unit_cost,
            department_id=department_id,
            source_department_id=source_department_id,
            destination_department_id=destination_department_id,
            source_location_id=source_location_id,
            destination_location_id=destination_location_id,
            care_setting=care_setting,
            lot_number=lot_number,
            batch_number=batch_number,
            expiration_date=expiration_date,
            reference_type=reference_type,
            reference_id=reference_id,
            billing_line_item_id=billing_line_item_id,
            reason=reason,
            notes=notes,
            performed_by_id=actor_id,
            performed_at=performed_at or datetime.now(timezone.utc),
        )
        self.db.add(movement)
        return movement

    def _receive_lot(self, payload: InventoryReceive, actor_id: UUID, *, movement_type: str = "receive") -> tuple[InventoryStockLot, InventoryStockMovement]:
        item = self._validate_item(payload.item_id, active_only=True)
        location = self._validate_location(payload.location_id)
        department_id = payload.department_id
        care_setting = payload.care_setting.value if payload.care_setting else None
        if location:
            department_id = location.department_id
            care_setting = location.care_setting
        elif not payload.location_id:
            location = self._default_location_for_department(payload.department_id)
            if location:
                department_id = location.department_id
                care_setting = location.care_setting
        self._validate_department(department_id)
        self._validate_vendor(payload.vendor_id)
        if payload.purchase_order_id and not self.repository.get_purchase_order(payload.purchase_order_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Purchase order not found")
        lot = self.repository.find_stock_lot_identity(
            item_id=item.id,
            department_id=department_id,
            lot_number=payload.lot_number,
            batch_number=payload.batch_number,
            serial_number=payload.serial_number,
            location_id=location.id if location else None,
        )
        unit_cost = payload.unit_cost if payload.unit_cost is not None else item.standard_unit_cost
        if lot:
            lot.quantity_on_hand += payload.quantity
            lot.unit_cost = unit_cost
            lot.status = "available" if lot.quantity_on_hand > 0 else lot.status
            lot.updated_by_id = actor_id
            lot.notes = payload.notes or lot.notes
        else:
            lot = InventoryStockLot(
                item_id=item.id,
                department_id=department_id,
                location_id=location.id if location else None,
                care_setting=care_setting,
                vendor_id=payload.vendor_id,
                purchase_order_id=payload.purchase_order_id,
                purchase_order_line_id=payload.purchase_order_line_id,
                lot_number=payload.lot_number,
                batch_number=payload.batch_number,
                serial_number=payload.serial_number,
                expiration_date=payload.expiration_date,
                received_date=payload.received_date or date.today(),
                quantity_on_hand=payload.quantity,
                quantity_reserved=Decimal("0.00"),
                unit_cost=unit_cost,
                status="available",
                notes=payload.notes,
                created_by_id=actor_id,
                updated_by_id=actor_id,
            )
        self.db.add(lot)
        self.db.flush()
        movement = self._record_movement(
            item_id=item.id,
            stock_lot_id=lot.id,
            movement_type=movement_type,
            quantity=payload.quantity,
            unit_cost=unit_cost,
            department_id=payload.department_id,
            destination_department_id=department_id,
            destination_location_id=location.id if location else None,
            care_setting=care_setting,
            lot_number=payload.lot_number,
            batch_number=payload.batch_number,
            expiration_date=payload.expiration_date,
            reference_type="purchase_order" if payload.purchase_order_id else None,
            reference_id=str(payload.purchase_order_id) if payload.purchase_order_id else None,
            notes=payload.notes,
            actor_id=actor_id,
        )
        return lot, movement

    def receive_inventory(self, payload: InventoryReceive, current_user: User, request: Request) -> InventoryStockLot:
        target_location = self._effective_location_for_stock_input(
            department_id=payload.department_id,
            location_id=payload.location_id,
        )
        self._ensure_can_manage_location(
            current_user,
            request,
            target_location,
            reason="inventory_receive_location_denied",
        )
        lot, movement = self._receive_lot(payload, current_user.id)
        self.db.commit()
        self.db.refresh(lot)
        self._audit(
            request,
            actor_id=current_user.id,
            action="receive_inventory",
            entity_type="inventory_stock_lot",
            entity_id=lot.id,
            item_id=lot.item_id,
            stock_lot_id=lot.id,
            movement_id=movement.id,
            purchase_order_id=lot.purchase_order_id,
            vendor_id=lot.vendor_id,
            details={"quantity": str(payload.quantity), "lot_number": lot.lot_number, "batch_number": lot.batch_number},
        )
        return self.get_stock_lot(lot.id, current_user, request)

    def _consume_from_lots(
        self,
        *,
        item_id: UUID,
        quantity: Decimal,
        department_id: Optional[UUID],
        location_id: Optional[UUID],
        stock_lot_id: Optional[UUID],
        movement_type: str,
        actor_id: UUID,
        reference_type: Optional[str],
        reference_id: Optional[str],
        billing_line_item_id: Optional[UUID],
        reason: Optional[str],
        notes: Optional[str],
    ) -> list[InventoryStockMovement]:
        item = self._validate_item(item_id, active_only=True)
        location = self._validate_location(location_id)
        if location:
            department_id = location.department_id
        self._validate_department(department_id)
        self._validate_billing_line_item(billing_line_item_id)
        if movement_type not in {item.value for item in InventoryMovementType}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Unsupported movement type")

        if stock_lot_id:
            lots = [self.get_stock_lot(stock_lot_id)]
            if lots[0].item_id != item.id:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Stock lot does not belong to item")
            if location_id and lots[0].location_id != location_id:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Stock lot does not belong to location")
        else:
            lots = self.repository.next_available_lots(item.id, department_id, quantity, location_id=location_id)

        remaining = quantity
        movements: list[InventoryStockMovement] = []
        for lot in lots:
            if lot.status != "available":
                continue
            available = lot.quantity_on_hand - lot.quantity_reserved
            if available <= 0:
                continue
            take = min(remaining, available)
            lot.quantity_on_hand -= take
            lot.updated_by_id = actor_id
            if lot.quantity_on_hand <= 0:
                lot.status = "depleted"
            self.db.add(lot)
            movement = self._record_movement(
                item_id=item.id,
                stock_lot_id=lot.id,
                movement_type=movement_type,
                quantity=take,
                unit_cost=lot.unit_cost,
                department_id=lot.department_id,
                source_department_id=lot.department_id,
                source_location_id=lot.location_id,
                care_setting=lot.care_setting,
                lot_number=lot.lot_number,
                batch_number=lot.batch_number,
                expiration_date=lot.expiration_date,
                reference_type=reference_type,
                reference_id=reference_id,
                billing_line_item_id=billing_line_item_id,
                reason=reason,
                notes=notes,
                actor_id=actor_id,
            )
            movements.append(movement)
            remaining -= take
            if remaining <= 0:
                break
        if remaining > 0:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Insufficient available stock")
        return movements

    def consume_inventory(self, payload: InventoryConsume, current_user: User, request: Request) -> list[InventoryStockMovement]:
        location_id = payload.location_id
        department_id = payload.department_id
        if payload.stock_lot_id:
            lot = self.get_stock_lot(payload.stock_lot_id, current_user, request)
            self._ensure_can_manage_lot(current_user, request, lot, reason="inventory_consume_location_denied")
            location_id = lot.location_id
            department_id = lot.department_id
        else:
            target_location = self._effective_location_for_stock_input(
                department_id=payload.department_id,
                location_id=payload.location_id,
            )
            self._ensure_can_manage_location(
                current_user,
                request,
                target_location,
                reason="inventory_consume_location_denied",
            )
            if target_location:
                location_id = target_location.id
                department_id = target_location.department_id
        movements = self._consume_from_lots(
            item_id=payload.item_id,
            quantity=payload.quantity,
            department_id=department_id,
            location_id=location_id,
            stock_lot_id=payload.stock_lot_id,
            movement_type=payload.movement_type.value,
            actor_id=current_user.id,
            reference_type=payload.reference_type,
            reference_id=payload.reference_id,
            billing_line_item_id=payload.billing_line_item_id,
            reason=payload.reason,
            notes=payload.notes,
        )
        self.db.commit()
        for movement in movements:
            self.db.refresh(movement)
            self._audit(
                request,
                actor_id=current_user.id,
                action="consume_inventory",
                entity_type="inventory_stock_movement",
                entity_id=movement.id,
                item_id=movement.item_id,
                stock_lot_id=movement.stock_lot_id,
                movement_id=movement.id,
                details={
                    "quantity": str(movement.quantity),
                    "movement_type": movement.movement_type,
                    "reference_type": movement.reference_type,
                    "reference_id": movement.reference_id,
                },
            )
        for item_id in {movement.item_id for movement in movements}:
            self._alert_low_stock_if_needed(item_id, current_user.id)
        return movements

    def consume_inpatient_ward_stock(
        self,
        payload: InventoryConsume,
        *,
        actor_id: UUID,
        request: Optional[Request],
    ) -> list[InventoryStockMovement]:
        location_id = payload.location_id
        department_id = payload.department_id
        if payload.stock_lot_id:
            lot = self.get_stock_lot(payload.stock_lot_id)
            location_id = lot.location_id
            department_id = lot.department_id
        else:
            target_location = self._effective_location_for_stock_input(
                department_id=payload.department_id,
                location_id=payload.location_id,
            )
            if target_location:
                location_id = target_location.id
                department_id = target_location.department_id
                if target_location.location_type not in {
                    "ward_stock",
                    "department_depot",
                    "pharmacy",
                    "operating_room",
                    "emergency_stock",
                }:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                        detail="Location is not eligible for inpatient ward consumption",
                    )
        movements = self._consume_from_lots(
            item_id=payload.item_id,
            quantity=payload.quantity,
            department_id=department_id,
            location_id=location_id,
            stock_lot_id=payload.stock_lot_id,
            movement_type=payload.movement_type.value,
            actor_id=actor_id,
            reference_type=payload.reference_type,
            reference_id=payload.reference_id,
            billing_line_item_id=payload.billing_line_item_id,
            reason=payload.reason,
            notes=payload.notes,
        )
        self.db.commit()
        for movement in movements:
            self.db.refresh(movement)
            self._audit(
                request,
                actor_id=actor_id,
                action="inpatient_ward_stock_consume",
                entity_type="inventory_stock_movement",
                entity_id=movement.id,
                item_id=movement.item_id,
                stock_lot_id=movement.stock_lot_id,
                movement_id=movement.id,
                details={
                    "quantity": str(movement.quantity),
                    "reference_type": movement.reference_type,
                    "reference_id": movement.reference_id,
                },
            )
        for item_id in {movement.item_id for movement in movements}:
            self._alert_low_stock_if_needed(item_id, actor_id)
        return movements

    def consume_linked_medication_stock(
        self,
        *,
        medication_id: Optional[UUID],
        quantity_text: Optional[str],
        department_id: Optional[UUID],
        actor_id: UUID,
        request: Optional[Request],
        reference_id: UUID,
    ) -> list[InventoryStockMovement]:
        if not medication_id:
            return []
        item = self.repository.get_item_by_medication(medication_id)
        if not item:
            return []
        quantity = self._decimal_from_text(quantity_text)
        movements = self._consume_from_lots(
            item_id=item.id,
            quantity=quantity,
            department_id=department_id,
            location_id=None,
            stock_lot_id=None,
            movement_type=InventoryMovementType.pharmacy_dispense.value,
            actor_id=actor_id,
            reference_type="pharmacy_order",
            reference_id=str(reference_id),
            billing_line_item_id=None,
            reason="Pharmacy dispense",
            notes=f"Auto-decrement from pharmacy order {reference_id}",
        )
        self.db.flush()
        for movement in movements:
            self.db.refresh(movement)
            self._audit(
                request,
                actor_id=actor_id,
                action="pharmacy_stock_decrement",
                entity_type="inventory_stock_movement",
                entity_id=movement.id,
                item_id=movement.item_id,
                stock_lot_id=movement.stock_lot_id,
                movement_id=movement.id,
                details={"quantity": str(movement.quantity), "reference_id": str(reference_id)},
                commit_audit_event=False,
            )
        for item_id in {movement.item_id for movement in movements}:
            self._alert_low_stock_if_needed(item_id, actor_id)
        return movements

    def transfer_inventory(self, payload: InventoryAllocate, current_user: User, request: Request, *, allocate: bool = False) -> InventoryStockLot:
        source_lot = self.get_stock_lot(payload.stock_lot_id, current_user, request)
        self._ensure_can_manage_lot(current_user, request, source_lot, reason="inventory_transfer_source_denied")
        destination_department_id = payload.department_id
        self._validate_department(destination_department_id)
        destination_location = self._default_location_for_department(destination_department_id)
        self._ensure_can_manage_location(
            current_user,
            request,
            destination_location,
            reason="inventory_transfer_destination_denied",
        )
        if source_lot.status != "available":
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Only available stock can be transferred")
        available = source_lot.quantity_on_hand - source_lot.quantity_reserved
        if payload.quantity > available:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Insufficient available stock")
        source_lot.quantity_on_hand -= payload.quantity
        source_lot.updated_by_id = current_user.id
        if source_lot.quantity_on_hand <= 0:
            source_lot.status = "depleted"
        receive_payload = InventoryReceive(
            item_id=source_lot.item_id,
            quantity=payload.quantity,
            department_id=destination_department_id,
            location_id=destination_location.id if destination_location else None,
            care_setting=destination_location.care_setting if destination_location else source_lot.care_setting,
            vendor_id=source_lot.vendor_id,
            lot_number=source_lot.lot_number,
            batch_number=source_lot.batch_number,
            serial_number=source_lot.serial_number,
            expiration_date=source_lot.expiration_date,
            received_date=date.today(),
            unit_cost=source_lot.unit_cost,
            notes=payload.notes,
        )
        destination_lot, _ = self._receive_lot(receive_payload, current_user.id, movement_type="allocate" if allocate else "transfer")
        movement = self._record_movement(
            item_id=source_lot.item_id,
            stock_lot_id=source_lot.id,
            movement_type="allocate" if allocate else "transfer",
            quantity=payload.quantity,
            unit_cost=source_lot.unit_cost,
            department_id=destination_department_id,
            source_department_id=source_lot.department_id,
            destination_department_id=destination_department_id,
            source_location_id=source_lot.location_id,
            destination_location_id=destination_location.id if destination_location else None,
            care_setting=destination_location.care_setting if destination_location else source_lot.care_setting,
            lot_number=source_lot.lot_number,
            batch_number=source_lot.batch_number,
            expiration_date=source_lot.expiration_date,
            notes=payload.notes,
            actor_id=current_user.id,
        )
        self.db.commit()
        self._audit(
            request,
            actor_id=current_user.id,
            action="allocate_inventory" if allocate else "transfer_inventory",
            entity_type="inventory_stock_lot",
            entity_id=destination_lot.id,
            item_id=destination_lot.item_id,
            stock_lot_id=destination_lot.id,
            movement_id=movement.id,
            details={
                "quantity": str(payload.quantity),
                "source_department_id": str(source_lot.department_id) if source_lot.department_id else None,
                "destination_department_id": str(destination_department_id),
            },
        )
        self._alert_low_stock_if_needed(source_lot.item_id, current_user.id)
        return self.get_stock_lot(destination_lot.id, current_user, request)

    def transfer_stock(self, payload, current_user: User, request: Request) -> InventoryStockLot:
        allocate_payload = InventoryAllocate(stock_lot_id=payload.stock_lot_id, quantity=payload.quantity, department_id=payload.destination_department_id, notes=payload.notes)
        return self.transfer_inventory(allocate_payload, current_user, request, allocate=False)

    def list_transfers(
        self,
        *,
        skip: int,
        limit: int,
        status_filter: Optional[str],
        item_id: Optional[UUID],
        from_location_id: Optional[UUID],
        to_location_id: Optional[UUID],
        current_user: User,
    ) -> list[InventoryStockTransfer]:
        return self.repository.list_transfers(
            skip=skip,
            limit=limit,
            status_filter=status_filter,
            item_id=item_id,
            from_location_id=from_location_id,
            to_location_id=to_location_id,
            location_ids=self._location_scope_ids(current_user),
        )

    def get_transfer(
        self,
        transfer_id: UUID,
        current_user: Optional[User] = None,
        request: Optional[Request] = None,
    ) -> InventoryStockTransfer:
        transfer = self.repository.get_transfer(transfer_id)
        if not transfer:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transfer not found")
        if current_user:
            scope_ids = self._location_scope_ids(current_user)
            if scope_ids is not None and transfer.from_location_id not in scope_ids and transfer.to_location_id not in scope_ids:
                deny_access(
                    self.db,
                    current_user,
                    request,
                    reason="inventory_transfer_scope_denied",
                    entity_type="inventory_stock_transfer",
                    entity_id=transfer.id,
                )
        return transfer

    def create_transfer(
        self,
        payload: InventoryStockTransferCreate,
        current_user: User,
        request: Request,
    ) -> InventoryStockTransfer:
        from_location = self._validate_location(payload.from_location_id)
        to_location = self._validate_location(payload.to_location_id)
        assert from_location is not None and to_location is not None
        if from_location.id == to_location.id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Source and destination locations must differ")
        if not (self._can_request_location(current_user, from_location) or self._can_request_location(current_user, to_location)):
            self._deny_location(current_user, request, location_id=to_location.id, reason="inventory_transfer_request_denied")
        item = self._validate_item(payload.item_id, active_only=True)
        source_lot = self.get_stock_lot(payload.stock_lot_id, current_user, request) if payload.stock_lot_id else None
        if source_lot and (source_lot.item_id != item.id or source_lot.location_id != from_location.id):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Source lot does not match source location and item")
        now = datetime.now(timezone.utc)
        transfer = InventoryStockTransfer(
            transfer_number=self._generate_transfer_number(),
            from_location_id=from_location.id,
            to_location_id=to_location.id,
            item_id=item.id,
            source_stock_lot_id=source_lot.id if source_lot else None,
            quantity=payload.quantity,
            lot_number=source_lot.lot_number if source_lot else payload.lot_number,
            batch_number=source_lot.batch_number if source_lot else payload.batch_number,
            expiration_date=source_lot.expiration_date if source_lot else None,
            reason=payload.reason,
            comments=payload.comments,
            status=InventoryTransferStatus.requested.value if payload.submit else InventoryTransferStatus.draft.value,
            requested_by_id=current_user.id if payload.submit else None,
            requested_at=now if payload.submit else None,
            created_by_id=current_user.id,
            updated_by_id=current_user.id,
        )
        self.db.add(transfer)
        self.db.commit()
        self.db.refresh(transfer)
        action = "request_inventory_transfer" if payload.submit else "create_inventory_transfer"
        self._audit(
            request,
            actor_id=current_user.id,
            action=action,
            entity_type="inventory_stock_transfer",
            entity_id=transfer.id,
            item_id=transfer.item_id,
            stock_lot_id=transfer.source_stock_lot_id,
            transfer_id=transfer.id,
            details={
                "transfer_number": transfer.transfer_number,
                "status": transfer.status,
                "from_location_id": str(transfer.from_location_id),
                "to_location_id": str(transfer.to_location_id),
                "quantity": str(transfer.quantity),
            },
        )
        record_inventory_transfer_update(self.db, transfer=transfer, actor_id=current_user.id, action="requested" if payload.submit else "created")
        return self.get_transfer(transfer.id, current_user, request)

    def request_transfer(self, transfer_id: UUID, current_user: User, request: Request) -> InventoryStockTransfer:
        transfer = self.get_transfer(transfer_id, current_user, request)
        if transfer.status != InventoryTransferStatus.draft.value:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Only draft transfers can be requested")
        if not (
            self._can_request_location(current_user, transfer.from_location)
            or self._can_request_location(current_user, transfer.to_location)
        ):
            self._deny_location(current_user, request, location_id=transfer.to_location_id, reason="inventory_transfer_request_denied")
        transfer.status = InventoryTransferStatus.requested.value
        transfer.requested_by_id = current_user.id
        transfer.requested_at = datetime.now(timezone.utc)
        transfer.updated_by_id = current_user.id
        self.db.add(transfer)
        self.db.commit()
        self._audit(
            request,
            actor_id=current_user.id,
            action="request_inventory_transfer",
            entity_type="inventory_stock_transfer",
            entity_id=transfer.id,
            item_id=transfer.item_id,
            transfer_id=transfer.id,
            details={"transfer_number": transfer.transfer_number},
        )
        record_inventory_transfer_update(self.db, transfer=transfer, actor_id=current_user.id, action="requested")
        return self.get_transfer(transfer.id, current_user, request)

    def _transition_transfer(
        self,
        transfer_id: UUID,
        current_user: User,
        request: Request,
        *,
        action: str,
        payload: Optional[InventoryStockTransferDecision] = None,
    ) -> InventoryStockTransfer:
        transfer = self.get_transfer(transfer_id, current_user, request)
        now = datetime.now(timezone.utc)
        if action in {"approve", "reject", "dispatch", "complete"} and not (
            self._can_manage_location(current_user, transfer.from_location)
            or self._can_manage_location(current_user, transfer.to_location)
        ):
            self._deny_location(current_user, request, location_id=transfer.from_location_id, reason="inventory_transfer_manage_denied")

        if action == "approve":
            if transfer.status != InventoryTransferStatus.requested.value:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Only requested transfers can be approved")
            transfer.status = InventoryTransferStatus.approved.value
            transfer.approved_by_id = current_user.id
            transfer.approved_at = now
        elif action == "reject":
            if transfer.status not in {InventoryTransferStatus.requested.value, InventoryTransferStatus.approved.value}:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Transfer cannot be rejected from this status")
            transfer.status = InventoryTransferStatus.rejected.value
            transfer.rejected_by_id = current_user.id
            transfer.rejected_at = now
            transfer.rejection_reason = payload.reason if payload else None
        elif action == "dispatch":
            if transfer.status != InventoryTransferStatus.approved.value:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Only approved transfers can be moved in transit")
            transfer.status = InventoryTransferStatus.in_transit.value
        elif action == "cancel":
            if transfer.status in {
                InventoryTransferStatus.completed.value,
                InventoryTransferStatus.rejected.value,
                InventoryTransferStatus.cancelled.value,
            }:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Transfer cannot be cancelled from this status")
            if transfer.created_by_id != current_user.id and not (
                self._can_manage_location(current_user, transfer.from_location)
                or self._can_manage_location(current_user, transfer.to_location)
            ):
                self._deny_location(current_user, request, location_id=transfer.from_location_id, reason="inventory_transfer_cancel_denied")
            transfer.status = InventoryTransferStatus.cancelled.value
            transfer.cancelled_by_id = current_user.id
            transfer.cancelled_at = now
            transfer.cancel_reason = payload.reason if payload else None
        elif action == "complete":
            if transfer.status not in {InventoryTransferStatus.approved.value, InventoryTransferStatus.in_transit.value}:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Only approved or in-transit transfers can be completed")
            self._complete_transfer(transfer, current_user.id)
            transfer.status = InventoryTransferStatus.completed.value
            transfer.completed_by_id = current_user.id
            transfer.completed_at = now
        else:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Unsupported transfer action")

        if payload and payload.comments:
            transfer.comments = payload.comments
        transfer.updated_by_id = current_user.id
        self.db.add(transfer)
        self.db.commit()
        self._audit(
            request,
            actor_id=current_user.id,
            action=f"{action}_inventory_transfer",
            entity_type="inventory_stock_transfer",
            entity_id=transfer.id,
            item_id=transfer.item_id,
            stock_lot_id=transfer.source_stock_lot_id,
            transfer_id=transfer.id,
            details={"transfer_number": transfer.transfer_number, "status": transfer.status},
        )
        record_inventory_transfer_update(self.db, transfer=transfer, actor_id=current_user.id, action=action)
        if action == "complete":
            self._alert_low_stock_if_needed(transfer.item_id, current_user.id)
        return self.get_transfer(transfer.id, current_user, request)

    def approve_transfer(self, transfer_id: UUID, current_user: User, request: Request) -> InventoryStockTransfer:
        return self._transition_transfer(transfer_id, current_user, request, action="approve")

    def reject_transfer(
        self,
        transfer_id: UUID,
        payload: InventoryStockTransferDecision,
        current_user: User,
        request: Request,
    ) -> InventoryStockTransfer:
        return self._transition_transfer(transfer_id, current_user, request, action="reject", payload=payload)

    def dispatch_transfer(self, transfer_id: UUID, current_user: User, request: Request) -> InventoryStockTransfer:
        return self._transition_transfer(transfer_id, current_user, request, action="dispatch")

    def complete_transfer(self, transfer_id: UUID, current_user: User, request: Request) -> InventoryStockTransfer:
        return self._transition_transfer(transfer_id, current_user, request, action="complete")

    def cancel_transfer(
        self,
        transfer_id: UUID,
        payload: InventoryStockTransferDecision,
        current_user: User,
        request: Request,
    ) -> InventoryStockTransfer:
        return self._transition_transfer(transfer_id, current_user, request, action="cancel", payload=payload)

    def _select_source_lot_for_transfer(self, transfer: InventoryStockTransfer) -> InventoryStockLot:
        if transfer.source_stock_lot_id:
            lot = self.get_stock_lot(transfer.source_stock_lot_id)
            if lot.item_id == transfer.item_id and lot.location_id == transfer.from_location_id:
                return lot
        lots = self.repository.list_stock_lots(
            skip=0,
            limit=50,
            q=None,
            item_id=transfer.item_id,
            department_id=None,
            location_id=transfer.from_location_id,
            care_setting=None,
            status_filter="available",
            expiring_before=None,
            available_only=True,
        )
        for lot in lots:
            if transfer.lot_number and lot.lot_number != transfer.lot_number:
                continue
            if transfer.batch_number and lot.batch_number != transfer.batch_number:
                continue
            return lot
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="No available source lot found for transfer")

    def _complete_transfer(self, transfer: InventoryStockTransfer, actor_id: UUID) -> None:
        source_lot = self._select_source_lot_for_transfer(transfer)
        available = source_lot.quantity_on_hand - source_lot.quantity_reserved
        if transfer.quantity > available:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Insufficient available stock at source location")
        source_lot.quantity_on_hand -= transfer.quantity
        source_lot.updated_by_id = actor_id
        if source_lot.quantity_on_hand <= 0:
            source_lot.status = "depleted"
        self.db.add(source_lot)
        transfer.source_stock_lot_id = source_lot.id
        destination = transfer.to_location
        receive_payload = InventoryReceive(
            item_id=transfer.item_id,
            quantity=transfer.quantity,
            department_id=destination.department_id,
            location_id=destination.id,
            care_setting=destination.care_setting,
            vendor_id=source_lot.vendor_id,
            lot_number=source_lot.lot_number,
            batch_number=source_lot.batch_number,
            serial_number=source_lot.serial_number,
            expiration_date=source_lot.expiration_date,
            received_date=date.today(),
            unit_cost=source_lot.unit_cost,
            notes=f"Transfer {transfer.transfer_number}",
        )
        destination_lot, destination_movement = self._receive_lot(receive_payload, actor_id, movement_type="transfer")
        destination_movement.reference_type = "inventory_transfer"
        destination_movement.reference_id = str(transfer.id)
        transfer.destination_stock_lot_id = destination_lot.id
        self._record_movement(
            item_id=transfer.item_id,
            stock_lot_id=source_lot.id,
            movement_type="transfer",
            quantity=transfer.quantity,
            unit_cost=source_lot.unit_cost,
            department_id=destination.department_id,
            source_department_id=source_lot.department_id,
            destination_department_id=destination.department_id,
            source_location_id=source_lot.location_id,
            destination_location_id=destination.id,
            care_setting=destination.care_setting,
            lot_number=source_lot.lot_number,
            batch_number=source_lot.batch_number,
            expiration_date=source_lot.expiration_date,
            reference_type="inventory_transfer",
            reference_id=str(transfer.id),
            reason=transfer.reason,
            notes=transfer.comments,
            actor_id=actor_id,
        )

    def return_inventory(self, payload: InventoryReturn, current_user: User, request: Request) -> InventoryStockLot:
        item = self._validate_item(payload.item_id, active_only=True)
        location = self._validate_location(payload.location_id)
        department_id = location.department_id if location else payload.department_id
        care_setting = location.care_setting if location else None
        self._validate_department(department_id)
        if payload.stock_lot_id:
            lot = self.get_stock_lot(payload.stock_lot_id, current_user, request)
            if lot.item_id != item.id:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Stock lot does not belong to item")
            if location and lot.location_id != location.id:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Stock lot does not belong to location")
            self._ensure_can_manage_lot(current_user, request, lot, reason="inventory_return_location_denied")
            lot.quantity_on_hand += payload.quantity
            lot.status = "available"
            lot.updated_by_id = current_user.id
            self.db.add(lot)
        else:
            if not location:
                location = self._default_location_for_department(department_id)
                if location:
                    department_id = location.department_id
                    care_setting = location.care_setting
            self._ensure_can_manage_location(
                current_user,
                request,
                location,
                reason="inventory_return_location_denied",
            )
            receive_payload = InventoryReceive(
                item_id=item.id,
                quantity=payload.quantity,
                department_id=department_id,
                location_id=location.id if location else None,
                care_setting=care_setting,
                lot_number=payload.lot_number,
                batch_number=payload.batch_number,
                expiration_date=payload.expiration_date,
                unit_cost=item.standard_unit_cost,
                notes=payload.notes,
            )
            lot, _ = self._receive_lot(receive_payload, current_user.id, movement_type="return")
        movement = self._record_movement(
            item_id=item.id,
            stock_lot_id=lot.id,
            movement_type="return",
            quantity=payload.quantity,
            unit_cost=lot.unit_cost,
            department_id=lot.department_id,
            destination_department_id=lot.department_id,
            destination_location_id=lot.location_id,
            care_setting=lot.care_setting,
            lot_number=lot.lot_number,
            batch_number=lot.batch_number,
            expiration_date=lot.expiration_date,
            reason=payload.reason,
            notes=payload.notes,
            actor_id=current_user.id,
        )
        self.db.commit()
        self._audit(
            request,
            actor_id=current_user.id,
            action="return_inventory",
            entity_type="inventory_stock_lot",
            entity_id=lot.id,
            item_id=item.id,
            stock_lot_id=lot.id,
            movement_id=movement.id,
            details={"quantity": str(payload.quantity), "reason": payload.reason},
        )
        return self.get_stock_lot(lot.id, current_user, request)

    def adjust_inventory(self, payload: InventoryAdjust, current_user: User, request: Request) -> InventoryStockLot:
        lot = self.get_stock_lot(payload.stock_lot_id, current_user, request)
        self._ensure_can_manage_lot(current_user, request, lot, reason="inventory_adjust_location_denied")
        new_quantity = lot.quantity_on_hand + payload.quantity_delta
        if new_quantity < lot.quantity_reserved:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Adjusted stock cannot fall below reserved stock")
        lot.quantity_on_hand = new_quantity
        lot.status = "depleted" if new_quantity <= 0 else ("available" if lot.status == "depleted" else lot.status)
        lot.updated_by_id = current_user.id
        movement = self._record_movement(
            item_id=lot.item_id,
            stock_lot_id=lot.id,
            movement_type="adjust",
            quantity=payload.quantity_delta,
            unit_cost=lot.unit_cost,
            department_id=lot.department_id,
            source_location_id=lot.location_id,
            destination_location_id=lot.location_id,
            care_setting=lot.care_setting,
            lot_number=lot.lot_number,
            batch_number=lot.batch_number,
            expiration_date=lot.expiration_date,
            reason=payload.reason,
            notes=payload.notes,
            actor_id=current_user.id,
        )
        self.db.add(lot)
        self.db.commit()
        self._audit(
            request,
            actor_id=current_user.id,
            action="adjust_inventory",
            entity_type="inventory_stock_lot",
            entity_id=lot.id,
            item_id=lot.item_id,
            stock_lot_id=lot.id,
            movement_id=movement.id,
            details={"quantity_delta": str(payload.quantity_delta), "reason": payload.reason},
        )
        self._alert_low_stock_if_needed(lot.item_id, current_user.id)
        return self.get_stock_lot(lot.id, current_user, request)

    def quarantine_expired_stock(self, payload: InventoryQuarantineExpired, current_user: User, request: Request) -> list[InventoryStockLot]:
        before = payload.before or date.today()
        lots = self.repository.list_stock_lots(
            skip=0,
            limit=200,
            q=None,
            item_id=None,
            department_id=None,
            location_id=None,
            care_setting=None,
            status_filter="available",
            expiring_before=before,
            available_only=False,
            location_ids=self._location_scope_ids(current_user),
        )
        quarantined: list[InventoryStockLot] = []
        for lot in lots:
            if not lot.expiration_date or lot.expiration_date > before or lot.status != "available":
                continue
            lot.status = "expired"
            lot.quarantine_reason = payload.reason
            lot.updated_by_id = current_user.id
            self.db.add(lot)
            self._record_movement(
                item_id=lot.item_id,
                stock_lot_id=lot.id,
                movement_type="quarantine_expired",
                quantity=lot.quantity_on_hand,
                unit_cost=lot.unit_cost,
                department_id=lot.department_id,
                source_location_id=lot.location_id,
                care_setting=lot.care_setting,
                lot_number=lot.lot_number,
                batch_number=lot.batch_number,
                expiration_date=lot.expiration_date,
                reason=payload.reason,
                actor_id=current_user.id,
            )
            quarantined.append(lot)
        self.db.commit()
        self._audit(
            request,
            actor_id=current_user.id,
            action="quarantine_expired_inventory",
            entity_type="inventory_stock_lot",
            entity_id="bulk",
            details={"count": len(quarantined), "before": str(before), "reason": payload.reason},
        )
        return [self.get_stock_lot(lot.id, current_user, request) for lot in quarantined]

    def list_movements(
        self,
        *,
        skip: int,
        limit: int,
        item_id: Optional[UUID],
        stock_lot_id: Optional[UUID],
        department_id: Optional[UUID],
        location_id: Optional[UUID],
        movement_type: Optional[str],
        reference_type: Optional[str],
        reference_id: Optional[str],
        current_user: Optional[User] = None,
    ) -> list[InventoryStockMovement]:
        return self.repository.list_movements(
            skip=skip,
            limit=limit,
            item_id=item_id,
            stock_lot_id=stock_lot_id,
            department_id=department_id,
            movement_type=movement_type,
            reference_type=reference_type,
            reference_id=reference_id,
            location_id=location_id,
            location_ids=self._location_scope_ids(current_user) if current_user else None,
        )

    def _sync_po_totals(self, purchase_order: InventoryPurchaseOrder) -> None:
        subtotal = Decimal("0.00")
        all_received = True
        any_received = False
        for line in purchase_order.lines:
            line.line_total = line.quantity_ordered * line.unit_cost
            if line.quantity_received >= line.quantity_ordered:
                line.status = "received"
                any_received = True
            elif line.quantity_received > 0:
                line.status = "partially_received"
                any_received = True
                all_received = False
            else:
                line.status = "open"
                all_received = False
            subtotal += line.line_total
            self.db.add(line)
        purchase_order.subtotal_amount = subtotal
        if purchase_order.status not in {"draft", "submitted", "cancelled"} and any_received:
            if all_received:
                purchase_order.status = "completed"
                purchase_order.completed_at = purchase_order.completed_at or datetime.now(timezone.utc)
            else:
                purchase_order.status = "partially_received"

    def list_purchase_orders(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        vendor_id: Optional[UUID],
        status_filter: Optional[str],
    ) -> list[InventoryPurchaseOrder]:
        return self.repository.list_purchase_orders(skip=skip, limit=limit, q=q, vendor_id=vendor_id, status_filter=status_filter)

    def get_purchase_order(self, purchase_order_id: UUID) -> InventoryPurchaseOrder:
        purchase_order = self.repository.get_purchase_order(purchase_order_id)
        if not purchase_order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Purchase order not found")
        return purchase_order

    def create_purchase_order(self, payload: PurchaseOrderCreate, actor_id: UUID, request: Request) -> InventoryPurchaseOrder:
        self._validate_vendor(payload.vendor_id)
        self._validate_department(payload.requested_by_department_id)
        po = InventoryPurchaseOrder(
            po_number=self._generate_po_number(),
            vendor_id=payload.vendor_id,
            status="draft",
            requested_by_department_id=payload.requested_by_department_id,
            expected_at=payload.expected_at,
            notes=payload.notes,
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        self.db.add(po)
        self.db.flush()
        for entry in payload.lines:
            item = self._validate_item(entry.item_id, active_only=True)
            line = InventoryPurchaseOrderLine(
                purchase_order_id=po.id,
                item_id=item.id,
                description=entry.description or item.name,
                quantity_ordered=entry.quantity_ordered,
                unit_cost=entry.unit_cost,
                line_total=entry.quantity_ordered * entry.unit_cost,
                status="open",
            )
            self.db.add(line)
        self.db.flush()
        self.db.refresh(po)
        self._sync_po_totals(po)
        self.db.commit()
        po = self.get_purchase_order(po.id)
        self._audit(
            request,
            actor_id=actor_id,
            action="create_purchase_order",
            entity_type="inventory_purchase_order",
            entity_id=po.id,
            purchase_order_id=po.id,
            vendor_id=po.vendor_id,
            details={"po_number": po.po_number, "line_count": len(po.lines), "subtotal": str(po.subtotal_amount)},
        )
        return po

    def update_purchase_order(self, purchase_order_id: UUID, payload: PurchaseOrderUpdate, actor_id: UUID, request: Request) -> InventoryPurchaseOrder:
        po = self.get_purchase_order(purchase_order_id)
        if po.status not in {"draft", "submitted"}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Only draft or submitted purchase orders can be edited")
        values = payload.model_dump(exclude_unset=True)
        if "vendor_id" in values and values["vendor_id"]:
            self._validate_vendor(values["vendor_id"])
        if "requested_by_department_id" in values:
            self._validate_department(values["requested_by_department_id"])
        lines = values.pop("lines", None)
        for field, value in values.items():
            setattr(po, field, value)
        if lines is not None:
            po.lines.clear()
            self.db.flush()
            for entry in lines:
                item = self._validate_item(entry["item_id"] if isinstance(entry, dict) else entry.item_id, active_only=True)
                quantity = entry["quantity_ordered"] if isinstance(entry, dict) else entry.quantity_ordered
                unit_cost = entry["unit_cost"] if isinstance(entry, dict) else entry.unit_cost
                description = entry.get("description") if isinstance(entry, dict) else entry.description
                self.db.add(
                    InventoryPurchaseOrderLine(
                        purchase_order_id=po.id,
                        item_id=item.id,
                        description=description or item.name,
                        quantity_ordered=quantity,
                        unit_cost=unit_cost,
                        line_total=quantity * unit_cost,
                        status="open",
                    )
                )
        po.updated_by_id = actor_id
        self.db.flush()
        self.db.refresh(po)
        self._sync_po_totals(po)
        self.db.add(po)
        self.db.commit()
        po = self.get_purchase_order(po.id)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_purchase_order",
            entity_type="inventory_purchase_order",
            entity_id=po.id,
            purchase_order_id=po.id,
            vendor_id=po.vendor_id,
            details={"po_number": po.po_number, "status": po.status},
        )
        return po

    def submit_purchase_order(self, purchase_order_id: UUID, actor_id: UUID, request: Request) -> InventoryPurchaseOrder:
        po = self.get_purchase_order(purchase_order_id)
        if po.status != "draft":
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Only draft purchase orders can be submitted")
        po.status = "submitted"
        po.submitted_at = datetime.now(timezone.utc)
        po.updated_by_id = actor_id
        self.db.add(po)
        self.db.commit()
        po = self.get_purchase_order(po.id)
        self._audit(request, actor_id=actor_id, action="submit_purchase_order", entity_type="inventory_purchase_order", entity_id=po.id, purchase_order_id=po.id, vendor_id=po.vendor_id, details={"po_number": po.po_number})
        return po

    def approve_purchase_order(self, purchase_order_id: UUID, actor_id: UUID, request: Request) -> InventoryPurchaseOrder:
        po = self.get_purchase_order(purchase_order_id)
        if po.status not in {"submitted", "approved"}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Only submitted purchase orders can be approved")
        po.status = "approved"
        po.approved_at = po.approved_at or datetime.now(timezone.utc)
        po.approved_by_id = actor_id
        po.ordered_at = po.ordered_at or datetime.now(timezone.utc)
        po.updated_by_id = actor_id
        self.db.add(po)
        self.db.commit()
        po = self.get_purchase_order(po.id)
        self._audit(request, actor_id=actor_id, action="approve_purchase_order", entity_type="inventory_purchase_order", entity_id=po.id, purchase_order_id=po.id, vendor_id=po.vendor_id, details={"po_number": po.po_number})
        return po

    def receive_purchase_order(self, purchase_order_id: UUID, payload: PurchaseOrderReceive, current_user: User, request: Request) -> InventoryPurchaseOrder:
        po = self.get_purchase_order(purchase_order_id)
        if po.status not in {"approved", "partially_received"}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Only approved purchase orders can be received")
        lines_by_id = {line.id: line for line in po.lines}
        received_movements: list[InventoryStockMovement] = []
        for line_payload in payload.lines:
            line = lines_by_id.get(line_payload.line_id)
            if not line:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Purchase order line not found")
            remaining = line.quantity_ordered - line.quantity_received
            if line_payload.quantity_received > remaining:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Received quantity exceeds remaining order quantity")
            target_department_id = line_payload.department_id or po.requested_by_department_id
            target_location = self._effective_location_for_stock_input(
                department_id=target_department_id,
                location_id=line_payload.location_id,
            )
            self._ensure_can_manage_location(
                current_user,
                request,
                target_location,
                reason="inventory_receive_purchase_order_location_denied",
            )
            receive_payload = InventoryReceive(
                item_id=line.item_id,
                quantity=line_payload.quantity_received,
                department_id=target_location.department_id if target_location else target_department_id,
                location_id=target_location.id if target_location else None,
                care_setting=target_location.care_setting if target_location else None,
                vendor_id=po.vendor_id,
                purchase_order_id=po.id,
                purchase_order_line_id=line.id,
                lot_number=line_payload.lot_number,
                batch_number=line_payload.batch_number,
                serial_number=line_payload.serial_number,
                expiration_date=line_payload.expiration_date,
                received_date=(payload.received_at.date() if payload.received_at else date.today()),
                unit_cost=line_payload.unit_cost if line_payload.unit_cost is not None else line.unit_cost,
                notes=line_payload.notes,
            )
            _, movement = self._receive_lot(receive_payload, current_user.id, movement_type="receive")
            received_movements.append(movement)
            line.quantity_received += line_payload.quantity_received
            self.db.add(line)
        self._sync_po_totals(po)
        po.updated_by_id = current_user.id
        self.db.add(po)
        self.db.commit()
        po = self.get_purchase_order(po.id)
        self._audit(
            request,
            actor_id=current_user.id,
            action="receive_purchase_order",
            entity_type="inventory_purchase_order",
            entity_id=po.id,
            purchase_order_id=po.id,
            vendor_id=po.vendor_id,
            details={"po_number": po.po_number, "movement_count": len(received_movements), "status": po.status},
        )
        return po

    def cancel_purchase_order(self, purchase_order_id: UUID, payload: PurchaseOrderCancel, actor_id: UUID, request: Request) -> InventoryPurchaseOrder:
        po = self.get_purchase_order(purchase_order_id)
        if po.status in {"completed", "cancelled"}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Completed or cancelled purchase orders cannot be cancelled")
        po.status = "cancelled"
        po.cancel_reason = payload.reason
        po.cancelled_at = datetime.now(timezone.utc)
        po.updated_by_id = actor_id
        self.db.add(po)
        self.db.commit()
        po = self.get_purchase_order(po.id)
        self._audit(
            request,
            actor_id=actor_id,
            action="cancel_purchase_order",
            entity_type="inventory_purchase_order",
            entity_id=po.id,
            purchase_order_id=po.id,
            vendor_id=po.vendor_id,
            details={"po_number": po.po_number, "reason": payload.reason},
        )
        return po

    def list_audit_events(
        self,
        *,
        skip: int,
        limit: int,
        entity_type: Optional[str],
        entity_id: Optional[str],
        item_id: Optional[UUID],
        stock_lot_id: Optional[UUID],
        purchase_order_id: Optional[UUID],
        vendor_id: Optional[UUID],
    ):
        return self.repository.list_audit_events(
            skip=skip,
            limit=limit,
            entity_type=entity_type,
            entity_id=entity_id,
            item_id=item_id,
            stock_lot_id=stock_lot_id,
            purchase_order_id=purchase_order_id,
            vendor_id=vendor_id,
        )

    def dashboard(self) -> InventoryDashboardRead:
        counts = self.repository.dashboard_counts()
        low_stock_rows = self.repository.low_stock_alerts(limit=50)
        low_stock_alerts = [
            LowStockAlert(
                item_id=row.InventoryItem.id,
                item_code=row.InventoryItem.item_code,
                item_name=row.InventoryItem.name,
                item_type=InventoryItemType(row.InventoryItem.item_type),
                current_stock=Decimal(row.current_stock or 0),
                reserved_stock=Decimal(row.reserved_stock or 0),
                low_stock_threshold=row.InventoryItem.low_stock_threshold,
                reorder_quantity=row.InventoryItem.reorder_quantity,
                unit=row.InventoryItem.unit.abbreviation if row.InventoryItem.unit else None,
            )
            for row in low_stock_rows
        ]
        expiring = [
            ExpiringInventoryAlert(
                stock_lot_id=lot.id,
                item_id=lot.item_id,
                item_name=lot.item.name if lot.item else "Unknown item",
                lot_number=lot.lot_number,
                batch_number=lot.batch_number,
                department_name=lot.department.name if lot.department else None,
                expiration_date=lot.expiration_date or date.today(),
                quantity_available=lot.quantity_available,
            )
            for lot in self.repository.expiring_inventory(days=30, limit=20)
            if lot.expiration_date
        ]
        valuation = [
            InventoryValuationBucket(label=row.item_type, quantity=Decimal(row.quantity or 0), value=Decimal(row.value or 0))
            for row in self.repository.valuation_by_type()
        ]
        trends = [
            UsageTrendBucket(bucket=row.bucket.date(), quantity=Decimal(row.quantity or 0), value=Decimal(row.value or 0))
            for row in self.repository.usage_trends(days=14)
        ]
        vendor_metrics = [
            VendorMetric(
                vendor_id=row.id,
                vendor_name=row.name,
                purchase_orders=int(row.purchase_orders or 0),
                completed_orders=int(row.completed_orders or 0),
                total_spend=Decimal(row.total_spend or 0),
            )
            for row in self.repository.vendor_metrics()
        ]
        department_consumption = [
            DepartmentConsumptionMetric(
                department_id=row.department_id,
                department_name=row.department_name,
                quantity=Decimal(row.quantity or 0),
                value=Decimal(row.value or 0),
            )
            for row in self.repository.department_consumption()
        ]
        return InventoryDashboardRead(
            **counts,
            low_stock_count=len(low_stock_alerts),
            low_stock_alerts=low_stock_alerts[:10],
            expiring_inventory=expiring,
            valuation_by_type=valuation,
            usage_trends=trends,
            vendor_metrics=vendor_metrics,
            department_consumption=department_consumption,
        )
