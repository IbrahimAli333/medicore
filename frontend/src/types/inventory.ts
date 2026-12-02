import { type ID, type ISODateString } from "./common";

export type CareSetting =
  | "ambulator"
  | "stasionar"
  | "emergency"
  | "operating_room"
  | "icu"
  | "ward"
  | "pharmacy"
  | "laboratory"
  | "radiology"
  | "dentistry"
  | "traumatology"
  | "cardiology"
  | "billing"
  | "administration";

export type InventoryItemType = "medication" | "consumable" | "equipment" | "supply";
export type InventoryStockStatus = "available" | "quarantined" | "expired" | "depleted";
export type InventoryLocationType =
  | "central_warehouse"
  | "pharmacy"
  | "department_depot"
  | "operating_room"
  | "ward_stock"
  | "emergency_stock"
  | "lab_stock"
  | "radiology_stock";
export type InventoryTransferStatus =
  | "draft"
  | "requested"
  | "approved"
  | "in_transit"
  | "completed"
  | "rejected"
  | "cancelled";
export type InventoryMovementType =
  | "receive"
  | "transfer"
  | "allocate"
  | "consume"
  | "return"
  | "adjust"
  | "quarantine_expired"
  | "pharmacy_dispense"
  | "laboratory_usage"
  | "imaging_usage";
export type PurchaseOrderStatus =
  | "draft"
  | "submitted"
  | "approved"
  | "partially_received"
  | "completed"
  | "cancelled";

export interface InventoryCategory {
  id: ID;
  code: string;
  name: string;
  itemType?: InventoryItemType;
  description?: string;
  isActive: boolean;
  createdAt: ISODateString;
  updatedAt: ISODateString;
}

export interface InventoryUnit {
  id: ID;
  code: string;
  name: string;
  abbreviation: string;
  isActive: boolean;
  createdAt: ISODateString;
  updatedAt: ISODateString;
}

export interface InventoryVendor {
  id: ID;
  code: string;
  name: string;
  contactName?: string;
  email?: string;
  phone?: string;
  address?: string;
  paymentTerms?: string;
  leadTimeDays: number;
  qualityRating?: string;
  isActive: boolean;
  createdAt: ISODateString;
  updatedAt: ISODateString;
}

export interface InventoryDepartmentOption {
  id: ID;
  name: string;
}

export interface InventoryStockLocation {
  id: ID;
  name: string;
  code: string;
  departmentId?: ID;
  departmentName?: string;
  careSetting: CareSetting;
  locationType: InventoryLocationType;
  managerStaffId?: ID;
  managerName?: string;
  isActive: boolean;
  notes?: string;
  stockValue: number;
  availableQuantity: number;
  lowStockCount: number;
  expiringCount: number;
  createdAt: ISODateString;
  updatedAt: ISODateString;
}

export interface InventoryStockLocationPayload {
  name: string;
  code: string;
  departmentId?: ID;
  careSetting: CareSetting;
  locationType: InventoryLocationType;
  managerStaffId?: ID;
  isActive?: boolean;
  notes?: string;
}

export interface InventoryItem {
  id: ID;
  itemCode: string;
  name: string;
  description?: string;
  itemType: InventoryItemType;
  categoryId?: ID;
  categoryName?: string;
  unitId?: ID;
  unitName?: string;
  unitAbbreviation?: string;
  preferredVendorId?: ID;
  preferredVendorName?: string;
  medicationId?: ID;
  medicationName?: string;
  sku?: string;
  barcode?: string;
  manufacturer?: string;
  modelNumber?: string;
  trackLot: boolean;
  trackExpiration: boolean;
  reusable: boolean;
  chargeable: boolean;
  billingCode?: string;
  lowStockThreshold: number;
  reorderQuantity: number;
  standardUnitCost: number;
  metadataJson?: Record<string, unknown>;
  isActive: boolean;
  currentStock: number;
  reservedStock: number;
  createdAt: ISODateString;
  updatedAt: ISODateString;
}

