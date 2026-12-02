"use client";

import { AlertTriangle } from "lucide-react";
import * as React from "react";

import { ResultFlagChip } from "@/components/laboratory/lab-badges";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";

export interface CriticalAcknowledgePayload {
  notifiedTo: string;
  notes?: string;
}

interface Target {
  testName: string;
  value: string;
  unit?: string;
  flag: "critical_low" | "critical_high";
  orderingProviderName?: string;
  patientName?: string;
}

interface CriticalAcknowledgeDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  target?: Target | null;
  loading?: boolean;
  onConfirm: (payload: CriticalAcknowledgePayload) => Promise<void> | void;
}

/**
 * Critical-value acknowledgement. CAP/CLIA/CMS expect a person-to-person
 * read-back and an audit-trail entry on critical values. The form captures
 * who was notified + optional clinical context.
 */
export function CriticalAcknowledgeDialog({
  open,
  onOpenChange,
  target,
  loading,
  onConfirm,
}: CriticalAcknowledgeDialogProps) {
  const [notifiedTo, setNotifiedTo] = React.useState("");
  const [notes, setNotes] = React.useState("");

  React.useEffect(() => {
    if (!open) {
      setNotifiedTo("");
      setNotes("");
      return;
    }
    setNotifiedTo(target?.orderingProviderName ?? "");
  }, [open, target?.orderingProviderName]);

  const trimmed = notifiedTo.trim();
  const disabled = loading || trimmed.length === 0;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <div className="flex items-start gap-3">
            <span className="mt-0.5 flex h-8 w-8 items-center justify-center rounded-full bg-destructive/15 text-destructive ring-2 ring-destructive/30">
              <AlertTriangle className="h-4 w-4" />
            </span>
            <div className="space-y-1">
              <DialogTitle>Acknowledge critical value</DialogTitle>
              {target ? (
                <DialogDescription className="space-y-1">
                  <span className="block text-foreground">
                    <span className="font-medium">{target.testName}</span>{" "}
                    <span className="ml-1 font-mono tabular-nums">
                      {target.value}
                      {target.unit ? ` ${target.unit}` : ""}
                    </span>{" "}
                    <ResultFlagChip flag={target.flag} compact className="ml-1" />
                  </span>
                  {target.patientName ? (
                    <span className="block text-xs text-muted-foreground">
                      Patient: {target.patientName}
                    </span>
                  ) : null}
                </DialogDescription>
              ) : null}
            </div>
          </div>
        </DialogHeader>
        <div className="space-y-3">
          <FormField
            label="Notified clinician"
            htmlFor="ack-notified"
            required
            description="Name + role of the person the result was called to."
          >
            <Input
              id="ack-notified"
              autoFocus
              autoComplete="off"
              value={notifiedTo}
              onChange={(e) => setNotifiedTo(e.target.value)}
              placeholder="e.g. Dr. Priya Singh, attending ER"
            />
          </FormField>
          <FormField
            label="Read-back notes"
            htmlFor="ack-notes"
            description="Optional. Record any clinical context exchanged."
          >
            <Textarea
              id="ack-notes"
              rows={3}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="e.g. Read back at 14:32, repeat ordered, fluids running"
            />
          </FormField>
        </div>
        <DialogFooter className="gap-2 sm:gap-2">
          <Button
            variant="ghost"
            onClick={() => onOpenChange(false)}
            disabled={loading}
          >
            Cancel
          </Button>
          <Button
            onClick={() =>
              onConfirm({
                notifiedTo: trimmed,
                notes: notes.trim() || undefined,
              })
            }
            disabled={disabled}
            loading={loading}
          >
            <AlertTriangle className="h-4 w-4" /> Record acknowledgement
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
