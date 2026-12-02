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
import { useI18n } from "@/i18n";
import {
  type InsurancePolicy,
  type InsurancePolicyPayload,
  type InsuranceProvider,
} from "@/types/insurance";
import { type Patient } from "@/types/patient";

interface PolicyFormProps {
  policy?: InsurancePolicy | null;
  patients: Patient[];
  providers: InsuranceProvider[];
  loading?: boolean;
  onCancel: () => void;
  onSubmit: (payload: InsurancePolicyPayload) => Promise<void>;
}

export function PolicyForm({
  policy,
  patients,
  providers,
  loading,
  onCancel,
  onSubmit,
}: PolicyFormProps) {
  const { t } = useI18n();
  const {
    register,
    handleSubmit,
    reset,
    setValue,
    watch,
    formState: { errors },
  } = useForm<InsurancePolicyPayload>({
    defaultValues: policyToValues(policy),
  });
  const coverageStart = watch("coverageStart");

  useEffect(() => {
    reset(policyToValues(policy));
  }, [policy, reset]);

  return (
    <form className="space-y-4" noValidate onSubmit={handleSubmit(onSubmit)}>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <FormField label={t("common.patient")} required error={errors.patientId?.message}>
          <Select
            value={watch("patientId") ?? ""}
            onValueChange={(value) => setValue("patientId", value, { shouldValidate: true })}
            disabled={Boolean(policy)}
          >
            <SelectTrigger>
              <SelectValue placeholder={t("insurance.policyForm.selectPatient")} />
            </SelectTrigger>
            <SelectContent>
              {patients.map((patient) => (
                <SelectItem key={patient.id} value={patient.id}>
                  {patient.firstName} {patient.lastName} · {t("common.mrn")} {patient.mrn}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <input
            type="hidden"
            {...register("patientId", { required: t("insurance.policyForm.patientRequired") })}
          />
        </FormField>
        <FormField label={t("insurance.provider")} required error={errors.providerId?.message}>
          <Select
            value={watch("providerId") ?? ""}
            onValueChange={(value) => setValue("providerId", value, { shouldValidate: true })}
          >
            <SelectTrigger>
              <SelectValue placeholder={t("insurance.policyForm.selectPayer")} />
            </SelectTrigger>
            <SelectContent>
              {providers.map((provider) => (
                <SelectItem key={provider.id} value={provider.id}>
                  {provider.name}
                  {provider.payerId ? ` · ${provider.payerId}` : ""}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <input
            type="hidden"
            {...register("providerId", { required: t("insurance.policyForm.providerRequired") })}
          />
        </FormField>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <FormField label={t("insurance.policyForm.planName")} htmlFor="planName" required error={errors.planName?.message}>
          <Input
            id="planName"
            {...register("planName", { required: t("insurance.policyForm.planNameRequired") })}
          />
        </FormField>
        <FormField label={t("insurance.policyForm.policyNumber")} htmlFor="policyNumber" required error={errors.policyNumber?.message}>
          <Input
            id="policyNumber"
            {...register("policyNumber", { required: t("insurance.policyForm.policyNumberRequired") })}
          />
        </FormField>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <FormField label={t("insurance.policyForm.groupNumber")} htmlFor="groupNumber">
          <Input id="groupNumber" {...register("groupNumber")} />
        </FormField>
        <FormField label={t("insurance.policyForm.subscriberRelationship")} htmlFor="subscriberRelationship">
          <Input id="subscriberRelationship" {...register("subscriberRelationship")} />
        </FormField>
      </div>

      <FormField label={t("insurance.policyForm.subscriberName")} htmlFor="subscriberName">
        <Input id="subscriberName" {...register("subscriberName")} />
      </FormField>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <FormField label={t("insurance.policyForm.coverageStart")} htmlFor="coverageStart" required error={errors.coverageStart?.message}>
          <Input
            id="coverageStart"
            type="date"
            {...register("coverageStart", { required: t("insurance.policyForm.coverageStartRequired") })}
          />
        </FormField>
        <FormField label={t("insurance.policyForm.coverageEnd")} htmlFor="coverageEnd" error={errors.coverageEnd?.message}>
          <Input
            id="coverageEnd"
            type="date"
            min={coverageStart || undefined}
            {...register("coverageEnd", {
              validate: (value) =>
                !value ||
                !coverageStart ||
                value >= coverageStart ||
                t("insurance.policyForm.coverageEndBeforeStart"),
            })}
          />
        </FormField>
        <FormField label={t("common.priority")}>
          <Select
            value={watch("isPrimary") === false ? "secondary" : "primary"}
            onValueChange={(value) => setValue("isPrimary", value === "primary")}
          >
            <SelectTrigger>
              <SelectValue placeholder={t("common.priority")} />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="primary">{t("insurance.policyForm.primary")}</SelectItem>
              <SelectItem value="secondary">{t("insurance.policyForm.secondary")}</SelectItem>
            </SelectContent>
          </Select>
        </FormField>
      </div>

      <FormField label={t("insurance.policyForm.policyStatus")}>
        <Select
          value={watch("status") ?? "active"}
          onValueChange={(value) =>
            setValue("status", value as InsurancePolicyPayload["status"])
          }
        >
          <SelectTrigger>
            <SelectValue placeholder={t("insurance.policyForm.policyStatus")} />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="active">{t("common.active")}</SelectItem>
            <SelectItem value="pending_verification">{t("insurance.policyForm.pendingVerification")}</SelectItem>
            <SelectItem value="inactive">{t("common.inactive")}</SelectItem>
            <SelectItem value="expired">{t("common.expired")}</SelectItem>
          </SelectContent>
        </Select>
      </FormField>

      <div className="flex justify-end gap-2">
        <Button type="button" variant="outline" onClick={onCancel}>
          {t("common.cancel")}
        </Button>
        <Button type="submit" disabled={loading || patients.length === 0 || providers.length === 0}>
          {loading ? t("insurance.policyForm.saving") : t("insurance.policyForm.save")}
        </Button>
      </div>
    </form>
  );
}

function policyToValues(policy?: InsurancePolicy | null): InsurancePolicyPayload {
  return {
    patientId: policy?.patientId ?? "",
    providerId: policy?.providerId ?? "",
    planName: policy?.planName ?? "",
    policyNumber: policy?.policyNumber ?? "",
    groupNumber: policy?.groupNumber ?? "",
    subscriberName: policy?.subscriberName ?? "",
    subscriberRelationship: policy?.subscriberRelationship ?? "",
    coverageStart: policy?.coverageStart ?? new Date().toISOString().slice(0, 10),
    coverageEnd: policy?.coverageEnd ?? "",
    isPrimary: policy?.isPrimary ?? true,
    status: policy?.status ?? "active",
  };
}
