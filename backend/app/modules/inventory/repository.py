from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.modules.inventory.models import (
    InventoryAuditEvent,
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


class InventoryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _item_options(self):
        return (
            selectinload(InventoryItem.category),
            selectinload(InventoryItem.unit),
            selectinload(InventoryItem.preferred_vendor),
            selectinload(InventoryItem.medication),
        )

    def _stock_options(self):
        return (
            selectinload(InventoryStockLot.item).options(*self._item_options()),
            selectinload(InventoryStockLot.department),
            selectinload(InventoryStockLot.location).selectinload(InventoryStockLocation.department),
            selectinload(InventoryStockLot.location).selectinload(InventoryStockLocation.manager_staff),
            selectinload(InventoryStockLot.vendor),
        )

    def _location_options(self):
        return (
            selectinload(InventoryStockLocation.department),
            selectinload(InventoryStockLocation.manager_staff),
        )

    def _transfer_options(self):
        return (
            selectinload(InventoryStockTransfer.from_location).selectinload(InventoryStockLocation.department),
            selectinload(InventoryStockTransfer.to_location).selectinload(InventoryStockLocation.department),
            selectinload(InventoryStockTransfer.item).options(*self._item_options()),
            selectinload(InventoryStockTransfer.source_stock_lot).options(*self._stock_options()),
            selectinload(InventoryStockTransfer.destination_stock_lot).options(*self._stock_options()),
            selectinload(InventoryStockTransfer.requested_by),
            selectinload(InventoryStockTransfer.approved_by),
            selectinload(InventoryStockTransfer.rejected_by),
            selectinload(InventoryStockTransfer.completed_by),
            selectinload(InventoryStockTransfer.cancelled_by),
        )

    def _po_options(self):
        return (
            selectinload(InventoryPurchaseOrder.vendor),
            selectinload(InventoryPurchaseOrder.requested_by_department),
            selectinload(InventoryPurchaseOrder.approved_by),
            selectinload(InventoryPurchaseOrder.lines)
            .selectinload(InventoryPurchaseOrderLine.item)
            .options(*self._item_options()),
        )

    def attach_stock_totals(self, items: list[InventoryItem]) -> list[InventoryItem]:
        if not items:
            return items
        item_ids = [item.id for item in items]
        rows = self.db.execute(
            select(
                InventoryStockLot.item_id,
                func.coalesce(func.sum(InventoryStockLot.quantity_on_hand), 0).label("current_stock"),
                func.coalesce(func.sum(InventoryStockLot.quantity_reserved), 0).label("reserved_stock"),
            )
            .where(InventoryStockLot.item_id.in_(item_ids), InventoryStockLot.status.in_(("available", "quarantined")))
            .group_by(InventoryStockLot.item_id)
        ).all()
        totals = {
            row.item_id: (Decimal(row.current_stock or 0), Decimal(row.reserved_stock or 0))
            for row in rows
        }
        for item in items:
            current_stock, reserved_stock = totals.get(item.id, (Decimal("0.00"), Decimal("0.00")))
            setattr(item, "current_stock", current_stock)
            setattr(item, "reserved_stock", reserved_stock)
        return items

    def get_category(self, category_id: UUID) -> Optional[InventoryCategory]:
        return self.db.get(InventoryCategory, category_id)

    def get_category_by_code(self, code: str) -> Optional[InventoryCategory]:
        return self.db.scalar(select(InventoryCategory).where(InventoryCategory.code == code))

    def list_categories(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        item_type: Optional[str],
        is_active: Optional[bool],
    ) -> list[InventoryCategory]:
        statement = select(InventoryCategory)
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(or_(InventoryCategory.code.ilike(search), InventoryCategory.name.ilike(search)))
        if item_type:
            statement = statement.where(InventoryCategory.item_type == item_type)
        if is_active is not None:
            statement = statement.where(InventoryCategory.is_active == is_active)
        return list(self.db.scalars(statement.order_by(InventoryCategory.name.asc()).offset(skip).limit(limit)).all())

    def get_unit(self, unit_id: UUID) -> Optional[InventoryUnit]:
        return self.db.get(InventoryUnit, unit_id)

    def get_unit_by_code(self, code: str) -> Optional[InventoryUnit]:
        return self.db.scalar(select(InventoryUnit).where(InventoryUnit.code == code))

    def list_units(self, *, skip: int, limit: int, q: Optional[str], is_active: Optional[bool]) -> list[InventoryUnit]:
        statement = select(InventoryUnit)
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(or_(InventoryUnit.code.ilike(search), InventoryUnit.name.ilike(search), InventoryUnit.abbreviation.ilike(search)))
        if is_active is not None:
            statement = statement.where(InventoryUnit.is_active == is_active)
        return list(self.db.scalars(statement.order_by(InventoryUnit.name.asc()).offset(skip).limit(limit)).all())

    def get_vendor(self, vendor_id: UUID) -> Optional[InventoryVendor]:
        return self.db.get(InventoryVendor, vendor_id)

    def get_vendor_by_code(self, code: str) -> Optional[InventoryVendor]:
        return self.db.scalar(select(InventoryVendor).where(InventoryVendor.code == code))

    def list_vendors(self, *, skip: int, limit: int, q: Optional[str], is_active: Optional[bool]) -> list[InventoryVendor]:
        statement = select(InventoryVendor)
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(
                or_(
                    InventoryVendor.code.ilike(search),
                    InventoryVendor.name.ilike(search),
                    InventoryVendor.email.ilike(search),
                    InventoryVendor.phone.ilike(search),
                )
            )
        if is_active is not None:
            statement = statement.where(InventoryVendor.is_active == is_active)
        return list(self.db.scalars(statement.order_by(InventoryVendor.name.asc()).offset(skip).limit(limit)).all())

    def get_item(self, item_id: UUID) -> Optional[InventoryItem]:
        item = self.db.scalar(select(InventoryItem).options(*self._item_options()).where(InventoryItem.id == item_id))
        if item:
            self.attach_stock_totals([item])
        return item

    def get_item_by_code(self, item_code: str) -> Optional[InventoryItem]:
        return self.db.scalar(select(InventoryItem).where(InventoryItem.item_code == item_code))

    def get_item_by_barcode(self, barcode: str) -> Optional[InventoryItem]:
        return self.db.scalar(select(InventoryItem).where(InventoryItem.barcode == barcode))

    def get_item_by_medication(self, medication_id: UUID) -> Optional[InventoryItem]:
        item = self.db.scalar(
            select(InventoryItem)
            .options(*self._item_options())
            .where(
                InventoryItem.medication_id == medication_id,
                InventoryItem.item_type == "medication",
                InventoryItem.is_active.is_(True),
            )
        )
        if item:
            self.attach_stock_totals([item])
        return item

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
        statement = select(InventoryItem).options(*self._item_options())
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(
                or_(
                    InventoryItem.item_code.ilike(search),
                    InventoryItem.name.ilike(search),
                    InventoryItem.sku.ilike(search),
                    InventoryItem.barcode.ilike(search),
                    InventoryItem.manufacturer.ilike(search),
                    InventoryItem.model_number.ilike(search),
                    InventoryItem.billing_code.ilike(search),
                )
            )
        if item_type:
            statement = statement.where(InventoryItem.item_type == item_type)
        if category_id:
            statement = statement.where(InventoryItem.category_id == category_id)
        if vendor_id:
            statement = statement.where(InventoryItem.preferred_vendor_id == vendor_id)
        if medication_id:
            statement = statement.where(InventoryItem.medication_id == medication_id)
        if is_active is not None:
            statement = statement.where(InventoryItem.is_active == is_active)
        statement = statement.order_by(InventoryItem.name.asc()).offset(skip).limit(limit)
        items = list(self.db.scalars(statement).unique().all())
        self.attach_stock_totals(items)
        if low_stock is not None:
            items = [
                item
                for item in items
                if (getattr(item, "current_stock", Decimal("0.00")) <= item.low_stock_threshold) == low_stock
            ]
        return items

    def get_stock_lot(self, stock_lot_id: UUID) -> Optional[InventoryStockLot]:
        return self.db.scalar(
            select(InventoryStockLot).options(*self._stock_options()).where(InventoryStockLot.id == stock_lot_id)
        )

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
        location_ids: Optional[set[UUID]] = None,
    ) -> list[InventoryStockLot]:
        statement = select(InventoryStockLot).join(InventoryStockLot.item).options(*self._stock_options())
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(
                or_(
                    InventoryItem.item_code.ilike(search),
                    InventoryItem.name.ilike(search),
                    InventoryStockLot.lot_number.ilike(search),
                    InventoryStockLot.batch_number.ilike(search),
                    InventoryStockLot.serial_number.ilike(search),
                )
            )
        if item_id:
            statement = statement.where(InventoryStockLot.item_id == item_id)
        if department_id:
            statement = statement.where(InventoryStockLot.department_id == department_id)
        if location_id:
            statement = statement.where(InventoryStockLot.location_id == location_id)
        if care_setting:
            statement = statement.where(InventoryStockLot.care_setting == care_setting)
        if location_ids is not None:
            if not location_ids:
                return []
            statement = statement.where(InventoryStockLot.location_id.in_(location_ids))
        if status_filter:
            statement = statement.where(InventoryStockLot.status == status_filter)
        if expiring_before:
            statement = statement.where(InventoryStockLot.expiration_date.is_not(None), InventoryStockLot.expiration_date <= expiring_before)
        if available_only:
            statement = statement.where(
                InventoryStockLot.status == "available",
                InventoryStockLot.quantity_on_hand > InventoryStockLot.quantity_reserved,
            )
        statement = statement.order_by(
            InventoryStockLot.expiration_date.asc().nullslast(),
            InventoryStockLot.received_date.asc(),
            InventoryStockLot.created_at.asc(),
        )
        return list(self.db.scalars(statement.offset(skip).limit(limit)).unique().all())

    def next_available_lots(
        self,
        item_id: UUID,
        department_id: Optional[UUID],
        quantity: Decimal,
        *,
        location_id: Optional[UUID] = None,
    ) -> list[InventoryStockLot]:
        statement = (
            select(InventoryStockLot)
            .where(
                InventoryStockLot.item_id == item_id,
                InventoryStockLot.status == "available",
                InventoryStockLot.quantity_on_hand > InventoryStockLot.quantity_reserved,
            )
            .order_by(
                InventoryStockLot.expiration_date.asc().nullslast(),
                InventoryStockLot.received_date.asc(),
                InventoryStockLot.created_at.asc(),
            )
        )
        if department_id:
            statement = statement.where(InventoryStockLot.department_id == department_id)
        if location_id:
            statement = statement.where(InventoryStockLot.location_id == location_id)
        lots = list(self.db.scalars(statement).all())
        selected: list[InventoryStockLot] = []
        remaining = quantity
        for lot in lots:
            available = lot.quantity_on_hand - lot.quantity_reserved
            if available <= 0:
                continue
            selected.append(lot)
            remaining -= min(available, remaining)
            if remaining <= 0:
                break
        return selected

    def find_stock_lot_identity(
        self,
        *,
        item_id: UUID,
        department_id: Optional[UUID],
        lot_number: Optional[str],
        batch_number: Optional[str],
        serial_number: Optional[str],
        location_id: Optional[UUID] = None,
    ) -> Optional[InventoryStockLot]:
        return self.db.scalar(
            select(InventoryStockLot).where(
                InventoryStockLot.item_id == item_id,
                InventoryStockLot.location_id.is_(location_id) if location_id is None else InventoryStockLot.location_id == location_id,
                InventoryStockLot.department_id.is_(department_id) if department_id is None else InventoryStockLot.department_id == department_id,
                InventoryStockLot.lot_number.is_(lot_number) if lot_number is None else InventoryStockLot.lot_number == lot_number,
                InventoryStockLot.batch_number.is_(batch_number) if batch_number is None else InventoryStockLot.batch_number == batch_number,
                InventoryStockLot.serial_number.is_(serial_number) if serial_number is None else InventoryStockLot.serial_number == serial_number,
            )
        )

    def list_movements(
        self,
        *,
        skip: int,
        limit: int,
        item_id: Optional[UUID],
        stock_lot_id: Optional[UUID],
        department_id: Optional[UUID],
        movement_type: Optional[str],
        reference_type: Optional[str],
        reference_id: Optional[str],
        location_id: Optional[UUID] = None,
        location_ids: Optional[set[UUID]] = None,
    ) -> list[InventoryStockMovement]:
        statement = (
            select(InventoryStockMovement)
            .options(
                selectinload(InventoryStockMovement.item).options(*self._item_options()),
                selectinload(InventoryStockMovement.department),
                selectinload(InventoryStockMovement.source_department),
                selectinload(InventoryStockMovement.destination_department),
                selectinload(InventoryStockMovement.source_location).selectinload(InventoryStockLocation.department),
                selectinload(InventoryStockMovement.destination_location).selectinload(InventoryStockLocation.department),
                selectinload(InventoryStockMovement.performed_by),
            )
            .order_by(InventoryStockMovement.performed_at.desc(), InventoryStockMovement.created_at.desc())
        )
        if item_id:
            statement = statement.where(InventoryStockMovement.item_id == item_id)
        if stock_lot_id:
            statement = statement.where(InventoryStockMovement.stock_lot_id == stock_lot_id)
        if department_id:
            statement = statement.where(
                or_(
                    InventoryStockMovement.department_id == department_id,
                    InventoryStockMovement.source_department_id == department_id,
                    InventoryStockMovement.destination_department_id == department_id,
                )
            )
        if location_id:
            statement = statement.where(
                or_(
                    InventoryStockMovement.source_location_id == location_id,
                    InventoryStockMovement.destination_location_id == location_id,
                )
            )
        if location_ids is not None:
            if not location_ids:
                return []
            statement = statement.where(
                or_(
                    InventoryStockMovement.source_location_id.in_(location_ids),
                    InventoryStockMovement.destination_location_id.in_(location_ids),
                )
            )
        if movement_type:
            statement = statement.where(InventoryStockMovement.movement_type == movement_type)
        if reference_type:
            statement = statement.where(InventoryStockMovement.reference_type == reference_type)
        if reference_id:
            statement = statement.where(InventoryStockMovement.reference_id == reference_id)
        return list(self.db.scalars(statement.offset(skip).limit(limit)).unique().all())

    def get_location(self, location_id: UUID) -> Optional[InventoryStockLocation]:
        return self.db.scalar(
            select(InventoryStockLocation).options(*self._location_options()).where(InventoryStockLocation.id == location_id)
        )

    def get_location_by_code(self, code: str) -> Optional[InventoryStockLocation]:
        return self.db.scalar(select(InventoryStockLocation).where(InventoryStockLocation.code == code.upper()))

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
        location_ids: Optional[set[UUID]] = None,
    ) -> list[InventoryStockLocation]:
        statement = select(InventoryStockLocation).options(*self._location_options())
        if location_ids is not None:
            if not location_ids:
                return []
            statement = statement.where(InventoryStockLocation.id.in_(location_ids))
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(or_(InventoryStockLocation.name.ilike(search), InventoryStockLocation.code.ilike(search)))
        if department_id:
            statement = statement.where(InventoryStockLocation.department_id == department_id)
        if care_setting:
            statement = statement.where(InventoryStockLocation.care_setting == care_setting)
        if location_type:
            statement = statement.where(InventoryStockLocation.location_type == location_type)
        if is_active is not None:
            statement = statement.where(InventoryStockLocation.is_active == is_active)
        return list(self.db.scalars(statement.order_by(InventoryStockLocation.name.asc()).offset(skip).limit(limit)).unique().all())

    def attach_location_totals(self, locations: list[InventoryStockLocation]) -> list[InventoryStockLocation]:
        if not locations:
            return locations
        location_ids = [location.id for location in locations]
        rows = self.db.execute(
            select(
                InventoryStockLot.location_id,
                func.coalesce(func.sum(InventoryStockLot.quantity_on_hand - InventoryStockLot.quantity_reserved), 0).label("available_quantity"),
                func.coalesce(func.sum(InventoryStockLot.quantity_on_hand * InventoryStockLot.unit_cost), 0).label("stock_value"),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                and_(
                                    InventoryStockLot.status == "available",
                                    InventoryStockLot.expiration_date.is_not(None),
                                    InventoryStockLot.expiration_date <= date.today() + timedelta(days=30),
                                ),
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ).label("expiring_count"),
            )
            .where(InventoryStockLot.location_id.in_(location_ids))
            .group_by(InventoryStockLot.location_id)
        ).all()
        low_rows = self.db.execute(
            select(
                InventoryStockLot.location_id,
                func.count(InventoryItem.id).label("low_stock_count"),
            )
            .join(InventoryItem, InventoryItem.id == InventoryStockLot.item_id)
            .where(InventoryStockLot.location_id.in_(location_ids), InventoryItem.low_stock_threshold > 0)
            .group_by(InventoryStockLot.location_id, InventoryStockLot.item_id, InventoryItem.low_stock_threshold)
            .having(func.coalesce(func.sum(InventoryStockLot.quantity_on_hand), 0) <= InventoryItem.low_stock_threshold)
        ).all()
        totals = {row.location_id: row for row in rows}
        low_counts: dict[UUID, int] = {}
        for row in low_rows:
            low_counts[row.location_id] = low_counts.get(row.location_id, 0) + 1
        for location in locations:
            row = totals.get(location.id)
            setattr(location, "available_quantity", Decimal(row.available_quantity or 0) if row else Decimal("0.00"))
            setattr(location, "stock_value", Decimal(row.stock_value or 0) if row else Decimal("0.00"))
            setattr(location, "expiring_count", int(row.expiring_count or 0) if row else 0)
            setattr(location, "low_stock_count", low_counts.get(location.id, 0))
        return locations

    def get_transfer(self, transfer_id: UUID) -> Optional[InventoryStockTransfer]:
        return self.db.scalar(
            select(InventoryStockTransfer)
            .options(*self._transfer_options())
            .where(InventoryStockTransfer.id == transfer_id)
        )

    def get_transfer_by_number(self, transfer_number: str) -> Optional[InventoryStockTransfer]:
        return self.db.scalar(select(InventoryStockTransfer).where(InventoryStockTransfer.transfer_number == transfer_number))

    def list_transfers(
        self,
        *,
        skip: int,
        limit: int,
        status_filter: Optional[str],
        item_id: Optional[UUID],
        from_location_id: Optional[UUID],
        to_location_id: Optional[UUID],
        location_ids: Optional[set[UUID]] = None,
    ) -> list[InventoryStockTransfer]:
        statement = select(InventoryStockTransfer).options(*self._transfer_options())
        if location_ids is not None:
            if not location_ids:
                return []
            statement = statement.where(
                or_(
                    InventoryStockTransfer.from_location_id.in_(location_ids),
                    InventoryStockTransfer.to_location_id.in_(location_ids),
                )
            )
        if status_filter:
            statement = statement.where(InventoryStockTransfer.status == status_filter)
        if item_id:
            statement = statement.where(InventoryStockTransfer.item_id == item_id)
        if from_location_id:
            statement = statement.where(InventoryStockTransfer.from_location_id == from_location_id)
        if to_location_id:
            statement = statement.where(InventoryStockTransfer.to_location_id == to_location_id)
        return list(self.db.scalars(statement.order_by(InventoryStockTransfer.created_at.desc()).offset(skip).limit(limit)).unique().all())

    def get_purchase_order(self, purchase_order_id: UUID) -> Optional[InventoryPurchaseOrder]:
        return self.db.scalar(
            select(InventoryPurchaseOrder).options(*self._po_options()).where(InventoryPurchaseOrder.id == purchase_order_id)
        )

    def get_purchase_order_by_number(self, po_number: str) -> Optional[InventoryPurchaseOrder]:
        return self.db.scalar(select(InventoryPurchaseOrder).where(InventoryPurchaseOrder.po_number == po_number))

    def list_purchase_orders(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        vendor_id: Optional[UUID],
        status_filter: Optional[str],
    ) -> list[InventoryPurchaseOrder]:
        statement = select(InventoryPurchaseOrder).join(InventoryPurchaseOrder.vendor).options(*self._po_options())
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(or_(InventoryPurchaseOrder.po_number.ilike(search), InventoryVendor.name.ilike(search)))
        if vendor_id:
            statement = statement.where(InventoryPurchaseOrder.vendor_id == vendor_id)
        if status_filter:
            statement = statement.where(InventoryPurchaseOrder.status == status_filter)
        statement = statement.order_by(InventoryPurchaseOrder.created_at.desc()).offset(skip).limit(limit)
        return list(self.db.scalars(statement).unique().all())

    def add_audit_event(
        self,
        *,
        actor_id: Optional[UUID],
        entity_type: str,
        entity_id: Optional[str],
        action: str,
        item_id: Optional[UUID] = None,
        stock_lot_id: Optional[UUID] = None,
        movement_id: Optional[UUID] = None,
        purchase_order_id: Optional[UUID] = None,
        transfer_id: Optional[UUID] = None,
        vendor_id: Optional[UUID] = None,
        details: Optional[dict[str, Any]] = None,
        commit: bool = True,
    ) -> InventoryAuditEvent:
        event = InventoryAuditEvent(
            actor_id=actor_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            item_id=item_id,
            stock_lot_id=stock_lot_id,
            movement_id=movement_id,
            purchase_order_id=purchase_order_id,
            transfer_id=transfer_id,
            vendor_id=vendor_id,
            details=details,
        )
        self.db.add(event)
        if commit:
            self.db.commit()
        else:
            self.db.flush()
        self.db.refresh(event)
        return event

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
    ) -> list[InventoryAuditEvent]:
        statement = select(InventoryAuditEvent).options(selectinload(InventoryAuditEvent.actor))
        if entity_type:
            statement = statement.where(InventoryAuditEvent.entity_type == entity_type)
        if entity_id:
            statement = statement.where(InventoryAuditEvent.entity_id == entity_id)
        if item_id:
            statement = statement.where(InventoryAuditEvent.item_id == item_id)
        if stock_lot_id:
            statement = statement.where(InventoryAuditEvent.stock_lot_id == stock_lot_id)
        if purchase_order_id:
            statement = statement.where(InventoryAuditEvent.purchase_order_id == purchase_order_id)
        if vendor_id:
            statement = statement.where(InventoryAuditEvent.vendor_id == vendor_id)
        return list(self.db.scalars(statement.order_by(InventoryAuditEvent.created_at.desc()).offset(skip).limit(limit)).all())

    def dashboard_counts(self) -> dict[str, Any]:
        today = date.today()
        expiring_before = today + timedelta(days=30)
        active_items = int(self.db.scalar(select(func.count(InventoryItem.id)).where(InventoryItem.is_active.is_(True))) or 0)
        total_items = int(self.db.scalar(select(func.count(InventoryItem.id))) or 0)
        vendor_count = int(self.db.scalar(select(func.count(InventoryVendor.id)).where(InventoryVendor.is_active.is_(True))) or 0)
        expiring_count = int(
            self.db.scalar(
                select(func.count(InventoryStockLot.id)).where(
                    InventoryStockLot.status == "available",
                    InventoryStockLot.expiration_date.is_not(None),
                    InventoryStockLot.expiration_date <= expiring_before,
                    InventoryStockLot.quantity_on_hand > InventoryStockLot.quantity_reserved,
                )
            )
            or 0
        )
        open_purchase_orders = int(
            self.db.scalar(
                select(func.count(InventoryPurchaseOrder.id)).where(
                    InventoryPurchaseOrder.status.in_(("draft", "submitted", "approved", "partially_received"))
                )
            )
            or 0
        )
        pending_approvals = int(
            self.db.scalar(select(func.count(InventoryPurchaseOrder.id)).where(InventoryPurchaseOrder.status == "submitted")) or 0
        )
        inventory_value = Decimal(
            self.db.scalar(select(func.coalesce(func.sum(InventoryStockLot.quantity_on_hand * InventoryStockLot.unit_cost), 0))) or 0
        )
        reserved_value = Decimal(
            self.db.scalar(select(func.coalesce(func.sum(InventoryStockLot.quantity_reserved * InventoryStockLot.unit_cost), 0))) or 0
        )
        since = datetime.now(timezone.utc) - timedelta(days=30)
        usage_30d = Decimal(
            self.db.scalar(
                select(func.coalesce(func.sum(InventoryStockMovement.quantity), 0)).where(
                    InventoryStockMovement.movement_type.in_(("consume", "pharmacy_dispense", "laboratory_usage", "imaging_usage")),
                    InventoryStockMovement.performed_at >= since,
                )
            )
            or 0
        )
        return {
            "total_items": total_items,
            "active_items": active_items,
            "vendor_count": vendor_count,
            "expiring_count": expiring_count,
            "open_purchase_orders": open_purchase_orders,
            "pending_approvals": pending_approvals,
            "inventory_value": inventory_value,
            "reserved_stock_value": reserved_value,
            "usage_30d": usage_30d,
        }

    def low_stock_alerts(self, limit: int = 10) -> list[Any]:
        current_stock = func.coalesce(func.sum(InventoryStockLot.quantity_on_hand), 0)
        reserved_stock = func.coalesce(func.sum(InventoryStockLot.quantity_reserved), 0)
        statement = (
            select(InventoryItem, current_stock.label("current_stock"), reserved_stock.label("reserved_stock"))
            .outerjoin(InventoryStockLot, InventoryStockLot.item_id == InventoryItem.id)
            .where(InventoryItem.is_active.is_(True))
            .group_by(InventoryItem.id)
            .having(current_stock <= InventoryItem.low_stock_threshold)
            .order_by((current_stock - InventoryItem.low_stock_threshold).asc())
            .limit(limit)
        )
        return self.db.execute(statement).all()

    def expiring_inventory(self, days: int = 30, limit: int = 10) -> list[InventoryStockLot]:
        return self.list_stock_lots(
            skip=0,
            limit=limit,
            q=None,
            item_id=None,
            department_id=None,
            status_filter="available",
            expiring_before=date.today() + timedelta(days=days),
            available_only=True,
        )

    def valuation_by_type(self) -> list[Any]:
        statement = (
            select(
                InventoryItem.item_type,
                func.coalesce(func.sum(InventoryStockLot.quantity_on_hand), 0).label("quantity"),
                func.coalesce(func.sum(InventoryStockLot.quantity_on_hand * InventoryStockLot.unit_cost), 0).label("value"),
            )
            .join(InventoryStockLot, InventoryStockLot.item_id == InventoryItem.id)
            .group_by(InventoryItem.item_type)
            .order_by(InventoryItem.item_type.asc())
        )
        return self.db.execute(statement).all()

    def usage_trends(self, days: int = 14) -> list[Any]:
        since = datetime.now(timezone.utc) - timedelta(days=days)
        bucket = func.date_trunc("day", InventoryStockMovement.performed_at)
        statement = (
            select(
                bucket.label("bucket"),
                func.coalesce(func.sum(InventoryStockMovement.quantity), 0).label("quantity"),
                func.coalesce(func.sum(InventoryStockMovement.quantity * InventoryStockMovement.unit_cost), 0).label("value"),
            )
            .where(
                InventoryStockMovement.movement_type.in_(("consume", "pharmacy_dispense", "laboratory_usage", "imaging_usage")),
                InventoryStockMovement.performed_at >= since,
            )
            .group_by(bucket)
            .order_by(bucket.asc())
        )
        return self.db.execute(statement).all()

    def vendor_metrics(self, limit: int = 8) -> list[Any]:
        statement = (
            select(
                InventoryVendor.id,
                InventoryVendor.name,
                func.count(InventoryPurchaseOrder.id).label("purchase_orders"),
                func.coalesce(
                    func.sum(case((InventoryPurchaseOrder.status == "completed", 1), else_=0)),
                    0,
                ).label("completed_orders"),
                func.coalesce(func.sum(InventoryPurchaseOrder.subtotal_amount), 0).label("total_spend"),
            )
            .join(InventoryPurchaseOrder, InventoryPurchaseOrder.vendor_id == InventoryVendor.id)
            .group_by(InventoryVendor.id, InventoryVendor.name)
            .order_by(func.coalesce(func.sum(InventoryPurchaseOrder.subtotal_amount), 0).desc())
            .limit(limit)
        )
        return self.db.execute(statement).all()

    def department_consumption(self, limit: int = 8) -> list[Any]:
        from app.modules.departments.models import Department

        statement = (
            select(
                InventoryStockMovement.department_id,
                func.coalesce(Department.name, "Central stock").label("department_name"),
                func.coalesce(func.sum(InventoryStockMovement.quantity), 0).label("quantity"),
                func.coalesce(func.sum(InventoryStockMovement.quantity * InventoryStockMovement.unit_cost), 0).label("value"),
            )
            .outerjoin(Department, Department.id == InventoryStockMovement.department_id)
            .where(InventoryStockMovement.movement_type.in_(("consume", "pharmacy_dispense", "laboratory_usage", "imaging_usage")))
            .group_by(InventoryStockMovement.department_id, Department.name)
            .order_by(func.coalesce(func.sum(InventoryStockMovement.quantity * InventoryStockMovement.unit_cost), 0).desc())
            .limit(limit)
        )
        return self.db.execute(statement).all()
