"use client";

import { AlertTriangle, CheckCircle2 } from "lucide-react";
import * as React from "react";

import { MedicationWarningBadge } from "@/components/pharmacy/pharmacy-badges";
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
import {
  type MedicationWarning,
  type PharmacyWarningAckPayload,
} from "@/types/pharmacy";

/**
 * Acknowledgement dialog for medication warnings. Critical warnings (allergy,
 * controlled substance, severe interaction) require an explicit textual
 * acknowledgement so the action shows up in the audit trail with provenance
 * the pharmacist can defend.
 *
 * Mirrors the laboratory critical-acknowledge dialog contract.
 */
interface WarningAckDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  warning?: MedicationWarning | null;
  patientName?: string;
  medicationName?: string;
  loading?: boolean;
  onConfirm: (payload: PharmacyWarningAckPayload) => Promise<void> | void;
}

export function WarningAckDialog({
  open,
  onOpenChange,
  warning,
  patientName,
  medicationName,
  loading,
  onConfirm,
}: WarningAckDialogProps) {
  const [notes, setNotes] = React.useState("");

  React.useEffect(() => {
    if (!open) setNotes("");
  }, [open]);

  const isCritical = warning?.severity === "critical";
  // Critical warnings cannot be acknowledged silently — the pharmacist must
  // record what they did about it (alternative dose, prescriber called, etc).
  const disabled = loading || (isCritical && notes.trim().length === 0);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <div className="flex items-start gap-3">
            <span
              className={
                isCritical
                  ? "mt-0.5 flex h-8 w-8 items-center justify-center rounded-full bg-destructive/15 text-destructive ring-2 ring-destructive/30"
                  : "mt-0.5 flex h-8 w-8 items-center justify-center rounded-full bg-warning/15 text-warning ring-2 ring-warning/30"
              }
            >
              <AlertTriangle className="h-4 w-4" />
            </span>
            <div className="space-y-1">
              <DialogTitle>Acknowledge medication warning</DialogTitle>
              {warning ? (
                <DialogDescription className="space-y-1">
                  <span className="block">
                    <MedicationWarningBadge severity={warning.severity} type={warning.warningType} className="mr-1" />
                    <span className="text-foreground">{warning.message}</span>
                  </span>
                  {patientName ? (
                    <span className="block text-xs text-muted-foreground">
                      Patient: {patientName}
                      {medicationName ? ` · ${medicationName}` : ""}
                    </span>
                  ) : null}
                </DialogDescription>
              ) : null}
            </div>
          </div>
        </DialogHeader>
        <div className="space-y-2">
          <Label htmlFor="warning-ack-notes">
            Acknowledgement notes
            {isCritical ? <span className="ml-1 text-destructive">*</span> : null}
          </Label>
          <Textarea
            id="warning-ack-notes"
            autoFocus
            rows={3}
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
            placeholder={
              isCritical
                ? "Required — what action was taken? e.g. alternate dose ordered, prescriber called, allergy reviewed"
                : "Optional — context for the audit trail"
            }
          />
          {isCritical ? (
            <p className="text-xs text-muted-foreground">
              Critical warnings require a written acknowledgement before they clear.
            </p>
          ) : null}
        </div>
        <DialogFooter className="gap-2 sm:gap-2">
          <Button variant="ghost" onClick={() => onOpenChange(false)} disabled={loading}>
            Cancel
          </Button>
          <Button
            onClick={() => onConfirm({ notes: notes.trim() || undefined })}
            disabled={disabled}
            loading={loading}
          >
            <CheckCircle2 className="h-4 w-4" />
            Record acknowledgement
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
