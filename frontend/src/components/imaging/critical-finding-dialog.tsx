"use client";

import * as React from "react";
import { AlertTriangle } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { type CriticalFindingFlagPayload } from "@/types/imaging";

interface CriticalFindingDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  defaultNotifiedTo?: string;
  loading?: boolean;
  onConfirm: (payload: CriticalFindingFlagPayload) => Promise<void> | void;
}

export function CriticalFindingDialog({
  open,
  onOpenChange,
  defaultNotifiedTo,
  loading,
  onConfirm,
}: CriticalFindingDialogProps) {
  const [finding, setFinding] = React.useState("");
  const [notifiedTo, setNotifiedTo] = React.useState("");
  const [method, setMethod] = React.useState("phone");
  const [severity, setSeverity] = React.useState<"critical" | "urgent">("critical");
  const [readBackConfirmed, setReadBackConfirmed] = React.useState(false);
  const [notes, setNotes] = React.useState("");

  React.useEffect(() => {
    if (open) {
      setNotifiedTo(defaultNotifiedTo ?? "");
    } else {
      setFinding("");
      setNotifiedTo("");
      setMethod("phone");
      setSeverity("critical");
      setReadBackConfirmed(false);
      setNotes("");
    }
  }, [defaultNotifiedTo, open]);

  const disabled = loading || finding.trim().length === 0 || notifiedTo.trim().length === 0;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <div className="flex items-start gap-3">
            <span className="mt-0.5 flex h-8 w-8 items-center justify-center rounded-full bg-destructive/15 text-destructive ring-2 ring-destructive/30">
              <AlertTriangle className="h-4 w-4" />
            </span>
            <div>
              <DialogTitle>Document critical imaging finding</DialogTitle>
              <DialogDescription>
                Captures the finding, clinician notified, method, and read-back status.
              </DialogDescription>
            </div>
          </div>
        </DialogHeader>
        <div className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <Label htmlFor="critical-severity">Severity</Label>
              <Select value={severity} onValueChange={(value) => setSeverity(value as typeof severity)}>
                <SelectTrigger id="critical-severity">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="critical">Critical</SelectItem>
                  <SelectItem value="urgent">Urgent</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1">
              <Label htmlFor="critical-method">Method</Label>
              <Select value={method} onValueChange={setMethod}>
                <SelectTrigger id="critical-method">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="phone">Phone</SelectItem>
                  <SelectItem value="in_person">In person</SelectItem>
                  <SelectItem value="secure_message">Secure message</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
          <div className="space-y-1">
            <Label htmlFor="critical-finding">Finding</Label>
            <Textarea
              id="critical-finding"
              value={finding}
              onChange={(event) => setFinding(event.target.value)}
              rows={3}
              autoFocus
              required
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="critical-notified">Notified to</Label>
            <Input
              id="critical-notified"
              value={notifiedTo}
              onChange={(event) => setNotifiedTo(event.target.value)}
              required
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="critical-notes">Notes</Label>
            <Textarea
              id="critical-notes"
              value={notes}
              onChange={(event) => setNotes(event.target.value)}
              rows={3}
            />
          </div>
          <label className="flex items-center gap-2 text-sm">
            <Checkbox
              checked={readBackConfirmed}
              onCheckedChange={(checked) => setReadBackConfirmed(checked === true)}
            />
            Read-back confirmed
          </label>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)} disabled={loading}>
            Cancel
          </Button>
          <Button
            onClick={() =>
              onConfirm({
                severity,
                finding: finding.trim(),
                notifiedTo: notifiedTo.trim(),
                notificationMethod: method,
                readBackConfirmed,
                notes: notes.trim() || undefined,
              })
            }
            disabled={disabled}
            loading={loading}
          >
            <AlertTriangle className="h-4 w-4" />
            Record finding
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
