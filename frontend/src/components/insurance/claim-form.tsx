"use client";

import { useEffect, useMemo } from "react";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useI18n } from "@/i18n";
import { formatDate } from "@/lib/utils/format";
import { type Appointment } from "@/types/appointment";
import { type ClaimPayload, type InsurancePolicy } from "@/types/insurance";
import { type Visit } from "@/types/visit";

interface ClaimFormProps {
  policies: InsurancePolicy[];
  appointments: Appointment[];
  visits: Visit[];
  loading?: boolean;
  onCancel: () => void;
  onSubmit: (payload: ClaimPayload) => Promise<void>;
}

export function ClaimForm({
  policies,
  appointments,
  visits,
  loading,
  onCancel,
  onSubmit,
}: ClaimFormProps) {
  const { t } = useI18n();
  const {
    register,
    handleSubmit,
    setValue,
    watch,
    reset,
    getValues,
    formState: { errors },
  } = useForm<ClaimPayload>({
    defaultValues: defaultValues(),
  });
  const policyId = watch("policyId");
  const selectedPolicy = useMemo(
    () => policies.find((policy) => policy.id === policyId),
    [policies, policyId],
  );
  const patientAppointments = selectedPolicy
    ? appointments.filter((appointment) => appointment.patientId === selectedPolicy.patientId)
    : appointments;
  const patientVisits = selectedPolicy
    ? visits.filter((visit) => visit.patientId === selectedPolicy.patientId)
    : visits;

  useEffect(() => {
    if (selectedPolicy) {
      setValue("patientId", selectedPolicy.patientId, { shouldValidate: true });
    }
  }, [selectedPolicy, setValue]);

  function amountValue(value: unknown): number {
    const amount = Number(value ?? 0);
    return Number.isFinite(amount) ? amount : 0;
  }

  function validatePositiveBilledAmount(value: unknown): true | string {
    const amount = Number(value);
    return (
      (Number.isFinite(amount) && amount > 0) ||
      t("insurance.claimForm.billedAmountPositive")
    );
  }

  function validateAllowedAmount(value: unknown): true | string {
    const amount = amountValue(value);
    if (amount < 0) return t("insurance.claimForm.amountNegative");
    const billed = amountValue(getValues("billedAmount"));
    return amount <= billed || t("insurance.claimForm.allowedExceedsBilled");
  }

  function validatePatientComponents(): true | string {
    const billed = amountValue(getValues("billedAmount"));
    const componentTotal =
      amountValue(getValues("deductibleAmount")) +
      amountValue(getValues("copayAmount")) +
      amountValue(getValues("coinsuranceAmount"));
    return componentTotal <= billed || t("insurance.claimForm.patientComponentsExceedBilled");
  }

  async function submit(values: ClaimPayload) {
    await onSubmit({
      ...values,
      patientId: selectedPolicy?.patientId ?? values.patientId,
      billedAmount: amountValue(values.billedAmount),
      allowedAmount: amountValue(values.allowedAmount),
      deductibleAmount: amountValue(values.deductibleAmount),
      copayAmount: amountValue(values.copayAmount),
      coinsuranceAmount: amountValue(values.coinsuranceAmount),
    });
    reset(defaultValues());
  }

  return (
    <form className="space-y-4" noValidate onSubmit={handleSubmit(submit)}>
      <FormField label={t("insurance.claimForm.patientPolicy")} required error={errors.policyId?.message}>
        <Select
          value={policyId ?? ""}
          onValueChange={(value) => setValue("policyId", value, { shouldValidate: true })}
        >
          <SelectTrigger>
            <SelectValue placeholder={t("insurance.claimForm.selectActivePolicy")} />
          </SelectTrigger>
          <SelectContent>
            {policies.map((policy) => (
              <SelectItem key={policy.id} value={policy.id}>
                {policy.patientName} · {policy.providerName} · {policy.policyNumber}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <input type="hidden" {...register("policyId", { required: t("insurance.claimForm.policyRequired") })} />
        <input type="hidden" {...register("patientId", { required: t("insurance.claimForm.patientRequired") })} />
      </FormField>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <FormField label={t("insurance.claimForm.appointment")}>
          <Select
            value={watch("appointmentId") ?? "none"}
            onValueChange={(value) => setValue("appointmentId", value === "none" ? undefined : value)}
          >
            <SelectTrigger>
              <SelectValue placeholder={t("insurance.claimForm.optionalAppointment")} />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="none">{t("insurance.claimForm.noAppointment")}</SelectItem>
              {patientAppointments.map((appointment) => (
                <SelectItem key={appointment.id} value={appointment.id}>
                  {appointment.patientName} · {formatDate(appointment.startAt)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </FormField>
        <FormField label={t("insurance.claimForm.visit")}>
          <Select
            value={watch("visitId") ?? "none"}
            onValueChange={(value) => setValue("visitId", value === "none" ? undefined : value)}
          >
            <SelectTrigger>
              <SelectValue placeholder={t("insurance.claimForm.optionalVisit")} />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="none">{t("insurance.claimForm.noVisit")}</SelectItem>
              {patientVisits.map((visit) => (
                <SelectItem key={visit.id} value={visit.id}>
                  {visit.encounterNumber} · {visit.patientName}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </FormField>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <FormField label={t("insurance.claimForm.serviceDate")} htmlFor="serviceDate">
          <Input id="serviceDate" type="date" {...register("serviceDate")} />
        </FormField>
        <FormField label={t("insurance.claimForm.diagnosisCode")} htmlFor="diagnosisCode">
          <Input id="diagnosisCode" {...register("diagnosisCode")} />
        </FormField>
        <FormField label={t("insurance.claimForm.procedureCode")} htmlFor="procedureCode">
          <Input id="procedureCode" {...register("procedureCode")} />
        </FormField>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <FormField label={t("insurance.claimForm.billedAmount")} htmlFor="billedAmount" required error={errors.billedAmount?.message}>
          <Input
            id="billedAmount"
            type="number"
            min="0.01"
            step="0.01"
            {...register("billedAmount", {
              valueAsNumber: true,
              required: t("insurance.claimForm.billedAmountRequired"),
              validate: validatePositiveBilledAmount,
            })}
          />
        </FormField>
        <FormField label={t("insurance.claimForm.allowedAmount")} htmlFor="allowedAmount" error={errors.allowedAmount?.message}>
          <Input
            id="allowedAmount"
            type="number"
            min="0"
            step="0.01"
            {...register("allowedAmount", {
              valueAsNumber: true,
              validate: validateAllowedAmount,
            })}
          />
        </FormField>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <FormField label={t("insurance.claimForm.deductible")} htmlFor="deductibleAmount" error={errors.deductibleAmount?.message}>
          <Input
            id="deductibleAmount"
            type="number"
            min="0"
            step="0.01"
            {...register("deductibleAmount", {
              valueAsNumber: true,
              min: { value: 0, message: t("insurance.claimForm.amountNegative") },
              validate: validatePatientComponents,
            })}
          />
        </FormField>
        <FormField label={t("insurance.claimForm.copay")} htmlFor="copayAmount" error={errors.copayAmount?.message}>
          <Input
            id="copayAmount"
            type="number"
            min="0"
            step="0.01"
            {...register("copayAmount", {
              valueAsNumber: true,
              min: { value: 0, message: t("insurance.claimForm.amountNegative") },
              validate: validatePatientComponents,
            })}
          />
        </FormField>
        <FormField label={t("insurance.claimForm.coinsurance")} htmlFor="coinsuranceAmount" error={errors.coinsuranceAmount?.message}>
          <Input
            id="coinsuranceAmount"
            type="number"
            min="0"
            step="0.01"
            {...register("coinsuranceAmount", {
              valueAsNumber: true,
              min: { value: 0, message: t("insurance.claimForm.amountNegative") },
              validate: validatePatientComponents,
            })}
          />
        </FormField>
      </div>

      <FormField label={t("insurance.claimForm.notes")} htmlFor="notes">
        <Textarea id="notes" rows={3} {...register("notes")} />
      </FormField>

      <div className="flex justify-end gap-2">
        <Button type="button" variant="outline" onClick={onCancel}>
          {t("common.cancel")}
        </Button>
        <Button type="submit" disabled={loading || policies.length === 0}>
          {loading ? t("insurance.claimForm.creating") : t("insurance.claimForm.create")}
        </Button>
      </div>
    </form>
  );
}

function defaultValues(): ClaimPayload {
  return {
    patientId: "",
    policyId: "",
    serviceDate: new Date().toISOString().slice(0, 10),
    billedAmount: 0,
    allowedAmount: 0,
    deductibleAmount: 0,
    copayAmount: 0,
    coinsuranceAmount: 0,
    status: "pending",
  };
}
