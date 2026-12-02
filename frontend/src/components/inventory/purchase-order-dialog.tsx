"use client";

import { Plus, Trash2 } from "lucide-react";
import * as React from "react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { type Department } from "@/types/department";
import { type InventoryItem, type InventoryVendor, type PurchaseOrderPayload } from "@/types/inventory";

interface DraftLine {
  itemId: string;
  description: string;
  quantityOrdered: number;
  unitCost: number;
}

export function PurchaseOrderDialog({
  open,
  onOpenChange,
  onConfirm,
  loading,
  items,
  vendors,
  departments,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: (payload: PurchaseOrderPayload) => void | Promise<void>;
  loading?: boolean;
  items: InventoryItem[];
  vendors: InventoryVendor[];
  departments: Department[];
}) {
  const [vendorId, setVendorId] = React.useState("");
  const [departmentId, setDepartmentId] = React.useState("none");
  const [expectedAt, setExpectedAt] = React.useState("");
  const [notes, setNotes] = React.useState("");
  const [lines, setLines] = React.useState<DraftLine[]>([{ itemId: "", description: "", quantityOrdered: 1, unitCost: 0 }]);

  React.useEffect(() => {
    if (!open) {
      setVendorId("");
      setDepartmentId("none");
      setExpectedAt("");
      setNotes("");
      setLines([{ itemId: "", description: "", quantityOrdered: 1, unitCost: 0 }]);
    }
  }, [open]);

  const valid = vendorId && lines.every((line) => line.itemId && line.quantityOrdered > 0);

  function updateLine(index: number, patch: Partial<DraftLine>) {
    setLines((current) => current.map((line, i) => (i === index ? { ...line, ...patch } : line)));
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-4xl">
        <DialogHeader><DialogTitle>New purchase order</DialogTitle></DialogHeader>
        <div className="grid gap-3 md:grid-cols-3">
          <div className="space-y-1.5">
            <Label>Vendor</Label>
            <Select value={vendorId} onValueChange={setVendorId}>
              <SelectTrigger><SelectValue placeholder="Select vendor" /></SelectTrigger>
              <SelectContent>
                {vendors.map((vendor) => <SelectItem key={vendor.id} value={vendor.id}>{vendor.name}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>Requesting department</Label>
            <Select value={departmentId} onValueChange={setDepartmentId}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="none">Central stock</SelectItem>
                {departments.map((department) => <SelectItem key={department.id} value={department.id}>{department.name}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label>Expected</Label>
            <Input type="datetime-local" value={expectedAt} onChange={(event) => setExpectedAt(event.target.value)} />
          </div>
        </div>

        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <Label>Lines</Label>
            <Button type="button" size="sm" variant="outline" onClick={() => setLines((rows) => [...rows, { itemId: "", description: "", quantityOrdered: 1, unitCost: 0 }])}>
              <Plus className="h-4 w-4" /> Add line
            </Button>
          </div>
          <div className="space-y-2">
            {lines.map((line, index) => (
              <div key={index} className="grid gap-2 rounded-md border border-border p-2 md:grid-cols-[1fr_120px_120px_36px]">
                <Select value={line.itemId} onValueChange={(value) => {
                  const item = items.find((row) => row.id === value);
                  updateLine(index, { itemId: value, description: item?.name ?? "", unitCost: item?.standardUnitCost ?? line.unitCost });
                }}>
                  <SelectTrigger><SelectValue placeholder="Select item" /></SelectTrigger>
                  <SelectContent>
                    {items.map((item) => <SelectItem key={item.id} value={item.id}>{item.name} · {item.itemCode}</SelectItem>)}
                  </SelectContent>
                </Select>
                <Input type="number" min={0.01} step="0.01" value={line.quantityOrdered} onChange={(event) => updateLine(index, { quantityOrdered: Number(event.target.value) })} />
                <Input type="number" min={0} step="0.01" value={line.unitCost} onChange={(event) => updateLine(index, { unitCost: Number(event.target.value) })} />
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  disabled={lines.length === 1}
                  onClick={() => setLines((rows) => rows.filter((_, i) => i !== index))}
                  aria-label="Remove line"
                >
                  <Trash2 className="h-4 w-4" />
                </Button>
              </div>
            ))}
          </div>
        </div>

        <div className="space-y-1.5">
          <Label>Notes</Label>
          <Textarea value={notes} onChange={(event) => setNotes(event.target.value)} />
        </div>

        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button
            disabled={!valid || loading}
            onClick={() =>
              onConfirm({
                vendorId,
                requestedByDepartmentId: departmentId === "none" ? undefined : departmentId,
                expectedAt: expectedAt ? new Date(expectedAt).toISOString() : undefined,
                notes,
                lines,
              })
            }
          >
            Create PO
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
