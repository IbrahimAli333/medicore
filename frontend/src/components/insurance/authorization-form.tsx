"use client";

import { useEffect } from "react";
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
import {
  type InsuranceAuthorization,
  type InsuranceAuthorizationPayload,
  type InsurancePolicy,
} from "@/types/insurance";
import { type Visit } from "@/types/visit";

interface AuthorizationFormProps {
  policy: InsurancePolicy;
  authorization?: InsuranceAuthorization | null;
  appointments: Appointment[];
  visits: Visit[];
  loading?: boolean;
  onCancel: () => void;
  onSubmit: (payload: InsuranceAuthorizationPayload) => Promise<void>;
}

export function AuthorizationForm({
  policy,
  authorization,
  appointments,
  visits,
  loading,
  onCancel,
  onSubmit,
}: AuthorizationFormProps) {
  const { t } = useI18n();
  const {
    register,
    handleSubmit,
    reset,
    setValue,
    getValues,
    watch,
    formState: { errors },
  } = useForm<InsuranceAuthorizationPayload>({
    defaultValues: authorizationToValues(policy, authorization),
  });

  useEffect(() => {
    reset(authorizationToValues(policy, authorization));
  }, [authorization, policy, reset]);

  function validateApprovedAt(value: unknown): true | string {
    const approvedAt = typeof value === "string" ? value : "";
    const requestedAt = getValues("requestedAt");
    return (
      !approvedAt ||
      !requestedAt ||
      approvedAt >= requestedAt ||
      t("insurance.authorizationForm.approvedBeforeRequested")
    );
  }

  function validateExpiresAt(value: unknown): true | string {
    const expiresAt = typeof value === "string" ? value : "";
    const approvedAt = getValues("approvedAt");
    const requestedAt = getValues("requestedAt");
    if (expiresAt && approvedAt && expiresAt < approvedAt) {
      return t("insurance.authorizationForm.expiresBeforeApproved");
    }
    if (expiresAt && requestedAt && expiresAt < requestedAt) {
      return t("insurance.authorizationForm.expiresBeforeRequested");
    }
    return true;
  }

  return (
    <form className="space-y-4" noValidate onSubmit={handleSubmit(onSubmit)}>
      <div className="rounded-lg border border-border bg-muted/30 p-3 text-sm">
        <p className="font-medium">{policy.patientName}</p>
        <p className="text-xs text-muted-foreground">
          {t("common.mrn")} {policy.patientMrn} · {policy.providerName} · {policy.policyNumber}
        </p>
      </div>
      <input type="hidden" {...register("patientId")} />
      <input type="hidden" {...register("policyId")} />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <FormField label={t("insurance.authorizationForm.serviceType")} htmlFor="serviceType" required error={errors.serviceType?.message}>
          <Input
            id="serviceType"
            {...register("serviceType", { required: t("insurance.authorizationForm.serviceTypeRequired") })}
          />
        </FormField>
        <FormField label={t("insurance.authorizationForm.authorizationNumber")} htmlFor="authorizationNumber">
          <Input id="authorizationNumber" {...register("authorizationNumber")} />
        </FormField>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
        <FormField label={t("common.status")}>
          <Select
            value={watch("status") ?? "pending"}
            onValueChange={(value) =>
              setValue("status", value as InsuranceAuthorizationPayload["status"])
            }
          >
            <SelectTrigger>
              <SelectValue placeholder={t("common.status")} />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="pending">{t("insurance.authorizationForm.statusPending")}</SelectItem>
              <SelectItem value="approved">{t("insurance.authorizationForm.statusApproved")}</SelectItem>
              <SelectItem value="denied">{t("insurance.authorizationForm.statusDenied")}</SelectItem>
              <SelectItem value="expired">{t("common.expired")}</SelectItem>
              <SelectItem value="cancelled">{t("common.cancelled")}</SelectItem>
            </SelectContent>
          </Select>
        </FormField>
        <FormField label={t("insurance.authorizationForm.requestedAt")} htmlFor="requestedAt">
          <Input id="requestedAt" type="datetime-local" {...register("requestedAt")} />
        </FormField>
        <FormField label={t("insurance.authorizationForm.approvedAt")} htmlFor="approvedAt" error={errors.approvedAt?.message}>
          <Input
            id="approvedAt"
            type="datetime-local"
            {...register("approvedAt", { validate: validateApprovedAt })}
          />
        </FormField>
        <FormField label={t("insurance.authorizationForm.expiresAt")} htmlFor="expiresAt" error={errors.expiresAt?.message}>
          <Input
            id="expiresAt"
            type="datetime-local"
            {...register("expiresAt", { validate: validateExpiresAt })}
          />
        </FormField>
      </div>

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
              {appointments.map((appointment) => (
                <SelectItem key={appointment.id} value={appointment.id}>
                  {formatDate(appointment.startAt)} · {appointment.doctorName}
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
              {visits.map((visit) => (
                <SelectItem key={visit.id} value={visit.id}>
                  {visit.encounterNumber} · {visit.departmentName}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </FormField>
      </div>

      <FormField label={t("insurance.claimForm.notes")} htmlFor="notes">
        <Textarea id="notes" rows={3} {...register("notes")} />
      </FormField>

      <div className="flex justify-end gap-2">
        <Button type="button" variant="outline" onClick={onCancel}>
          {t("common.cancel")}
        </Button>
        <Button type="submit" disabled={loading}>
          {loading ? t("insurance.policyForm.saving") : t("insurance.authorizationForm.save")}
        </Button>
      </div>
    </form>
  );
}

function authorizationToValues(
  policy: InsurancePolicy,
  authorization?: InsuranceAuthorization | null,
): InsuranceAuthorizationPayload {
  return {
    policyId: policy.id,
    patientId: policy.patientId,
    appointmentId: authorization?.appointmentId ?? undefined,
    visitId: authorization?.visitId ?? undefined,
    authorizationNumber: authorization?.authorizationNumber ?? "",
    serviceType: authorization?.serviceType ?? "",
    status: authorization?.status ?? "pending",
    requestedAt: toDatetimeLocal(authorization?.requestedAt),
    approvedAt: toDatetimeLocal(authorization?.approvedAt),
    expiresAt: toDatetimeLocal(authorization?.expiresAt),
    notes: authorization?.notes ?? "",
  };
}

function toDatetimeLocal(value?: string): string | undefined {
  if (!value) return undefined;
  return value.slice(0, 16);
}