export interface InventoryStockLot {
  id: ID;
  itemId: ID;
  itemName: string;
  itemCode: string;
  itemType: InventoryItemType;
  departmentId?: ID;
  departmentName?: string;
  locationId?: ID;
  locationName?: string;
  careSetting?: CareSetting;
  vendorId?: ID;
  vendorName?: string;
  purchaseOrderId?: ID;
  purchaseOrderLineId?: ID;
  lotNumber?: string;
  batchNumber?: string;
  serialNumber?: string;
  expirationDate?: ISODateString;
  receivedDate: ISODateString;
  quantityOnHand: number;
  quantityReserved: number;
  quantityAvailable: number;
  unitCost: number;
  status: InventoryStockStatus;
  quarantineReason?: string;
  notes?: string;
  createdAt: ISODateString;
  updatedAt: ISODateString;
}

export interface InventoryMovement {
  id: ID;
  itemId: ID;
  itemName: string;
  stockLotId?: ID;
  movementType: InventoryMovementType;
  quantity: number;
  unitCost: number;
  departmentId?: ID;
  departmentName?: string;
  sourceDepartmentId?: ID;
  sourceDepartmentName?: string;
  destinationDepartmentId?: ID;
  destinationDepartmentName?: string;
  sourceLocationId?: ID;
  sourceLocationName?: string;
  destinationLocationId?: ID;
  destinationLocationName?: string;
  careSetting?: CareSetting;
  lotNumber?: string;
  batchNumber?: string;
  expirationDate?: ISODateString;
  referenceType?: string;
  referenceId?: string;
  billingLineItemId?: ID;
  reason?: string;
  notes?: string;
  performedById?: ID;
  performedByName?: string;
  performedAt: ISODateString;
  createdAt: ISODateString;
}

export interface InventoryReceivePayload {
  itemId: ID;
  quantity: number;
  departmentId?: ID;
  locationId?: ID;
  careSetting?: CareSetting;
  vendorId?: ID;
  purchaseOrderId?: ID;
  purchaseOrderLineId?: ID;
  lotNumber?: string;
  batchNumber?: string;
  serialNumber?: string;
  expirationDate?: ISODateString;
  receivedDate?: ISODateString;
  unitCost?: number;
  notes?: string;
}

export interface InventoryTransferPayload {
  stockLotId: ID;
  quantity: number;
  destinationDepartmentId: ID;
  notes?: string;
}

export interface InventoryAllocatePayload {
  stockLotId: ID;
  quantity: number;
  departmentId: ID;
  notes?: string;
}

export interface InventoryConsumePayload {
  itemId: ID;
  quantity: number;
  departmentId?: ID;
  locationId?: ID;
  stockLotId?: ID;
  movementType?: InventoryMovementType;
  referenceType?: string;
  referenceId?: string;
  billingLineItemId?: ID;
  reason?: string;
  notes?: string;
}

export interface InventoryReturnPayload {
  itemId: ID;
  quantity: number;
  departmentId?: ID;
  locationId?: ID;
  stockLotId?: ID;
  lotNumber?: string;
  batchNumber?: string;
  expirationDate?: ISODateString;
  reason?: string;
  notes?: string;
}

export interface InventoryAdjustPayload {
  stockLotId: ID;
  quantityDelta: number;
  reason: string;
  notes?: string;
}

export interface InventoryStockTransfer {
  id: ID;
  transferNumber: string;
  fromLocationId: ID;
  fromLocationName: string;
  toLocationId: ID;
  toLocationName: string;
  itemId: ID;
  itemName: string;
  itemCode: string;
  sourceStockLotId?: ID;
  destinationStockLotId?: ID;
  quantity: number;
  lotNumber?: string;
  batchNumber?: string;
  expirationDate?: ISODateString;
  reason: string;
  comments?: string;
  status: InventoryTransferStatus;
  requestedByName?: string;
  requestedAt?: ISODateString;
  approvedByName?: string;
  approvedAt?: ISODateString;
  rejectedByName?: string;
  rejectedAt?: ISODateString;
  completedByName?: string;
  completedAt?: ISODateString;
  cancelledByName?: string;
  cancelledAt?: ISODateString;
  rejectionReason?: string;
  cancelReason?: string;
  createdAt: ISODateString;
  updatedAt: ISODateString;
}

export interface InventoryStockTransferPayload {
  fromLocationId: ID;
  toLocationId: ID;
  itemId: ID;
  stockLotId?: ID;
  lotNumber?: string;
  batchNumber?: string;
  quantity: number;
  reason: string;
  comments?: string;
  submit?: boolean;
}

