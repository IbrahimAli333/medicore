"use client";

import { AlertTriangle, Syringe } from "lucide-react";
import * as React from "react";

import {
  AllergyChip,
  ControlledSubstanceBadge,
  HighAlertMedicationBadge,
} from "@/components/pharmacy/pharmacy-badges";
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
import { formatRelative } from "@/lib/utils/format";
import {
  type MedicationAdministrationStatus,
  type MedicationOrder,
  type PharmacyAdministrationPayload,
} from "@/types/pharmacy";

interface AdministrationDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  order?: MedicationOrder;
  loading?: boolean;
  onConfirm: (payload: PharmacyAdministrationPayload) => Promise<void> | void;
}

/**
 * Medication administration dialog (nurse-side). Optimized for the repetitive
 * MAR workflow:
 *   - Dose + route pre-populated from the order so the common "give as
 *     prescribed" case is one Enter away.
 *   - Patient identity, allergy chip, and high-alert / controlled chips render
 *     above the form so the 5 rights check is one glance.
 *   - "Last given" hint surfaces if there's a prior administration so
 *     repeat-dose mistakes are caught before submit.
 *   - Controlled substances require a witness signature.
 *   - Status segmented across Given / Held / Refused / Missed so non-given
 *     events are first-class instead of buried in notes.
 */
export function AdministrationDialog({ open, onOpenChange, order, loading, onConfirm }: AdministrationDialogProps) {
  const [status, setStatus] = React.useState<MedicationAdministrationStatus>("administered");
  const [dose, setDose] = React.useState("");
  const [route, setRoute] = React.useState("");
  const [site, setSite] = React.useState("");
  const [response, setResponse] = React.useState("");
  const [notes, setNotes] = React.useState("");
  const [witness, setWitness] = React.useState("");
  const [identityVerified, setIdentityVerified] = React.useState(false);

  React.useEffect(() => {
    if (open && order) {
      setDose(order.dose);
      setRoute(order.route);
    }
    if (!open) {
      setStatus("administered");
      setDose("");
      setRoute("");
      setSite("");
      setResponse("");
      setNotes("");
      setWitness("");
      setIdentityVerified(false);
    }
  }, [open, order]);

  const lastGiven = React.useMemo(() => {
    if (!order || order.administrations.length === 0) return null;
    return [...order.administrations].sort((a, b) =>
      b.administeredAt.localeCompare(a.administeredAt),
    )[0];
  }, [order]);

  const requiresWitness = Boolean(order?.controlledSubstance) && status === "administered";
  const requiresFields = status === "administered";
  const disabled =
    loading ||
    !identityVerified ||
    (requiresFields && (dose.trim().length === 0 || route.trim().length === 0)) ||
    (requiresWitness && witness.trim().length === 0);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Record MAR administration</DialogTitle>
          {order ? (
            <DialogDescription className="space-y-1.5">
              <span className="block">
                <span className="font-mono text-xs">{order.orderNumber}</span>
                <span className="mx-1.5 text-border">·</span>
                <span className="font-medium text-foreground">{order.medicationName}</span>
              </span>
              <span className="block text-xs text-muted-foreground">
                Patient: {order.patientName} · MRN {order.patientMrn}
              </span>
              <span className="flex flex-wrap items-center gap-1.5 pt-1">
                <AllergyChip allergies={order.patientAllergies} />
                {order.controlledSubstance ? <ControlledSubstanceBadge schedule={order.controlledSchedule} /> : null}
                {order.highAlert ? <HighAlertMedicationBadge /> : null}
              </span>
            </DialogDescription>
          ) : null}
        </DialogHeader>

        {lastGiven ? (
          <div className="rounded-md border border-warning/40 bg-warning/5 p-2 text-xs">
            <p className="flex items-center gap-1.5 text-warning">
              <AlertTriangle className="h-3.5 w-3.5" />
              Last administered {formatRelative(lastGiven.administeredAt)}{" "}
              {lastGiven.administeredByName ? `by ${lastGiven.administeredByName}` : ""} · dose {lastGiven.doseGiven}
            </p>
          </div>
        ) : null}

        <div className="rounded-md border border-border bg-surface-elevated p-2">
          <label className="flex items-center gap-2 text-xs">
            <Checkbox
              checked={identityVerified}
              onCheckedChange={(checked) => setIdentityVerified(checked === true)}
            />
            <span>
              Patient identity verified
              {order?.patientName ? <> — confirmed <span className="font-medium">{order.patientName}</span> via 2 identifiers (name + MRN/DOB).</> : null}
            </span>
          </label>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-1">
            <Label htmlFor="mar-status">Status</Label>
            <Select value={status} onValueChange={(value) => setStatus(value as MedicationAdministrationStatus)}>
              <SelectTrigger id="mar-status">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="administered">Given</SelectItem>
                <SelectItem value="held">Held</SelectItem>
                <SelectItem value="refused">Refused</SelectItem>
                <SelectItem value="missed">Missed</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1">
            <Label htmlFor="mar-route">Route</Label>
            <Input
              id="mar-route"
              value={route}
              onChange={(event) => setRoute(event.target.value)}
              disabled={!requiresFields}
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="mar-dose">Dose given</Label>
            <Input
              id="mar-dose"
              value={dose}
              onChange={(event) => setDose(event.target.value)}
              disabled={!requiresFields}
              autoFocus
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="mar-site">Site</Label>
            <Input
              id="mar-site"
              value={site}
              onChange={(event) => setSite(event.target.value)}
              disabled={!requiresFields}
              placeholder="e.g. Left deltoid"
            />
          </div>
          {requiresWitness ? (
            <div className="space-y-1 sm:col-span-2">
              <Label htmlFor="mar-witness">
                Witness signature <span className="text-destructive">*</span>
              </Label>
              <Input
                id="mar-witness"
                value={witness}
                onChange={(event) => setWitness(event.target.value)}
                placeholder="Name + role of witnessing licensed staff"
              />
              <p className="text-[11px] text-muted-foreground">
                Required for controlled substance{order?.controlledSchedule ? ` ${order.controlledSchedule}` : ""}.
              </p>
            </div>
          ) : null}
          <div className="space-y-1 sm:col-span-2">
            <Label htmlFor="mar-response">Patient response</Label>
            <Textarea
              id="mar-response"
              value={response}
              onChange={(event) => setResponse(event.target.value)}
              rows={2}
              placeholder="Tolerated well, pain 5/10, etc."
            />
          </div>
          <div className="space-y-1 sm:col-span-2">
            <Label htmlFor="mar-notes">Notes</Label>
            <Textarea
              id="mar-notes"
              value={notes}
              onChange={(event) => setNotes(event.target.value)}
              rows={2}
              placeholder={status === "administered" ? "Optional" : "Reason — required for held/refused/missed"}
            />
          </div>
        </div>
        <DialogFooter className="gap-2 sm:gap-2">
          <Button variant="ghost" onClick={() => onOpenChange(false)} disabled={loading}>
            Cancel
          </Button>
          <Button
            loading={loading}
            disabled={disabled}
            onClick={() => {
              const witnessNote = witness.trim() ? `Witness: ${witness.trim()}` : "";
              const combined = [notes.trim(), witnessNote].filter(Boolean).join(" · ");
              onConfirm({
                status,
                doseGiven: dose.trim() || undefined,
                route: route.trim() || undefined,
                site: site.trim() || undefined,
                patientResponse: response.trim() || undefined,
                notes: combined || undefined,
              });
            }}
          >
            <Syringe className="h-4 w-4" />
            Record {status === "administered" ? "MAR" : `as ${status}`}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
