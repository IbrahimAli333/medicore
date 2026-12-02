import { type ID, type ListParams, type Paginated } from "@/types/common";
import {
  type InventoryAdjustPayload,
  type InventoryAllocatePayload,
  type InventoryCategory,
  type InventoryConsumePayload,
  type InventoryDashboardSummary,
  type InventoryItem,
  type InventoryItemPayload,
  type InventoryItemType,
  type InventoryLocationType,
  type InventoryMovement,
  type InventoryMovementType,
  type InventoryReceivePayload,
  type InventoryReturnPayload,
  type InventoryStockLocation,
  type InventoryStockLocationPayload,
  type InventoryStockLot,
  type InventoryStockStatus,
  type InventoryStockTransfer,
  type InventoryStockTransferDecisionPayload,
  type InventoryStockTransferPayload,
  type InventoryTransferStatus,
  type InventoryTransferPayload,
  type InventoryUnit,
  type InventoryVendor,
  type InventoryVendorPayload,
  type PurchaseOrder,
  type PurchaseOrderPayload,
  type PurchaseOrderReceivePayload,
  type PurchaseOrderStatus,
  type CareSetting,
} from "@/types/inventory";

import { apiDelete, apiGet, apiPatch, apiPost } from "./client";
import { endpoints } from "./endpoints";
import { type components } from "./generated";
import { clampBackendPageSize } from "./pagination";

type DecimalDto = number | string;

export interface InventoryItemListParams extends ListParams {
  itemType?: InventoryItemType;
  categoryId?: ID;
  vendorId?: ID;
  medicationId?: ID;
  isActive?: boolean;
  lowStock?: boolean;
}

export interface InventoryStockListParams extends ListParams {
  itemId?: ID;
  departmentId?: ID;
  locationId?: ID;
  careSetting?: CareSetting;
  status?: InventoryStockStatus;
  expiringBefore?: string;
  availableOnly?: boolean;
}

export interface InventoryMovementListParams extends ListParams {
  itemId?: ID;
  stockLotId?: ID;
  departmentId?: ID;
  locationId?: ID;
  movementType?: InventoryMovementType;
  referenceType?: string;
  referenceId?: string;
}

export interface InventoryPurchaseOrderListParams extends ListParams {
  vendorId?: ID;
  status?: PurchaseOrderStatus;
}

export interface InventoryLocationListParams extends ListParams {
  departmentId?: ID;
  careSetting?: CareSetting;
  locationType?: InventoryLocationType;
  isActive?: boolean;
}

export interface InventoryTransferListParams extends ListParams {
  status?: InventoryTransferStatus;
  itemId?: ID;
  fromLocationId?: ID;
  toLocationId?: ID;
}

export interface InventoryVendorListParams extends ListParams {
  isActive?: boolean;
}

type CategoryDto = components["schemas"]["InventoryCategoryRead"];
type UnitDto = components["schemas"]["InventoryUnitRead"];
type VendorDto = components["schemas"]["InventoryVendorRead"];
type ItemDto = components["schemas"]["InventoryItemRead"];
type StockLotDto = components["schemas"]["InventoryStockLotRead"];
type MovementDto = components["schemas"]["InventoryMovementRead"];
type StockLocationDto = components["schemas"]["InventoryStockLocationRead"];
type StockTransferDto = components["schemas"]["InventoryStockTransferRead"];
type PurchaseOrderDto = components["schemas"]["PurchaseOrderRead"];
type DashboardDto = components["schemas"]["InventoryDashboardRead"];
type DepartmentOptionDto = components["schemas"]["InventoryDepartmentOptionRead"];

function n(value: DecimalDto | null | undefined): number {
  return Number(value ?? 0);
}

function nullable(value: string | undefined): string | null | undefined {
  if (value === undefined) return undefined;
  const trimmed = value.trim();
  return trimmed.length > 0 ? trimmed : null;
}

function pageToBackendParams(params?: ListParams) {
  const page = params?.page ?? 1;
  const pageSize = clampBackendPageSize(params?.pageSize ?? 25);
  return {
    q: params?.search || params?.q || undefined,
    skip: (page - 1) * pageSize,
    limit: pageSize,
  };
}

