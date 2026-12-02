"use client";

import { Ban } from "lucide-react";
import * as React from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { type MedicationOrder } from "@/types/pharmacy";

interface CancelOrderDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  order?: MedicationOrder | null;
  loading?: boolean;
  onConfirm: (reason: string) => Promise<void> | void;
}

/**
 * Cancel-medication-order dialog. Requires a textual reason — pharmacy orders
 * leave a downstream paper trail (chart, claim, inventory), so silent cancels
 * make audits painful.
 *
 * Mirrors the `<ReasonDialog>` contract used by the billing module for void.
 */
export function CancelOrderDialog({ open, onOpenChange, order, loading, onConfirm }: CancelOrderDialogProps) {
  const [reason, setReason] = React.useState("");

  React.useEffect(() => {
    if (!open) setReason("");
  }, [open]);

  const disabled = loading || reason.trim().length < 3;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Cancel medication order?</DialogTitle>
          {order ? (
            <DialogDescription className="space-y-1">
              <span className="block">
                <span className="font-mono text-xs">{order.orderNumber}</span>
                <span className="mx-1.5 text-border">·</span>
                <span className="font-medium text-foreground">{order.medicationName}</span>
              </span>
              <span className="block text-xs text-muted-foreground">
                Patient: {order.patientName} · MRN {order.patientMrn}
              </span>
              <span className="block text-xs text-muted-foreground">
                Active dispenses remain in the dispense history. The action is logged.
              </span>
            </DialogDescription>
          ) : null}
        </DialogHeader>
        <div className="space-y-2">
          <Label htmlFor="cancel-reason">
            Reason <span className="text-destructive">*</span>
          </Label>
          <Textarea
            id="cancel-reason"
            autoFocus
            rows={3}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            placeholder="e.g. Therapy changed by prescriber, duplicate order, adverse reaction"
          />
          <p className="text-[11px] text-muted-foreground">
            Required — surfaced on chart, audit log, and any downstream claim or dispense reversal.
          </p>
        </div>
        <DialogFooter className="gap-2 sm:gap-2">
          <Button variant="ghost" onClick={() => onOpenChange(false)} disabled={loading}>
            Keep order
          </Button>
          <Button
            variant="destructive"
            disabled={disabled}
            loading={loading}
            onClick={() => onConfirm(reason.trim())}
          >
            <Ban className="h-4 w-4" />
            Cancel order
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