export interface InventoryStockTransferDecisionPayload {
  reason?: string;
  comments?: string;
}

export interface InventoryItemPayload {
  itemCode: string;
  name: string;
  description?: string;
  itemType: InventoryItemType;
  categoryId?: ID;
  unitId?: ID;
  preferredVendorId?: ID;
  medicationId?: ID;
  sku?: string;
  barcode?: string;
  manufacturer?: string;
  modelNumber?: string;
  trackLot?: boolean;
  trackExpiration?: boolean;
  reusable?: boolean;
  chargeable?: boolean;
  billingCode?: string;
  lowStockThreshold?: number;
  reorderQuantity?: number;
  standardUnitCost?: number;
  isActive?: boolean;
}

export interface InventoryVendorPayload {
  code: string;
  name: string;
  contactName?: string;
  email?: string;
  phone?: string;
  address?: string;
  paymentTerms?: string;
  leadTimeDays?: number;
  qualityRating?: string;
  isActive?: boolean;
}

export interface PurchaseOrderLine {
  id: ID;
  purchaseOrderId: ID;
  itemId: ID;
  itemName: string;
  description: string;
  quantityOrdered: number;
  quantityReceived: number;
  unitCost: number;
  lineTotal: number;
  status: string;
  createdAt: ISODateString;
  updatedAt: ISODateString;
}

export interface PurchaseOrder {
  id: ID;
  poNumber: string;
  vendorId: ID;
  vendorName: string;
  status: PurchaseOrderStatus;
  requestedByDepartmentId?: ID;
  requestedByDepartmentName?: string;
  orderedAt?: ISODateString;
  expectedAt?: ISODateString;
  submittedAt?: ISODateString;
  approvedAt?: ISODateString;
  approvedByName?: string;
  completedAt?: ISODateString;
  cancelledAt?: ISODateString;
  cancelReason?: string;
  subtotalAmount: number;
  notes?: string;
  createdAt: ISODateString;
  updatedAt: ISODateString;
  lines: PurchaseOrderLine[];
}

export interface PurchaseOrderPayload {
  vendorId: ID;
  requestedByDepartmentId?: ID;
  expectedAt?: ISODateString;
  notes?: string;
  lines: Array<{
    itemId: ID;
    description?: string;
    quantityOrdered: number;
    unitCost: number;
  }>;
}

export interface PurchaseOrderReceivePayload {
  receivedAt?: ISODateString;
  lines: Array<{
    lineId: ID;
    quantityReceived: number;
    departmentId?: ID;
    locationId?: ID;
    lotNumber?: string;
    batchNumber?: string;
    serialNumber?: string;
    expirationDate?: ISODateString;
    unitCost?: number;
    notes?: string;
  }>;
}

export interface LowStockAlert {
  itemId: ID;
  itemCode: string;
  itemName: string;
  itemType: InventoryItemType;
  locationId?: ID;
  locationName?: string;
  departmentName?: string;
  currentStock: number;
  reservedStock: number;
  lowStockThreshold: number;
  reorderQuantity: number;
  unit?: string;
}

export interface ExpiringInventoryAlert {
  stockLotId: ID;
  itemId: ID;
  itemName: string;
  lotNumber?: string;
  batchNumber?: string;
  departmentName?: string;
  expirationDate: ISODateString;
  quantityAvailable: number;
}

export interface InventoryDashboardSummary {
  totalItems: number;
  activeItems: number;
  lowStockCount: number;
  expiringCount: number;
  inventoryValue: number;
  reservedStockValue: number;
  openPurchaseOrders: number;
  pendingApprovals: number;
  vendorCount: number;
  usage30d: number;
  lowStockAlerts: LowStockAlert[];
  expiringInventory: ExpiringInventoryAlert[];
  valuationByType: Array<{ label: string; value: number; quantity: number }>;
  usageTrends: Array<{ bucket: ISODateString; quantity: number; value: number }>;
  vendorMetrics: Array<{
    vendorId: ID;
    vendorName: string;
    purchaseOrders: number;
    completedOrders: number;
    totalSpend: number;
    averageLeadTimeDays?: number;
  }>;
  departmentConsumption: Array<{
    departmentId?: ID;
    departmentName: string;
    quantity: number;
    value: number;
  }>;
}