function toPaginated<T>(data: T[], params?: ListParams): Paginated<T> {
  const page = params?.page ?? 1;
  const pageSize = clampBackendPageSize(params?.pageSize ?? 25);
  const exactTotal = (page - 1) * pageSize + data.length;
  return {
    data,
    page,
    pageSize,
    total: data.length === pageSize ? exactTotal + 1 : exactTotal,
  };
}

function toCategory(dto: CategoryDto): InventoryCategory {
  return {
    id: dto.id,
    code: dto.code,
    name: dto.name,
    itemType: dto.item_type ?? undefined,
    description: dto.description ?? undefined,
    isActive: dto.is_active,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
  };
}

function toUnit(dto: UnitDto): InventoryUnit {
  return {
    id: dto.id,
    code: dto.code,
    name: dto.name,
    abbreviation: dto.abbreviation,
    isActive: dto.is_active,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
  };
}

function toVendor(dto: VendorDto): InventoryVendor {
  return {
    id: dto.id,
    code: dto.code,
    name: dto.name,
    contactName: dto.contact_name ?? undefined,
    email: dto.email ?? undefined,
    phone: dto.phone ?? undefined,
    address: dto.address ?? undefined,
    paymentTerms: dto.payment_terms ?? undefined,
    leadTimeDays: dto.lead_time_days,
    qualityRating: dto.quality_rating ?? undefined,
    isActive: dto.is_active,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
  };
}

function toStockLocation(dto: StockLocationDto): InventoryStockLocation {
  return {
    id: dto.id,
    name: dto.name,
    code: dto.code,
    departmentId: dto.department_id ?? undefined,
    departmentName: dto.department?.name,
    careSetting: dto.care_setting,
    locationType: dto.location_type,
    managerStaffId: dto.manager_staff_id ?? undefined,
    managerName: dto.manager_staff?.user?.full_name ?? dto.manager_staff?.title ?? undefined,
    isActive: dto.is_active,
    notes: dto.notes ?? undefined,
    stockValue: n(dto.stock_value),
    availableQuantity: n(dto.available_quantity),
    lowStockCount: dto.low_stock_count ?? 0,
    expiringCount: dto.expiring_count ?? 0,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
  };
}

function toItem(dto: ItemDto): InventoryItem {
  return {
    id: dto.id,
    itemCode: dto.item_code,
    name: dto.name,
    description: dto.description ?? undefined,
    itemType: dto.item_type,
    categoryId: dto.category_id ?? undefined,
    categoryName: dto.category?.name,
    unitId: dto.unit_id ?? undefined,
    unitName: dto.unit?.name,
    unitAbbreviation: dto.unit?.abbreviation,
    preferredVendorId: dto.preferred_vendor_id ?? undefined,
    preferredVendorName: dto.preferred_vendor?.name,
    medicationId: dto.medication_id ?? undefined,
    medicationName: dto.medication?.name,
    sku: dto.sku ?? undefined,
    barcode: dto.barcode ?? undefined,
    manufacturer: dto.manufacturer ?? undefined,
    modelNumber: dto.model_number ?? undefined,
    trackLot: dto.track_lot,
    trackExpiration: dto.track_expiration,
    reusable: dto.reusable,
    chargeable: dto.chargeable,
    billingCode: dto.billing_code ?? undefined,
    lowStockThreshold: n(dto.low_stock_threshold),
    reorderQuantity: n(dto.reorder_quantity),
    standardUnitCost: n(dto.standard_unit_cost),
    metadataJson: dto.metadata_json ?? undefined,
    isActive: dto.is_active,
    currentStock: n(dto.current_stock),
    reservedStock: n(dto.reserved_stock),
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
  };
}

