"use client";

import { AlertTriangle, PackageCheck } from "lucide-react";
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
import { Textarea } from "@/components/ui/textarea";
import { type MedicationOrder, type PharmacyDispensePayload } from "@/types/pharmacy";

interface DispenseDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  order?: MedicationOrder;
  refill?: boolean;
  loading?: boolean;
  onConfirm: (payload: PharmacyDispensePayload) => Promise<void> | void;
}

function parseAllergies(raw?: string | null): string[] {
  if (!raw) return [];
  return raw
    .split(/[,;]/)
    .map((value) => value.trim())
    .filter(Boolean);
}

/**
 * Returns the intersection of patient-reported allergy terms and the
 * medication's allergyTerms list (case-insensitive substring match either way).
 * Drives the inline allergy-match warning at dispense time.
 */
function allergyMatches(order?: MedicationOrder): string[] {
  if (!order) return [];
  const patientList = parseAllergies(order.patientAllergies).map((value) => value.toLowerCase());
  const medList = (order.medication?.allergyTerms ?? []).map((value) => value.toLowerCase());
  if (patientList.length === 0 || medList.length === 0) return [];
  const hits = new Set<string>();
  for (const med of medList) {
    for (const pat of patientList) {
      if (med.includes(pat) || pat.includes(med)) hits.add(med);
    }
  }
  return Array.from(hits);
}

/**
 * Dispense dialog. Pharmacist-side workflow surface:
 *   - Patient + medication header so identity verification (5 rights) is one
 *     glance, not buried in the parent page.
 *   - Allergy chip and high-alert / controlled chips above the fields.
 *   - Allergy crosscheck banner when patient allergies intersect medication's
 *     allergyTerms — must be explicitly overridden.
 *   - Controlled substances require a witness signature line per DEA SOP.
 */
export function DispenseDialog({ open, onOpenChange, order, refill, loading, onConfirm }: DispenseDialogProps) {
  const [quantity, setQuantity] = React.useState("");
  const [daysSupply, setDaysSupply] = React.useState("");
  const [lotNumber, setLotNumber] = React.useState("");
  const [expirationDate, setExpirationDate] = React.useState("");
  const [notes, setNotes] = React.useState("");
  const [witness, setWitness] = React.useState("");
  const [allergyOverride, setAllergyOverride] = React.useState(false);

  React.useEffect(() => {
    if (open && order) {
      setQuantity(order.quantity ?? "");
      setDaysSupply(order.daysSupply ? String(order.daysSupply) : "");
    }
    if (!open) {
      setQuantity("");
      setDaysSupply("");
      setLotNumber("");
      setExpirationDate("");
      setNotes("");
      setWitness("");
      setAllergyOverride(false);
    }
  }, [open, order]);

  const matches = allergyMatches(order);
  const requiresAllergyOverride = matches.length > 0;
  const requiresWitness = Boolean(order?.controlledSubstance);
  const disabled =
    loading ||
    quantity.trim().length === 0 ||
    (requiresWitness && witness.trim().length === 0) ||
    (requiresAllergyOverride && !allergyOverride);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{refill ? "Record refill" : "Dispense medication"}</DialogTitle>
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

        {requiresAllergyOverride ? (
          <div className="rounded-md border-2 border-destructive/50 bg-destructive/5 p-3">
            <div className="flex items-start gap-2">
              <AlertTriangle className="mt-0.5 h-4 w-4 text-destructive" />
              <div className="space-y-1.5">
                <p className="text-sm font-semibold text-destructive">
                  Allergy crosscheck failed — patient is documented allergic to {matches.join(", ")}.
                </p>
                <p className="text-xs text-muted-foreground">
                  Do not dispense without prescriber confirmation. Override below only after consultation.
                </p>
                <label className="flex items-center gap-2 text-xs text-destructive">
                  <Checkbox
                    checked={allergyOverride}
                    onCheckedChange={(checked) => setAllergyOverride(checked === true)}
                  />
                  Prescriber consulted — dispensing with documented override
                </label>
              </div>
            </div>
          </div>
        ) : null}

        <div className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-1">
            <Label htmlFor="dispense-quantity">Quantity dispensed</Label>
            <Input
              id="dispense-quantity"
              value={quantity}
              onChange={(event) => setQuantity(event.target.value)}
              autoFocus
              required
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="dispense-days">Days supply</Label>
            <Input
              id="dispense-days"
              inputMode="numeric"
              value={daysSupply}
              onChange={(event) => setDaysSupply(event.target.value)}
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="dispense-lot">Lot number</Label>
            <Input
              id="dispense-lot"
              value={lotNumber}
              onChange={(event) => setLotNumber(event.target.value)}
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="dispense-exp">Expiration</Label>
            <Input
              id="dispense-exp"
              type="date"
              value={expirationDate}
              onChange={(event) => setExpirationDate(event.target.value)}
            />
          </div>
          {requiresWitness ? (
            <div className="space-y-1 sm:col-span-2">
              <Label htmlFor="dispense-witness">
                Witness signature <span className="text-destructive">*</span>
              </Label>
              <Input
                id="dispense-witness"
                value={witness}
                onChange={(event) => setWitness(event.target.value)}
                placeholder="Name + role of witnessing licensed staff"
                required
              />
              <p className="text-[11px] text-muted-foreground">
                Required for controlled substance{order?.controlledSchedule ? ` ${order.controlledSchedule}` : ""}.
              </p>
            </div>
          ) : null}
          <div className="space-y-1 sm:col-span-2">
            <Label htmlFor="dispense-notes">Notes</Label>
            <Textarea
              id="dispense-notes"
              value={notes}
              onChange={(event) => setNotes(event.target.value)}
              rows={3}
              placeholder="Optional — counseling notes, partial fill reason, etc."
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
              const allergyNote = requiresAllergyOverride
                ? `Allergy override (${matches.join(", ")})`
                : "";
              const combined = [notes.trim(), witnessNote, allergyNote].filter(Boolean).join(" · ");
              onConfirm({
                quantityDispensed: quantity.trim(),
                daysSupply: daysSupply ? Number(daysSupply) : undefined,
                lotNumber: lotNumber.trim() || undefined,
                expirationDate: expirationDate || undefined,
                notes: combined || undefined,
              });
            }}
          >
            <PackageCheck className="h-4 w-4" />
            {refill ? "Record refill" : "Dispense"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
