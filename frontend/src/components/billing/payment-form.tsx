"use client";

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
import { type BillingPaymentPayload, type PaymentMethod } from "@/types/billing";

interface PaymentFormProps {
  /** Outstanding patient balance; limits patient payments. */
  maxAmount: number;
  /** Outstanding insurance share; limits insurer remittances. */
  maxInsuranceAmount?: number;
  loading?: boolean;
  onCancel: () => void;
  onSubmit: (payload: BillingPaymentPayload) => Promise<void>;
}

export function PaymentForm({ maxAmount, maxInsuranceAmount = 0, loading, onCancel, onSubmit }: PaymentFormProps) {
  const { t } = useI18n();
  const {
    register,
    handleSubmit,
    setValue,
    watch,
    formState: { errors },
  } = useForm<BillingPaymentPayload>({
    defaultValues: {
      amount: maxAmount > 0 ? maxAmount : maxInsuranceAmount,
      paymentMethod: maxAmount > 0 ? "card" : "insurance_remittance",
      paymentReference: "",
      paidAt: new Date().toISOString().slice(0, 16),
      notes: "",
    },
  });

  const METHODS: Array<{ value: PaymentMethod; label: string }> = [
    { value: "cash", label: t("billing.paymentForm.cash") },
    { value: "card", label: t("billing.paymentForm.card") },
    { value: "bank_transfer", label: t("billing.paymentForm.bankTransfer") },
    { value: "check", label: t("billing.paymentForm.check") },
    { value: "insurance_remittance", label: t("billing.paymentForm.insuranceRemittance") },
    { value: "other", label: t("common.other") },
  ];

  const isRemittance = watch("paymentMethod") === "insurance_remittance";
  const limit = isRemittance ? maxInsuranceAmount : maxAmount;

  async function submit(values: BillingPaymentPayload) {
    await onSubmit({
      ...values,
      amount: Number(values.amount),
      paidAt: values.paidAt ? new Date(values.paidAt).toISOString() : undefined,
    });
  }

  return (
    <form className="space-y-4" noValidate onSubmit={handleSubmit(submit)}>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <FormField label={t("billing.paymentForm.amount")} htmlFor="amount" required error={errors.amount?.message}>
          <Input
            id="amount"
            type="number"
            min="0.01"
            max={Math.max(limit, 0.01)}
            step="0.01"
            {...register("amount", {
              valueAsNumber: true,
              required: t("billing.paymentForm.amountRequired"),
              min: { value: 0.01, message: t("billing.paymentForm.amountGreaterThanZero") },
              validate: (value) =>
                Number(value) <= limit ||
                t(isRemittance ? "billing.paymentForm.amountExceedsInsuranceShare" : "billing.paymentForm.amountExceedsBalance"),
            })}
          />
        </FormField>
        <FormField label={t("billing.paymentForm.paymentMethod")}>
          <Select
            value={watch("paymentMethod")}
            onValueChange={(value) => setValue("paymentMethod", value as PaymentMethod)}
          >
            <SelectTrigger>
              <SelectValue placeholder={t("billing.paymentForm.methodPlaceholder")} />
            </SelectTrigger>
            <SelectContent>
              {METHODS.map((method) => (
                <SelectItem key={method.value} value={method.value}>
                  {method.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </FormField>
      </div>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <FormField label={t("billing.paymentForm.reference")} htmlFor="paymentReference">
          <Input id="paymentReference" {...register("paymentReference")} />
        </FormField>
        <FormField label={t("billing.paymentForm.paidAt")} htmlFor="paidAt">
          <Input id="paidAt" type="datetime-local" {...register("paidAt")} />
        </FormField>
      </div>
      <FormField label={t("billing.paymentForm.notes")} htmlFor="notes">
        <Textarea id="notes" rows={3} {...register("notes")} />
      </FormField>
      <div className="flex justify-end gap-2">
        <Button type="button" variant="outline" onClick={onCancel}>
          {t("common.cancel")}
        </Button>
        <Button type="submit" disabled={loading || limit <= 0}>
          {loading ? t("billing.paymentForm.posting") : t("billing.paymentForm.postPayment")}
        </Button>
      </div>
    </form>
  );
}