function toStockLot(dto: StockLotDto): InventoryStockLot {
  return {
    id: dto.id,
    itemId: dto.item_id,
    itemName: dto.item?.name ?? "Unknown item",
    itemCode: dto.item?.item_code ?? "-",
    itemType: dto.item?.item_type ?? "supply",
    departmentId: dto.department_id ?? undefined,
    departmentName: dto.department?.name,
    locationId: dto.location_id ?? undefined,
    locationName: dto.location?.name,
    careSetting: dto.care_setting ?? undefined,
    vendorId: dto.vendor_id ?? undefined,
    vendorName: dto.vendor?.name,
    purchaseOrderId: dto.purchase_order_id ?? undefined,
    purchaseOrderLineId: dto.purchase_order_line_id ?? undefined,
    lotNumber: dto.lot_number ?? undefined,
    batchNumber: dto.batch_number ?? undefined,
    serialNumber: dto.serial_number ?? undefined,
    expirationDate: dto.expiration_date ?? undefined,
    receivedDate: dto.received_date,
    quantityOnHand: n(dto.quantity_on_hand),
    quantityReserved: n(dto.quantity_reserved),
    quantityAvailable: n(dto.quantity_available),
    unitCost: n(dto.unit_cost),
    status: dto.status,
    quarantineReason: dto.quarantine_reason ?? undefined,
    notes: dto.notes ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
  };
}

function toMovement(dto: MovementDto): InventoryMovement {
  return {
    id: dto.id,
    itemId: dto.item_id,
    itemName: dto.item?.name ?? "Unknown item",
    stockLotId: dto.stock_lot_id ?? undefined,
    movementType: dto.movement_type,
    quantity: n(dto.quantity),
    unitCost: n(dto.unit_cost),
    departmentId: dto.department_id ?? undefined,
    departmentName: dto.department?.name,
    sourceDepartmentId: dto.source_department_id ?? undefined,
    sourceDepartmentName: dto.source_department?.name,
    destinationDepartmentId: dto.destination_department_id ?? undefined,
    destinationDepartmentName: dto.destination_department?.name,
    sourceLocationId: dto.source_location_id ?? undefined,
    sourceLocationName: dto.source_location?.name,
    destinationLocationId: dto.destination_location_id ?? undefined,
    destinationLocationName: dto.destination_location?.name,
    careSetting: dto.care_setting ?? undefined,
    lotNumber: dto.lot_number ?? undefined,
    batchNumber: dto.batch_number ?? undefined,
    expirationDate: dto.expiration_date ?? undefined,
    referenceType: dto.reference_type ?? undefined,
    referenceId: dto.reference_id ?? undefined,
    billingLineItemId: dto.billing_line_item_id ?? undefined,
    reason: dto.reason ?? undefined,
    notes: dto.notes ?? undefined,
    performedById: dto.performed_by_id ?? undefined,
    performedByName: dto.performed_by?.full_name,
    performedAt: dto.performed_at,
    createdAt: dto.created_at,
  };
}

function toStockTransfer(dto: StockTransferDto): InventoryStockTransfer {
  return {
    id: dto.id,
    transferNumber: dto.transfer_number,
    fromLocationId: dto.from_location_id,
    fromLocationName: dto.from_location?.name ?? "Source location",
    toLocationId: dto.to_location_id,
    toLocationName: dto.to_location?.name ?? "Receiving location",
    itemId: dto.item_id,
    itemName: dto.item?.name ?? "Unknown item",
    itemCode: dto.item?.item_code ?? "-",
    sourceStockLotId: dto.source_stock_lot_id ?? undefined,
    destinationStockLotId: dto.destination_stock_lot_id ?? undefined,
    quantity: n(dto.quantity),
    lotNumber: dto.lot_number ?? undefined,
    batchNumber: dto.batch_number ?? undefined,
    expirationDate: dto.expiration_date ?? undefined,
    reason: dto.reason,
    comments: dto.comments ?? undefined,
    status: dto.status,
    requestedByName: dto.requested_by?.full_name,
    requestedAt: dto.requested_at ?? undefined,
    approvedByName: dto.approved_by?.full_name,
    approvedAt: dto.approved_at ?? undefined,
    rejectedByName: dto.rejected_by?.full_name,
    rejectedAt: dto.rejected_at ?? undefined,
    completedByName: dto.completed_by?.full_name,
    completedAt: dto.completed_at ?? undefined,
    cancelledByName: dto.cancelled_by?.full_name,
    cancelledAt: dto.cancelled_at ?? undefined,
    rejectionReason: dto.rejection_reason ?? undefined,
    cancelReason: dto.cancel_reason ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
  };
}

