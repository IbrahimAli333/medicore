"use client";

import * as React from "react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { type Department } from "@/types/department";
import { type PurchaseOrder, type PurchaseOrderReceivePayload } from "@/types/inventory";

export function PurchaseOrderReceiveDialog({
  open,
  onOpenChange,
  onConfirm,
  loading,
  order,
  departments,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: (payload: PurchaseOrderReceivePayload) => void | Promise<void>;
  loading?: boolean;
  order?: PurchaseOrder | null;
  departments: Department[];
}) {
  const receivable = React.useMemo(
    () => order?.lines.filter((line) => line.quantityReceived < line.quantityOrdered) ?? [],
    [order],
  );
  const [lineId, setLineId] = React.useState("");
  const [quantity, setQuantity] = React.useState(1);
  const [departmentId, setDepartmentId] = React.useState("none");
  const [lotNumber, setLotNumber] = React.useState("");
  const [expirationDate, setExpirationDate] = React.useState("");

  React.useEffect(() => {
    if (open) {
      const first = receivable[0];
      setLineId(first?.id ?? "");
      setQuantity(first ? Math.max(0, first.quantityOrdered - first.quantityReceived) : 1);
      setDepartmentId(order?.requestedByDepartmentId ?? "none");
      setLotNumber("");
      setExpirationDate("");
    }
  }, [open, order?.requestedByDepartmentId, receivable]);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader><DialogTitle>Receive purchase order</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <p className="font-mono text-sm text-muted-foreground">{order?.poNumber}</p>
          <Label>Line</Label>
          <Select value={lineId} onValueChange={(value) => {
            setLineId(value);
            const line = receivable.find((row) => row.id === value);
            if (line) setQuantity(Math.max(0, line.quantityOrdered - line.quantityReceived));
          }}>
            <SelectTrigger><SelectValue placeholder="Select line" /></SelectTrigger>
            <SelectContent>
              {receivable.map((line) => (
                <SelectItem key={line.id} value={line.id}>
                  {line.itemName} · remaining {line.quantityOrdered - line.quantityReceived}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Label>Quantity received</Label>
          <Input type="number" min={0.01} step="0.01" value={quantity} onChange={(event) => setQuantity(Number(event.target.value))} />
          <Label>Department</Label>
          <Select value={departmentId} onValueChange={setDepartmentId}>
            <SelectTrigger><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value="none">Central stock</SelectItem>
              {departments.map((department) => <SelectItem key={department.id} value={department.id}>{department.name}</SelectItem>)}
            </SelectContent>
          </Select>
          <Label>Lot</Label>
          <Input value={lotNumber} onChange={(event) => setLotNumber(event.target.value)} />
          <Label>Expiration</Label>
          <Input type="date" value={expirationDate} onChange={(event) => setExpirationDate(event.target.value)} />
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button
            disabled={!order || !lineId || quantity <= 0 || loading}
            onClick={() =>
              onConfirm({
                lines: [{
                  lineId,
                  quantityReceived: quantity,
                  departmentId: departmentId === "none" ? undefined : departmentId,
                  lotNumber,
                  expirationDate,
                }],
              })
            }
          >
            Receive
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
