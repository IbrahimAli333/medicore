import { AlertTriangle, Archive, Boxes, CheckCircle2, Clock3, PackageCheck, Truck, XCircle } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import {
  type InventoryItemType,
  type InventoryLocationType,
  type InventoryMovementType,
  type InventoryStockStatus,
  type InventoryTransferStatus,
  type PurchaseOrderStatus,
} from "@/types/inventory";

export const ITEM_TYPE_LABELS: Record<InventoryItemType, string> = {
  medication: "Medication",
  consumable: "Consumable",
  equipment: "Equipment",
  supply: "Supply",
};

export const STOCK_STATUS_LABELS: Record<InventoryStockStatus, string> = {
  available: "Available",
  quarantined: "Quarantined",
  expired: "Expired",
  depleted: "Depleted",
};

export const PURCHASE_STATUS_LABELS: Record<PurchaseOrderStatus, string> = {
  draft: "Draft",
  submitted: "Submitted",
  approved: "Approved",
  partially_received: "Partially received",
  completed: "Completed",
  cancelled: "Cancelled",
};

export const LOCATION_TYPE_LABELS: Record<InventoryLocationType, string> = {
  central_warehouse: "Central warehouse",
  pharmacy: "Pharmacy",
  department_depot: "Department depot",
  operating_room: "Operating room",
  ward_stock: "Ward stock",
  emergency_stock: "Emergency stock",
  lab_stock: "Lab stock",
  radiology_stock: "Radiology stock",
};

export const TRANSFER_STATUS_LABELS: Record<InventoryTransferStatus, string> = {
  draft: "Draft",
  requested: "Requested",
  approved: "Approved",
  in_transit: "In transit",
  completed: "Completed",
  rejected: "Rejected",
  cancelled: "Cancelled",
};

const STOCK_VARIANT: Record<InventoryStockStatus, "success" | "warning" | "destructive" | "muted"> = {
  available: "success",
  quarantined: "warning",
  expired: "destructive",
  depleted: "muted",
};

const PURCHASE_VARIANT: Record<PurchaseOrderStatus, "default" | "warning" | "success" | "destructive" | "muted"> = {
  draft: "muted",
  submitted: "warning",
  approved: "default",
  partially_received: "warning",
  completed: "success",
  cancelled: "destructive",
};

const TRANSFER_VARIANT: Record<InventoryTransferStatus, "default" | "warning" | "success" | "destructive" | "muted"> = {
  draft: "muted",
  requested: "warning",
  approved: "default",
  in_transit: "warning",
  completed: "success",
  rejected: "destructive",
  cancelled: "muted",
};

export function InventoryItemTypeBadge({ type }: { type: InventoryItemType }) {
  return (
    <Badge variant={type === "equipment" ? "secondary" : type === "medication" ? "default" : "outline"}>
      <Boxes className="h-3 w-3" />
      {ITEM_TYPE_LABELS[type]}
    </Badge>
  );
}

export function StockStatusBadge({ status }: { status: InventoryStockStatus }) {
  const Icon = status === "available" ? CheckCircle2 : status === "depleted" ? Archive : AlertTriangle;
  return (
    <Badge variant={STOCK_VARIANT[status]}>
      <Icon className="h-3 w-3" />
      {STOCK_STATUS_LABELS[status]}
    </Badge>
  );
}

export function PurchaseOrderStatusBadge({ status }: { status: PurchaseOrderStatus }) {
  const Icon =
    status === "completed"
      ? CheckCircle2
      : status === "cancelled"
      ? XCircle
      : status === "approved" || status === "partially_received"
      ? Truck
      : Clock3;
  return (
    <Badge variant={PURCHASE_VARIANT[status]}>
      <Icon className="h-3 w-3" />
      {PURCHASE_STATUS_LABELS[status]}
    </Badge>
  );
}

export function LocationTypeBadge({ type }: { type: InventoryLocationType }) {
  return (
    <Badge variant={type.includes("central") ? "default" : "outline"}>
      <Boxes className="h-3 w-3" />
      {LOCATION_TYPE_LABELS[type]}
    </Badge>
  );
}

export function TransferStatusBadge({ status }: { status: InventoryTransferStatus }) {
  const Icon =
    status === "completed"
      ? CheckCircle2
      : status === "rejected" || status === "cancelled"
      ? XCircle
      : status === "in_transit"
      ? Truck
      : Clock3;
  return (
    <Badge variant={TRANSFER_VARIANT[status]}>
      <Icon className="h-3 w-3" />
      {TRANSFER_STATUS_LABELS[status]}
    </Badge>
  );
}

export function MovementTypeBadge({ type }: { type: InventoryMovementType }) {
  const label = type
    .split("_")
    .map((part) => part[0]?.toUpperCase() + part.slice(1))
    .join(" ");
  const variant = type.includes("consume") || type.includes("usage") || type.includes("dispense") ? "warning" : "muted";
  return (
    <Badge variant={variant}>
      <PackageCheck className="h-3 w-3" />
      {label}
    </Badge>
  );
}
