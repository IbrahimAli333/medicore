"use client";

import * as React from "react";

import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import {
  type InventoryCategory,
  type InventoryItemPayload,
  type InventoryItemType,
  type InventoryUnit,
  type InventoryVendor,
} from "@/types/inventory";

const TYPES: InventoryItemType[] = ["medication", "consumable", "equipment", "supply"];

interface InventoryItemDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: (payload: InventoryItemPayload) => void | Promise<void>;
  loading?: boolean;
  categories: InventoryCategory[];
  units: InventoryUnit[];
  vendors: InventoryVendor[];
}

export function InventoryItemDialog({
  open,
  onOpenChange,
  onConfirm,
  loading,
  categories,
  units,
  vendors,
}: InventoryItemDialogProps) {
  const [payload, setPayload] = React.useState<InventoryItemPayload>({
    itemCode: "",
    name: "",
    itemType: "supply",
    trackLot: true,
    trackExpiration: false,
    lowStockThreshold: 0,
    reorderQuantity: 0,
    standardUnitCost: 0,
  });

  React.useEffect(() => {
    if (!open) {
      setPayload({
        itemCode: "",
        name: "",
        itemType: "supply",
        trackLot: true,
        trackExpiration: false,
        lowStockThreshold: 0,
        reorderQuantity: 0,
        standardUnitCost: 0,
      });
    }
  }, [open]);

  const valid = payload.itemCode.trim() && payload.name.trim();

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-3xl">
        <DialogHeader>
          <DialogTitle>New inventory item</DialogTitle>
        </DialogHeader>
        <div className="grid gap-3 md:grid-cols-2">
          <div className="space-y-1.5">
            <Label>Item code</Label>
            <Input value={payload.itemCode} onChange={(event) => setPayload((p) => ({ ...p, itemCode: event.target.value }))} />
          </div>
          <div className="space-y-1.5">
            <Label>Name</Label>
            <Input value={payload.name} onChange={(event) => setPayload((p) => ({ ...p, name: event.target.value }))} />
          </div>
          <div className="space-y-1.5">
            <Label>Type</Label>
            <Select value={payload.itemType} onValueChange={(value) => setPayload((p) => ({ ...p, itemType: value as InventoryItemType }))}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                {TYPES.map((type) => <SelectItem key={type} value={type}>{type}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>Category</Label>
            <Select value={payload.categoryId ?? "none"} onValueChange={(value) => setPayload((p) => ({ ...p, categoryId: value === "none" ? undefined : value }))}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="none">No category</SelectItem>
                {categories.map((category) => <SelectItem key={category.id} value={category.id}>{category.name}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>Unit</Label>
            <Select value={payload.unitId ?? "none"} onValueChange={(value) => setPayload((p) => ({ ...p, unitId: value === "none" ? undefined : value }))}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="none">No unit</SelectItem>
                {units.map((unit) => <SelectItem key={unit.id} value={unit.id}>{unit.name} ({unit.abbreviation})</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>Preferred vendor</Label>
            <Select value={payload.preferredVendorId ?? "none"} onValueChange={(value) => setPayload((p) => ({ ...p, preferredVendorId: value === "none" ? undefined : value }))}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="none">No vendor</SelectItem>
                {vendors.map((vendor) => <SelectItem key={vendor.id} value={vendor.id}>{vendor.name}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>SKU</Label>
            <Input value={payload.sku ?? ""} onChange={(event) => setPayload((p) => ({ ...p, sku: event.target.value }))} />
          </div>
          <div className="space-y-1.5">
            <Label>Barcode</Label>
            <Input value={payload.barcode ?? ""} onChange={(event) => setPayload((p) => ({ ...p, barcode: event.target.value }))} />
          </div>
          <div className="space-y-1.5">
            <Label>Low stock threshold</Label>
            <Input type="number" min={0} value={payload.lowStockThreshold ?? 0} onChange={(event) => setPayload((p) => ({ ...p, lowStockThreshold: Number(event.target.value) }))} />
          </div>
          <div className="space-y-1.5">
            <Label>Standard unit cost</Label>
            <Input type="number" min={0} step="0.01" value={payload.standardUnitCost ?? 0} onChange={(event) => setPayload((p) => ({ ...p, standardUnitCost: Number(event.target.value) }))} />
          </div>
          <div className="md:col-span-2 space-y-1.5">
            <Label>Description</Label>
            <Textarea value={payload.description ?? ""} onChange={(event) => setPayload((p) => ({ ...p, description: event.target.value }))} />
          </div>
          <div className="flex flex-wrap gap-4 md:col-span-2">
            {(["trackLot", "trackExpiration", "reusable", "chargeable"] as const).map((key) => (
              <label key={key} className="flex items-center gap-2 text-sm">
                <Checkbox checked={Boolean(payload[key])} onCheckedChange={(checked) => setPayload((p) => ({ ...p, [key]: Boolean(checked) }))} />
                {key.replace(/([A-Z])/g, " $1").toLowerCase()}
              </label>
            ))}
          </div>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button disabled={!valid || loading} onClick={() => onConfirm(payload)}>
            Create item
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
