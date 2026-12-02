"use client";

import { useEffect } from "react";
import { useForm } from "react-hook-form";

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
import { type InsuranceProvider, type InsuranceProviderPayload } from "@/types/insurance";
import { Button } from "@/components/ui/button";

interface ProviderFormProps {
  provider?: InsuranceProvider | null;
  loading?: boolean;
  onCancel: () => void;
  onSubmit: (payload: InsuranceProviderPayload) => Promise<void>;
}

export function ProviderForm({ provider, loading, onCancel, onSubmit }: ProviderFormProps) {
  const { t } = useI18n();
  const {
    register,
    handleSubmit,
    reset,
    setValue,
    watch,
    formState: { errors },
  } = useForm<InsuranceProviderPayload>({
    defaultValues: providerToValues(provider),
  });

  useEffect(() => {
    reset(providerToValues(provider));
  }, [provider, reset]);

  return (
    <form className="space-y-4" onSubmit={handleSubmit(onSubmit)}>
      <FormField label={t("insurance.providerForm.name")} htmlFor="name" required error={errors.name?.message}>
        <Input
          id="name"
          {...register("name", { required: t("insurance.providerForm.nameRequired") })}
        />
      </FormField>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <FormField label={t("insurance.providerForm.payerId")} htmlFor="payerId">
          <Input id="payerId" {...register("payerId")} />
        </FormField>
        <FormField label={t("common.status")}>
          <Select
            value={watch("isActive") === false ? "inactive" : "active"}
            onValueChange={(value) => setValue("isActive", value === "active")}
          >
            <SelectTrigger>
              <SelectValue placeholder={t("common.status")} />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="active">{t("common.active")}</SelectItem>
              <SelectItem value="inactive">{t("common.inactive")}</SelectItem>
            </SelectContent>
          </Select>
        </FormField>
      </div>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <FormField label={t("insurance.providerForm.claimsEmail")} htmlFor="contactEmail">
          <Input id="contactEmail" type="email" {...register("contactEmail")} />
        </FormField>
        <FormField label={t("common.phone")} htmlFor="contactPhone">
          <Input id="contactPhone" {...register("contactPhone")} />
        </FormField>
      </div>
      <FormField label={t("insurance.providerForm.ediEndpoint")} htmlFor="ediEndpoint">
        <Input id="ediEndpoint" {...register("ediEndpoint")} />
      </FormField>
      <FormField label={t("common.address")} htmlFor="address">
        <Textarea id="address" rows={3} {...register("address")} />
      </FormField>
      <div className="flex justify-end gap-2">
        <Button type="button" variant="outline" onClick={onCancel}>
          {t("common.cancel")}
        </Button>
        <Button type="submit" disabled={loading}>
          {loading ? t("insurance.policyForm.saving") : t("insurance.providerForm.save")}
        </Button>
      </div>
    </form>
  );
}

function providerToValues(provider?: InsuranceProvider | null): InsuranceProviderPayload {
  return {
    name: provider?.name ?? "",
    payerId: provider?.payerId ?? "",
    contactEmail: provider?.contactEmail ?? "",
    contactPhone: provider?.contactPhone ?? "",
    address: provider?.address ?? "",
    ediEndpoint: provider?.ediEndpoint ?? "",
    isActive: provider?.isActive ?? true,
  };
}
