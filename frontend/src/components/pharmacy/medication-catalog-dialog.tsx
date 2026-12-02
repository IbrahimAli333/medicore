"use client";

import { Pill } from "lucide-react";
import * as React from "react";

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
import { type MedicationCatalogPayload } from "@/types/pharmacy";

interface MedicationCatalogDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  loading?: boolean;
  onConfirm: (payload: MedicationCatalogPayload) => Promise<void> | void;
}

export function MedicationCatalogDialog({
  open,
  onOpenChange,
  loading,
  onConfirm,
}: MedicationCatalogDialogProps) {
  const [code, setCode] = React.useState("");
  const [name, setName] = React.useState("");
  const [genericName, setGenericName] = React.useState("");
  const [brandName, setBrandName] = React.useState("");
  const [rxnormCode, setRxnormCode] = React.useState("");
  const [form, setForm] = React.useState("");
  const [strength, setStrength] = React.useState("");
  const [route, setRoute] = React.useState("");
  const [therapeuticClass, setTherapeuticClass] = React.useState("");
  const [interactionGroup, setInteractionGroup] = React.useState("");
  const [allergyTerms, setAllergyTerms] = React.useState("");
  const [controlledSubstance, setControlledSubstance] = React.useState(false);
  const [controlledSchedule, setControlledSchedule] = React.useState("");
  const [highAlert, setHighAlert] = React.useState(false);

  React.useEffect(() => {
    if (!open) {
      setCode("");
      setName("");
      setGenericName("");
      setBrandName("");
      setRxnormCode("");
      setForm("");
      setStrength("");
      setRoute("");
      setTherapeuticClass("");
      setInteractionGroup("");
      setAllergyTerms("");
      setControlledSubstance(false);
      setControlledSchedule("");
      setHighAlert(false);
    }
  }, [open]);

  const disabled =
    loading ||
    code.trim().length === 0 ||
    name.trim().length === 0 ||
    form.trim().length === 0 ||
    strength.trim().length === 0 ||
    route.trim().length === 0;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>New medication</DialogTitle>
          <DialogDescription>Catalog entry used for prescription, warning, and dispensing workflows.</DialogDescription>
        </DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field id="med-code" label="Code" value={code} onChange={setCode} autoFocus />
          <Field id="med-rxnorm" label="RxNorm" value={rxnormCode} onChange={setRxnormCode} />
          <div className="space-y-1 sm:col-span-2">
            <Label htmlFor="med-name">Name</Label>
            <Input id="med-name" value={name} onChange={(event) => setName(event.target.value)} />
          </div>
          <Field id="med-generic" label="Generic" value={genericName} onChange={setGenericName} />
          <Field id="med-brand" label="Brand" value={brandName} onChange={setBrandName} />
          <Field id="med-form" label="Form" value={form} onChange={setForm} />
          <Field id="med-strength" label="Strength" value={strength} onChange={setStrength} />
          <Field id="med-route" label="Route" value={route} onChange={setRoute} />
          <Field id="med-class" label="Class" value={therapeuticClass} onChange={setTherapeuticClass} />
          <Field id="med-interaction" label="Interaction group" value={interactionGroup} onChange={setInteractionGroup} />
          <Field id="med-allergy" label="Allergy terms" value={allergyTerms} onChange={setAllergyTerms} />
          <Field id="med-schedule" label="Schedule" value={controlledSchedule} onChange={setControlledSchedule} disabled={!controlledSubstance} />
          <div className="flex items-center gap-4 sm:col-span-2">
            <label className="flex items-center gap-2 text-sm">
              <Checkbox checked={controlledSubstance} onCheckedChange={(checked) => setControlledSubstance(checked === true)} />
              Controlled substance
            </label>
            <label className="flex items-center gap-2 text-sm">
              <Checkbox checked={highAlert} onCheckedChange={(checked) => setHighAlert(checked === true)} />
              High alert
            </label>
          </div>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)} disabled={loading}>
            Cancel
          </Button>
          <Button
            loading={loading}
            disabled={disabled}
            onClick={() =>
              onConfirm({
                code: code.trim(),
                name: name.trim(),
                genericName: genericName.trim() || undefined,
                brandName: brandName.trim() || undefined,
                rxnormCode: rxnormCode.trim() || undefined,
                form: form.trim(),
                strength: strength.trim(),
                route: route.trim(),
                therapeuticClass: therapeuticClass.trim() || undefined,
                interactionGroup: interactionGroup.trim() || undefined,
                allergyTerms: allergyTerms
                  .split(",")
                  .map((term) => term.trim())
                  .filter(Boolean),
                controlledSubstance,
                controlledSchedule: controlledSubstance ? controlledSchedule.trim() || undefined : undefined,
                highAlert,
                isActive: true,
              })
            }
          >
            <Pill className="h-4 w-4" />
            Create medication
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function Field({
  id,
  label,
  value,
  onChange,
  autoFocus,
  disabled,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  autoFocus?: boolean;
  disabled?: boolean;
}) {
  return (
    <div className="space-y-1">
      <Label htmlFor={id}>{label}</Label>
      <Input id={id} value={value} onChange={(event) => onChange(event.target.value)} autoFocus={autoFocus} disabled={disabled} />
    </div>
  );
}
