"use client";

import * as React from "react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import {
  type InventoryAdjustPayload,
  type InventoryConsumePayload,
  type InventoryDepartmentOption,
  type InventoryItem,
  type InventoryReceivePayload,
  type InventoryStockLot,
  type InventoryTransferPayload,
  type InventoryVendor,
} from "@/types/inventory";

type DepartmentOption = InventoryDepartmentOption & { isDeleted?: boolean; isActive?: boolean };

function departmentOptions(departments: DepartmentOption[]) {
  return departments.filter((department) => !department.isDeleted && department.isActive !== false);
}

export function ReceiveInventoryDialog({
  open,
  onOpenChange,
  onConfirm,
  loading,
  items,
  vendors,
  departments,
  itemId,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: (payload: InventoryReceivePayload) => void | Promise<void>;
  loading?: boolean;
  items: InventoryItem[];
  vendors: InventoryVendor[];
  departments: DepartmentOption[];
  itemId?: string;
}) {
  const [payload, setPayload] = React.useState<InventoryReceivePayload>({ itemId: itemId ?? "", quantity: 1 });

  React.useEffect(() => {
    if (open) setPayload({ itemId: itemId ?? "", quantity: 1 });
  }, [itemId, open]);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader><DialogTitle>Receive inventory</DialogTitle></DialogHeader>
        <div className="grid gap-3 md:grid-cols-2">
          <div className="space-y-1.5 md:col-span-2">
            <Label>Item</Label>
            <Select value={payload.itemId} onValueChange={(value) => setPayload((p) => ({ ...p, itemId: value }))} disabled={Boolean(itemId)}>
              <SelectTrigger><SelectValue placeholder="Select item" /></SelectTrigger>
              <SelectContent>
                {items.map((item) => <SelectItem key={item.id} value={item.id}>{item.name} · {item.itemCode}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>Quantity</Label>
            <Input type="number" min={0.01} step="0.01" value={payload.quantity} onChange={(event) => setPayload((p) => ({ ...p, quantity: Number(event.target.value) }))} />
          </div>
          <div className="space-y-1.5">
            <Label>Unit cost</Label>
            <Input type="number" min={0} step="0.01" value={payload.unitCost ?? 0} onChange={(event) => setPayload((p) => ({ ...p, unitCost: Number(event.target.value) }))} />
          </div>
          <div className="space-y-1.5">
            <Label>Vendor</Label>
            <Select value={payload.vendorId ?? "none"} onValueChange={(value) => setPayload((p) => ({ ...p, vendorId: value === "none" ? undefined : value }))}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="none">No vendor</SelectItem>
                {vendors.map((vendor) => <SelectItem key={vendor.id} value={vendor.id}>{vendor.name}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>Department</Label>
            <Select value={payload.departmentId ?? "none"} onValueChange={(value) => setPayload((p) => ({ ...p, departmentId: value === "none" ? undefined : value }))}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="none">Central stock</SelectItem>
                {departmentOptions(departments).map((department) => <SelectItem key={department.id} value={department.id}>{department.name}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>Lot</Label>
            <Input value={payload.lotNumber ?? ""} onChange={(event) => setPayload((p) => ({ ...p, lotNumber: event.target.value }))} />
          </div>
          <div className="space-y-1.5">
            <Label>Batch</Label>
            <Input value={payload.batchNumber ?? ""} onChange={(event) => setPayload((p) => ({ ...p, batchNumber: event.target.value }))} />
          </div>
          <div className="space-y-1.5">
            <Label>Expiration</Label>
            <Input type="date" value={payload.expirationDate ?? ""} onChange={(event) => setPayload((p) => ({ ...p, expirationDate: event.target.value }))} />
          </div>
          <div className="space-y-1.5">
            <Label>Received</Label>
            <Input type="date" value={payload.receivedDate ?? ""} onChange={(event) => setPayload((p) => ({ ...p, receivedDate: event.target.value }))} />
          </div>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button disabled={!payload.itemId || payload.quantity <= 0 || loading} onClick={() => onConfirm(payload)}>Receive</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function AdjustStockDialog({
  open,
  onOpenChange,
  onConfirm,
  loading,
  stockLot,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: (payload: InventoryAdjustPayload) => void | Promise<void>;
  loading?: boolean;
  stockLot?: InventoryStockLot | null;
}) {
  const [quantityDelta, setQuantityDelta] = React.useState(0);
  const [reason, setReason] = React.useState("");
  React.useEffect(() => {
    if (open) {
      setQuantityDelta(0);
      setReason("");
    }
  }, [open]);
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader><DialogTitle>Adjust stock</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <p className="text-sm text-muted-foreground">{stockLot?.itemName ?? "Selected lot"} · available {stockLot?.quantityAvailable ?? 0}</p>
          <Label>Quantity delta</Label>
          <Input type="number" step="0.01" value={quantityDelta} onChange={(event) => setQuantityDelta(Number(event.target.value))} />
          <Label>Reason</Label>
          <Textarea value={reason} onChange={(event) => setReason(event.target.value)} />
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button disabled={!stockLot || quantityDelta === 0 || !reason.trim() || loading} onClick={() => stockLot && onConfirm({ stockLotId: stockLot.id, quantityDelta, reason })}>
            Adjust
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function TransferStockDialog({
  open,
  onOpenChange,
  onConfirm,
  loading,
  stockLot,
  departments,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: (payload: InventoryTransferPayload) => void | Promise<void>;
  loading?: boolean;
  stockLot?: InventoryStockLot | null;
  departments: DepartmentOption[];
}) {
  const [quantity, setQuantity] = React.useState(1);
  const [departmentId, setDepartmentId] = React.useState("");
  const [notes, setNotes] = React.useState("");
  React.useEffect(() => {
    if (open) {
      setQuantity(1);
      setDepartmentId("");
      setNotes("");
    }
  }, [open]);
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader><DialogTitle>Transfer stock</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <p className="text-sm text-muted-foreground">{stockLot?.itemName ?? "Selected lot"} · available {stockLot?.quantityAvailable ?? 0}</p>
          <Label>Quantity</Label>
          <Input type="number" min={0.01} step="0.01" value={quantity} onChange={(event) => setQuantity(Number(event.target.value))} />
          <Label>Destination</Label>
          <Select value={departmentId} onValueChange={setDepartmentId}>
            <SelectTrigger><SelectValue placeholder="Select department" /></SelectTrigger>
            <SelectContent>
              {departmentOptions(departments).map((department) => <SelectItem key={department.id} value={department.id}>{department.name}</SelectItem>)}
            </SelectContent>
          </Select>
          <Label>Notes</Label>
          <Textarea value={notes} onChange={(event) => setNotes(event.target.value)} />
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button disabled={!stockLot || !departmentId || quantity <= 0 || loading} onClick={() => stockLot && onConfirm({ stockLotId: stockLot.id, quantity, destinationDepartmentId: departmentId, notes })}>
            Transfer
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function ConsumeStockDialog({
  open,
  onOpenChange,
  onConfirm,
  loading,
  stockLot,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: (payload: InventoryConsumePayload) => void | Promise<void>;
  loading?: boolean;
  stockLot?: InventoryStockLot | null;
}) {
  const [quantity, setQuantity] = React.useState(1);
  const [referenceType, setReferenceType] = React.useState("department_usage");
  const [referenceId, setReferenceId] = React.useState("");
  const [reason, setReason] = React.useState("");
  React.useEffect(() => {
    if (open) {
      setQuantity(1);
      setReferenceType("department_usage");
      setReferenceId("");
      setReason("");
    }
  }, [open]);
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader><DialogTitle>Consume inventory</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <p className="text-sm text-muted-foreground">{stockLot?.itemName ?? "Selected lot"} · available {stockLot?.quantityAvailable ?? 0}</p>
          <Label>Quantity</Label>
          <Input type="number" min={0.01} step="0.01" value={quantity} onChange={(event) => setQuantity(Number(event.target.value))} />
          <Label>Reference type</Label>
          <Select value={referenceType} onValueChange={setReferenceType}>
            <SelectTrigger><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value="department_usage">Department usage</SelectItem>
              <SelectItem value="laboratory_order">Laboratory order</SelectItem>
              <SelectItem value="imaging_order">Imaging order</SelectItem>
              <SelectItem value="billing_line_item">Billing line item</SelectItem>
            </SelectContent>
          </Select>
          <Label>Reference ID</Label>
          <Input value={referenceId} onChange={(event) => setReferenceId(event.target.value)} />
          <Label>Reason</Label>
          <Textarea value={reason} onChange={(event) => setReason(event.target.value)} />
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button
            disabled={!stockLot || quantity <= 0 || loading}
            onClick={() =>
              stockLot &&
              onConfirm({
                itemId: stockLot.itemId,
                stockLotId: stockLot.id,
                departmentId: stockLot.departmentId,
                quantity,
                referenceType,
                referenceId,
                reason,
              })
            }
          >
            Consume
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
