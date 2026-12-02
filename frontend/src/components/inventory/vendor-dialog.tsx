"use client";

import * as React from "react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { type InventoryVendorPayload } from "@/types/inventory";

export function VendorDialog({
  open,
  onOpenChange,
  onConfirm,
  loading,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: (payload: InventoryVendorPayload) => void | Promise<void>;
  loading?: boolean;
}) {
  const [payload, setPayload] = React.useState<InventoryVendorPayload>({ code: "", name: "", leadTimeDays: 0 });

  React.useEffect(() => {
    if (!open) setPayload({ code: "", name: "", leadTimeDays: 0 });
  }, [open]);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>New vendor</DialogTitle>
        </DialogHeader>
        <div className="grid gap-3 md:grid-cols-2">
          <div className="space-y-1.5">
            <Label>Vendor code</Label>
            <Input value={payload.code} onChange={(event) => setPayload((p) => ({ ...p, code: event.target.value }))} />
          </div>
          <div className="space-y-1.5">
            <Label>Name</Label>
            <Input value={payload.name} onChange={(event) => setPayload((p) => ({ ...p, name: event.target.value }))} />
          </div>
          <div className="space-y-1.5">
            <Label>Contact</Label>
            <Input value={payload.contactName ?? ""} onChange={(event) => setPayload((p) => ({ ...p, contactName: event.target.value }))} />
          </div>
          <div className="space-y-1.5">
            <Label>Email</Label>
            <Input value={payload.email ?? ""} onChange={(event) => setPayload((p) => ({ ...p, email: event.target.value }))} />
          </div>
          <div className="space-y-1.5">
            <Label>Phone</Label>
            <Input value={payload.phone ?? ""} onChange={(event) => setPayload((p) => ({ ...p, phone: event.target.value }))} />
          </div>
          <div className="space-y-1.5">
            <Label>Lead time days</Label>
            <Input type="number" min={0} value={payload.leadTimeDays ?? 0} onChange={(event) => setPayload((p) => ({ ...p, leadTimeDays: Number(event.target.value) }))} />
          </div>
          <div className="space-y-1.5 md:col-span-2">
            <Label>Address</Label>
            <Textarea value={payload.address ?? ""} onChange={(event) => setPayload((p) => ({ ...p, address: event.target.value }))} />
          </div>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button disabled={!payload.code.trim() || !payload.name.trim() || loading} onClick={() => onConfirm(payload)}>
            Create vendor
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