function toPurchaseOrder(dto: PurchaseOrderDto): PurchaseOrder {
  return {
    id: dto.id,
    poNumber: dto.po_number,
    vendorId: dto.vendor_id,
    vendorName: dto.vendor?.name ?? "Unknown vendor",
    status: dto.status,
    requestedByDepartmentId: dto.requested_by_department_id ?? undefined,
    requestedByDepartmentName: dto.requested_by_department?.name,
    orderedAt: dto.ordered_at ?? undefined,
    expectedAt: dto.expected_at ?? undefined,
    submittedAt: dto.submitted_at ?? undefined,
    approvedAt: dto.approved_at ?? undefined,
    approvedByName: dto.approved_by?.full_name,
    completedAt: dto.completed_at ?? undefined,
    cancelledAt: dto.cancelled_at ?? undefined,
    cancelReason: dto.cancel_reason ?? undefined,
    subtotalAmount: n(dto.subtotal_amount),
    notes: dto.notes ?? undefined,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
    lines: (dto.lines ?? []).map((line) => ({
      id: line.id,
      purchaseOrderId: line.purchase_order_id,
      itemId: line.item_id,
      itemName: line.item?.name ?? line.description,
      description: line.description,
      quantityOrdered: n(line.quantity_ordered),
      quantityReceived: n(line.quantity_received),
      unitCost: n(line.unit_cost),
      lineTotal: n(line.line_total),
      status: line.status,
      createdAt: line.created_at,
      updatedAt: line.updated_at,
    })),
  };
}

function itemPayload(payload: InventoryItemPayload) {
  return {
    item_code: payload.itemCode,
    name: payload.name,
    description: nullable(payload.description),
    item_type: payload.itemType,
    category_id: payload.categoryId ?? null,
    unit_id: payload.unitId ?? null,
    preferred_vendor_id: payload.preferredVendorId ?? null,
    medication_id: payload.medicationId ?? null,
    sku: nullable(payload.sku),
    barcode: nullable(payload.barcode),
    manufacturer: nullable(payload.manufacturer),
    model_number: nullable(payload.modelNumber),
    track_lot: payload.trackLot ?? true,
    track_expiration: payload.trackExpiration ?? false,
    reusable: payload.reusable ?? false,
    chargeable: payload.chargeable ?? false,
    billing_code: nullable(payload.billingCode),
    low_stock_threshold: payload.lowStockThreshold ?? 0,
    reorder_quantity: payload.reorderQuantity ?? 0,
    standard_unit_cost: payload.standardUnitCost ?? 0,
    is_active: payload.isActive ?? true,
  };
}

function vendorPayload(payload: InventoryVendorPayload) {
  return {
    code: payload.code,
    name: payload.name,
    contact_name: nullable(payload.contactName),
    email: nullable(payload.email),
    phone: nullable(payload.phone),
    address: nullable(payload.address),
    payment_terms: nullable(payload.paymentTerms),
    lead_time_days: payload.leadTimeDays ?? 0,
    quality_rating: nullable(payload.qualityRating),
    is_active: payload.isActive ?? true,
  };
}

function receivePayload(payload: InventoryReceivePayload) {
  return {
    item_id: payload.itemId,
    quantity: payload.quantity,
    department_id: payload.departmentId ?? null,
    location_id: payload.locationId ?? null,
    care_setting: payload.careSetting ?? null,
    vendor_id: payload.vendorId ?? null,
    purchase_order_id: payload.purchaseOrderId ?? null,
    purchase_order_line_id: payload.purchaseOrderLineId ?? null,
    lot_number: nullable(payload.lotNumber),
    batch_number: nullable(payload.batchNumber),
    serial_number: nullable(payload.serialNumber),
    expiration_date: payload.expirationDate ?? null,
    received_date: payload.receivedDate ?? null,
    unit_cost: payload.unitCost ?? null,
    notes: nullable(payload.notes),
  };
}

function locationPayload(payload: InventoryStockLocationPayload) {
  return {
    name: payload.name,
    code: payload.code,
    department_id: payload.departmentId ?? null,
    care_setting: payload.careSetting,
    location_type: payload.locationType,
    manager_staff_id: payload.managerStaffId ?? null,
    is_active: payload.isActive ?? true,
    notes: nullable(payload.notes),
  };
}

function stockTransferPayload(payload: InventoryStockTransferPayload) {
  return {
    from_location_id: payload.fromLocationId,
    to_location_id: payload.toLocationId,
    item_id: payload.itemId,
    stock_lot_id: payload.stockLotId ?? null,
    lot_number: nullable(payload.lotNumber),
    batch_number: nullable(payload.batchNumber),
    quantity: payload.quantity,
    reason: payload.reason,
    comments: nullable(payload.comments),
    submit: payload.submit ?? false,
  };
}

function transferDecisionPayload(payload?: InventoryStockTransferDecisionPayload) {
  return {
    reason: nullable(payload?.reason),
    comments: nullable(payload?.comments),
  };
}

function purchaseOrderPayload(payload: PurchaseOrderPayload) {
  return {
    vendor_id: payload.vendorId,
    requested_by_department_id: payload.requestedByDepartmentId ?? null,
    expected_at: payload.expectedAt ?? null,
    notes: nullable(payload.notes),
    lines: payload.lines.map((line) => ({
      item_id: line.itemId,
      description: nullable(line.description),
      quantity_ordered: line.quantityOrdered,
      unit_cost: line.unitCost,
    })),
  };
}

export const inventoryApi = {
  departmentOptions: () =>
    apiGet<DepartmentOptionDto[]>(endpoints.inventory.departmentOptions).then((rows) =>
      rows.map((row) => ({ id: row.id, name: row.name })),
    ),

  dashboard: async (): Promise<InventoryDashboardSummary> => {
    const dto = await apiGet<DashboardDto>(endpoints.inventory.dashboard);
    return {
      totalItems: dto.total_items,
      activeItems: dto.active_items,
      lowStockCount: dto.low_stock_count,
      expiringCount: dto.expiring_count,
      inventoryValue: n(dto.inventory_value),
      reservedStockValue: n(dto.reserved_stock_value),
      openPurchaseOrders: dto.open_purchase_orders,
      pendingApprovals: dto.pending_approvals,
      vendorCount: dto.vendor_count,
      usage30d: n(dto.usage_30d),
      lowStockAlerts: dto.low_stock_alerts.map((item) => ({
        itemId: item.item_id,
        itemCode: item.item_code,
        itemName: item.item_name,
        itemType: item.item_type,
        currentStock: n(item.current_stock),
        reservedStock: n(item.reserved_stock),
        lowStockThreshold: n(item.low_stock_threshold),
        reorderQuantity: n(item.reorder_quantity),
        unit: item.unit ?? undefined,
      })),
      expiringInventory: dto.expiring_inventory.map((item) => ({
        stockLotId: item.stock_lot_id,
        itemId: item.item_id,
        itemName: item.item_name,
        lotNumber: item.lot_number ?? undefined,
        batchNumber: item.batch_number ?? undefined,
        departmentName: item.department_name ?? undefined,
        expirationDate: item.expiration_date,
        quantityAvailable: n(item.quantity_available),
      })),
      valuationByType: dto.valuation_by_type.map((item) => ({
        label: item.label,
        value: n(item.value),
        quantity: n(item.quantity),
      })),
      usageTrends: dto.usage_trends.map((item) => ({ bucket: item.bucket, quantity: n(item.quantity), value: n(item.value) })),
      vendorMetrics: dto.vendor_metrics.map((item) => ({
        vendorId: item.vendor_id,
        vendorName: item.vendor_name,
        purchaseOrders: item.purchase_orders,
        completedOrders: item.completed_orders,
        totalSpend: n(item.total_spend),
        averageLeadTimeDays: item.average_lead_time_days == null ? undefined : n(item.average_lead_time_days),
      })),
      departmentConsumption: dto.department_consumption.map((item) => ({
        departmentId: item.department_id ?? undefined,
        departmentName: item.department_name,
        quantity: n(item.quantity),
        value: n(item.value),
      })),
    };
  },

  categories: async (params?: ListParams & { itemType?: InventoryItemType; isActive?: boolean }) => {
    const data = await apiGet<CategoryDto[]>(endpoints.inventory.categories, {
      params: { ...pageToBackendParams(params), item_type: params?.itemType, is_active: params?.isActive },
    });
    return toPaginated(data.map(toCategory), params);
  },

  units: async (params?: ListParams & { isActive?: boolean }) => {
    const data = await apiGet<UnitDto[]>(endpoints.inventory.units, {
      params: { ...pageToBackendParams(params), is_active: params?.isActive },
    });
    return toPaginated(data.map(toUnit), params);
  },

  vendors: async (params?: InventoryVendorListParams) => {
    const data = await apiGet<VendorDto[]>(endpoints.inventory.vendors, {
      params: { ...pageToBackendParams(params), is_active: params?.isActive },
    });
    return toPaginated(data.map(toVendor), params);
  },
  createVendor: (payload: InventoryVendorPayload) =>
    apiPost<VendorDto, ReturnType<typeof vendorPayload>>(endpoints.inventory.vendors, vendorPayload(payload)).then(toVendor),
  updateVendor: (id: ID, payload: InventoryVendorPayload) =>
    apiPatch<VendorDto, Partial<ReturnType<typeof vendorPayload>>>(endpoints.inventory.vendor(id), vendorPayload(payload)).then(toVendor),

  locations: async (params?: InventoryLocationListParams) => {
    const data = await apiGet<StockLocationDto[]>(endpoints.inventory.locations, {
      params: {
        ...pageToBackendParams(params),
        department_id: params?.departmentId,
        care_setting: params?.careSetting,
        location_type: params?.locationType,
        is_active: params?.isActive,
      },
    });
    return toPaginated(data.map(toStockLocation), params);
  },
  location: (id: ID) => apiGet<StockLocationDto>(endpoints.inventory.location(id)).then(toStockLocation),
  createLocation: (payload: InventoryStockLocationPayload) =>
    apiPost<StockLocationDto, ReturnType<typeof locationPayload>>(endpoints.inventory.locations, locationPayload(payload)).then(toStockLocation),
  updateLocation: (id: ID, payload: InventoryStockLocationPayload) =>
    apiPatch<StockLocationDto, Partial<ReturnType<typeof locationPayload>>>(
      endpoints.inventory.location(id),
      locationPayload(payload),
    ).then(toStockLocation),
  locationStock: async (id: ID, params?: InventoryStockListParams) => {
    const data = await apiGet<StockLotDto[]>(endpoints.inventory.locationStock(id), {
      params: {
        ...pageToBackendParams(params),
        status: params?.status,
        available_only: params?.availableOnly,
      },
    });
    return toPaginated(data.map(toStockLot), params);
  },

  items: async (params?: InventoryItemListParams) => {
    const data = await apiGet<ItemDto[]>(endpoints.inventory.items, {
      params: {
        ...pageToBackendParams(params),
        item_type: params?.itemType,
        category_id: params?.categoryId,
        vendor_id: params?.vendorId,
        medication_id: params?.medicationId,
        is_active: params?.isActive,
        low_stock: params?.lowStock,
      },
    });
    return toPaginated(data.map(toItem), params);
  },
  createItem: (payload: InventoryItemPayload) =>
    apiPost<ItemDto, ReturnType<typeof itemPayload>>(endpoints.inventory.items, itemPayload(payload)).then(toItem),
  getItem: (id: ID) => apiGet<ItemDto>(endpoints.inventory.item(id)).then(toItem),
  updateItem: (id: ID, payload: InventoryItemPayload) =>
    apiPatch<ItemDto, Partial<ReturnType<typeof itemPayload>>>(endpoints.inventory.item(id), itemPayload(payload)).then(toItem),
  deactivateItem: (id: ID) => apiDelete<ItemDto>(endpoints.inventory.item(id)).then(toItem),

  stock: async (params?: InventoryStockListParams) => {
    const data = await apiGet<StockLotDto[]>(endpoints.inventory.stock, {
      params: {
        ...pageToBackendParams(params),
        item_id: params?.itemId,
        department_id: params?.departmentId,
        location_id: params?.locationId,
        care_setting: params?.careSetting,
        status: params?.status,
        expiring_before: params?.expiringBefore,
        available_only: params?.availableOnly,
      },
    });
    return toPaginated(data.map(toStockLot), params);
  },
  stockLot: (id: ID) => apiGet<StockLotDto>(endpoints.inventory.stockLot(id)).then(toStockLot),

  movements: async (params?: InventoryMovementListParams) => {
    const data = await apiGet<MovementDto[]>(endpoints.inventory.movements, {
      params: {
        ...pageToBackendParams(params),
        item_id: params?.itemId,
        stock_lot_id: params?.stockLotId,
        department_id: params?.departmentId,
        location_id: params?.locationId,
        movement_type: params?.movementType,
        reference_type: params?.referenceType,
        reference_id: params?.referenceId,
      },
    });
    return toPaginated(data.map(toMovement), params);
  },

  receive: (payload: InventoryReceivePayload) =>
    apiPost<StockLotDto, ReturnType<typeof receivePayload>>(endpoints.inventory.receive, receivePayload(payload)).then(toStockLot),
  transfer: (payload: InventoryTransferPayload) =>
    apiPost<StockLotDto, { stock_lot_id: ID; quantity: number; destination_department_id: ID; notes?: string | null }>(
      endpoints.inventory.transfer,
      {
        stock_lot_id: payload.stockLotId,
        quantity: payload.quantity,
        destination_department_id: payload.destinationDepartmentId,
        notes: nullable(payload.notes),
      },
    ).then(toStockLot),
  allocate: (payload: InventoryAllocatePayload) =>
    apiPost<StockLotDto, { stock_lot_id: ID; quantity: number; department_id: ID; notes?: string | null }>(
      endpoints.inventory.allocate,
      {
        stock_lot_id: payload.stockLotId,
        quantity: payload.quantity,
        department_id: payload.departmentId,
        notes: nullable(payload.notes),
      },
    ).then(toStockLot),
  consume: (payload: InventoryConsumePayload) =>
    apiPost<MovementDto[], unknown>(endpoints.inventory.consume, {
      item_id: payload.itemId,
      quantity: payload.quantity,
      department_id: payload.departmentId ?? null,
      location_id: payload.locationId ?? null,
      stock_lot_id: payload.stockLotId ?? null,
      movement_type: payload.movementType ?? "consume",
      reference_type: nullable(payload.referenceType),
      reference_id: nullable(payload.referenceId),
      billing_line_item_id: payload.billingLineItemId ?? null,
      reason: nullable(payload.reason),
      notes: nullable(payload.notes),
    }).then((rows) => rows.map(toMovement)),
  returnStock: (payload: InventoryReturnPayload) =>
    apiPost<StockLotDto, unknown>(endpoints.inventory.returnStock, {
      item_id: payload.itemId,
      quantity: payload.quantity,
      department_id: payload.departmentId ?? null,
      location_id: payload.locationId ?? null,
      stock_lot_id: payload.stockLotId ?? null,
      lot_number: nullable(payload.lotNumber),
      batch_number: nullable(payload.batchNumber),
      expiration_date: payload.expirationDate ?? null,
      reason: nullable(payload.reason),
      notes: nullable(payload.notes),
    }).then(toStockLot),
  adjust: (payload: InventoryAdjustPayload) =>
    apiPost<StockLotDto, { stock_lot_id: ID; quantity_delta: number; reason: string; notes?: string | null }>(
      endpoints.inventory.adjust,
      {
        stock_lot_id: payload.stockLotId,
        quantity_delta: payload.quantityDelta,
        reason: payload.reason,
        notes: nullable(payload.notes),
      },
    ).then(toStockLot),
  quarantineExpired: (before?: string) =>
    apiPost<StockLotDto[], { before?: string | null; reason: string }>(endpoints.inventory.quarantineExpired, {
      before: before ?? null,
      reason: "Expired stock quarantine",
    }).then((rows) => rows.map(toStockLot)),

  transfers: async (params?: InventoryTransferListParams) => {
    const data = await apiGet<StockTransferDto[]>(endpoints.inventory.transfers, {
      params: {
        ...pageToBackendParams(params),
        status: params?.status,
        item_id: params?.itemId,
        from_location_id: params?.fromLocationId,
        to_location_id: params?.toLocationId,
      },
    });
    return toPaginated(data.map(toStockTransfer), params);
  },
  transferDetail: (id: ID) => apiGet<StockTransferDto>(endpoints.inventory.transferDetail(id)).then(toStockTransfer),
  createTransfer: (payload: InventoryStockTransferPayload) =>
    apiPost<StockTransferDto, ReturnType<typeof stockTransferPayload>>(
      endpoints.inventory.transfers,
      stockTransferPayload(payload),
    ).then(toStockTransfer),
  requestTransfer: (id: ID) => apiPost<StockTransferDto>(endpoints.inventory.requestTransfer(id)).then(toStockTransfer),
  approveTransfer: (id: ID) => apiPost<StockTransferDto>(endpoints.inventory.approveTransfer(id)).then(toStockTransfer),
  rejectTransfer: (id: ID, payload?: InventoryStockTransferDecisionPayload) =>
    apiPost<StockTransferDto, ReturnType<typeof transferDecisionPayload>>(
      endpoints.inventory.rejectTransfer(id),
      transferDecisionPayload(payload),
    ).then(toStockTransfer),
  dispatchTransfer: (id: ID) => apiPost<StockTransferDto>(endpoints.inventory.dispatchTransfer(id)).then(toStockTransfer),
  completeTransfer: (id: ID) => apiPost<StockTransferDto>(endpoints.inventory.completeTransfer(id)).then(toStockTransfer),
  cancelTransfer: (id: ID, payload?: InventoryStockTransferDecisionPayload) =>
    apiPost<StockTransferDto, ReturnType<typeof transferDecisionPayload>>(
      endpoints.inventory.cancelTransfer(id),
      transferDecisionPayload(payload),
    ).then(toStockTransfer),

  purchaseOrders: async (params?: InventoryPurchaseOrderListParams) => {
    const data = await apiGet<PurchaseOrderDto[]>(endpoints.inventory.purchaseOrders, {
      params: { ...pageToBackendParams(params), vendor_id: params?.vendorId, status: params?.status },
    });
    return toPaginated(data.map(toPurchaseOrder), params);
  },
  purchaseOrder: (id: ID) => apiGet<PurchaseOrderDto>(endpoints.inventory.purchaseOrder(id)).then(toPurchaseOrder),
  createPurchaseOrder: (payload: PurchaseOrderPayload) =>
    apiPost<PurchaseOrderDto, ReturnType<typeof purchaseOrderPayload>>(
      endpoints.inventory.purchaseOrders,
      purchaseOrderPayload(payload),
    ).then(toPurchaseOrder),
  updatePurchaseOrder: (id: ID, payload: PurchaseOrderPayload) =>
    apiPatch<PurchaseOrderDto, Partial<ReturnType<typeof purchaseOrderPayload>>>(
      endpoints.inventory.purchaseOrder(id),
      purchaseOrderPayload(payload),
    ).then(toPurchaseOrder),
  submitPurchaseOrder: (id: ID) => apiPost<PurchaseOrderDto>(endpoints.inventory.submitPurchaseOrder(id)).then(toPurchaseOrder),
  approvePurchaseOrder: (id: ID) => apiPost<PurchaseOrderDto>(endpoints.inventory.approvePurchaseOrder(id)).then(toPurchaseOrder),
  receivePurchaseOrder: (id: ID, payload: PurchaseOrderReceivePayload) =>
    apiPost<PurchaseOrderDto, unknown>(endpoints.inventory.receivePurchaseOrder(id), {
      received_at: payload.receivedAt ?? null,
      lines: payload.lines.map((line) => ({
        line_id: line.lineId,
        quantity_received: line.quantityReceived,
        department_id: line.departmentId ?? null,
        location_id: line.locationId ?? null,
        lot_number: nullable(line.lotNumber),
        batch_number: nullable(line.batchNumber),
        serial_number: nullable(line.serialNumber),
        expiration_date: line.expirationDate ?? null,
        unit_cost: line.unitCost ?? null,
        notes: nullable(line.notes),
      })),
    }).then(toPurchaseOrder),
  cancelPurchaseOrder: (id: ID, reason: string) =>
    apiPost<PurchaseOrderDto, { reason: string }>(endpoints.inventory.cancelPurchaseOrder(id), { reason }).then(toPurchaseOrder),
};
