"use client";

import { Plus, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { useFieldArray, useForm } from "react-hook-form";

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
import { formatCurrency } from "@/lib/utils/format";
import { type BillingInvoiceFromVisitPayload, type BillingLineItemPayload, type BillingPriceOption } from "@/types/billing";
import { type Claim } from "@/types/insurance";
import { type Visit } from "@/types/visit";

interface InvoiceLineFormValues extends Omit<BillingLineItemPayload, "serviceCatalogItemId" | "tariffPlanId"> {
  priceOptionKey: string;
}

interface InvoiceFormValues extends Omit<BillingInvoiceFromVisitPayload, "lineItems"> {
  visitId: string;
  issueDate: string;
  lineItems: InvoiceLineFormValues[];
}

interface InvoiceFormProps {
  visits: Visit[];
  claims: Claim[];
  priceOptions: BillingPriceOption[];
  priceOptionsServiceDate?: string;
  pricesLoading?: boolean;
  pricesError?: string;
  loading?: boolean;
  onCancel: () => void;
  onLoadPriceOptions?: (serviceDate: string) => Promise<BillingPriceOption[]>;
  onRetryPrices?: () => void;
  onSubmit: (visitId: string, payload: BillingInvoiceFromVisitPayload) => Promise<void>;
}

export function InvoiceForm({
  visits,
  claims,
  priceOptions,
  priceOptionsServiceDate,
  pricesLoading,
  pricesError,
  loading,
  onCancel,
  onLoadPriceOptions,
  onRetryPrices,
  onSubmit,
}: InvoiceFormProps) {
  const { t } = useI18n();
  const [datedPriceOptions, setDatedPriceOptions] = useState<Record<string, BillingPriceOption[]>>({});
  const [datedPricesLoading, setDatedPricesLoading] = useState<Record<string, boolean>>({});
  const [datedPricesError, setDatedPricesError] = useState<Record<string, string | undefined>>({});
  const {
    control,
    register,
    handleSubmit,
    reset,
    setValue,
    watch,
    getValues,
    formState: { errors },
  } = useForm<InvoiceFormValues>({
    defaultValues: defaults(),
  });
  const { fields, append, remove } = useFieldArray({ control, name: "lineItems" });
  const visitId = watch("visitId");
  const watchedLineItems = watch("lineItems");
  const selectedVisit = visits.find((visit) => visit.id === visitId);
  const relatedClaims = selectedVisit
    ? claims.filter((claim) => claim.visitId === selectedVisit.id || claim.patientId === selectedVisit.patientId)
    : claims;

  function amountValue(value: unknown, fallback = 0): number {
    const amount = Number(value ?? fallback);
    return Number.isFinite(amount) ? amount : fallback;
  }

  function lineAmount(
    index: number,
    field: "quantity" | "insuranceResponsibilityAmount" | "patientResponsibilityAmount",
    fallback = 0,
  ): number {
    return amountValue(getValues(`lineItems.${index}.${field}`), fallback);
  }

  function lineTotal(index: number): number {
    return lineAmount(index, "quantity", 1) * (selectedPrice(index)?.unitPrice ?? 0);
  }

  function priceOptionsForDate(serviceDate: string): BillingPriceOption[] {
    if (!priceOptionsServiceDate || serviceDate === priceOptionsServiceDate) return priceOptions;
    return datedPriceOptions[serviceDate] ?? [];
  }

  function selectedPrice(index: number): BillingPriceOption | undefined {
    const item = getValues(`lineItems.${index}`);
    return priceOptionsForDate(item.serviceDate).find(
      (option) => `${option.catalogItemId}::${option.tariffPlanId}` === item.priceOptionKey,
    );
  }

  async function loadPriceOptionsForDate(index: number, serviceDate: string) {
    setValue(`lineItems.${index}.priceOptionKey`, "", { shouldValidate: false });
    if (
      !serviceDate ||
      !priceOptionsServiceDate ||
      serviceDate === priceOptionsServiceDate ||
      !onLoadPriceOptions ||
      datedPriceOptions[serviceDate]
    ) {
      return;
    }

    setDatedPricesLoading((current) => ({ ...current, [serviceDate]: true }));
    setDatedPricesError((current) => ({ ...current, [serviceDate]: undefined }));
    try {
      const options = await onLoadPriceOptions(serviceDate);
      setDatedPriceOptions((current) => ({ ...current, [serviceDate]: options }));
    } catch (error) {
      setDatedPricesError((current) => ({
        ...current,
        [serviceDate]: error instanceof Error ? error.message : t("billing.invoiceForm.tariffLoadFailed"),
      }));
    } finally {
      setDatedPricesLoading((current) => ({ ...current, [serviceDate]: false }));
    }
  }

  function validatePositiveLineAmount(value: unknown, message: string): true | string {
    const amount = Number(value);
    return (Number.isFinite(amount) && amount > 0) || message;
  }

  function validateResponsibilityAmount(index: number, value: unknown): true | string {
    const amount = amountValue(value);
    if (amount < 0) return t("billing.invoiceForm.amountNegative");
    return validateResponsibilitySplit(index);
  }

  function validateResponsibilitySplit(index: number): true | string {
    const total = lineTotal(index);
    const insurance = lineAmount(index, "insuranceResponsibilityAmount");
    const patient = lineAmount(index, "patientResponsibilityAmount");
    return insurance + patient <= total || t("billing.invoiceForm.responsibilityExceeds");
  }

  function validateDueDate(value: unknown): true | string {
    const dueDate = typeof value === "string" ? value : "";
    const issueDate = getValues("issueDate");
    return !dueDate || !issueDate || dueDate >= issueDate || t("billing.invoiceForm.dueBeforeIssue");
  }

  useEffect(() => {
    if (!visitId) return;
    fields.forEach((_item, index) => {
      setValue(`lineItems.${index}.visitId`, visitId);
    });
  }, [fields, setValue, visitId]);

  const linePricesUnavailable = watchedLineItems.some((item) =>
    Boolean(
      datedPricesLoading[item.serviceDate] ||
      datedPricesError[item.serviceDate] ||
      priceOptionsForDate(item.serviceDate).length === 0,
    ),
  );
  const usesInitialPriceDate = watchedLineItems.some(
    (item) => !priceOptionsServiceDate || item.serviceDate === priceOptionsServiceDate,
  );

  async function submit(values: InvoiceFormValues) {
    const payload: BillingInvoiceFromVisitPayload = {
      insuranceClaimId: values.insuranceClaimId || undefined,
      dueDate: values.dueDate || undefined,
      notes: values.notes,
      lineItems: values.lineItems.map((item) => {
        const option = priceOptionsForDate(item.serviceDate).find(
          (candidate) => `${candidate.catalogItemId}::${candidate.tariffPlanId}` === item.priceOptionKey,
        );
        if (!option) throw new Error(t("billing.invoiceForm.tariffUnavailable"));
        return {
          visitId: values.visitId,
          serviceDate: item.serviceDate,
          serviceCatalogItemId: option.catalogItemId,
          tariffPlanId: option.tariffPlanId,
          quantity: amountValue(item.quantity, 1),
          insuranceResponsibilityAmount: amountValue(item.insuranceResponsibilityAmount),
          patientResponsibilityAmount: amountValue(item.patientResponsibilityAmount),
        };
      }),
    };
    await onSubmit(values.visitId, payload);
    reset(defaults());
  }

  return (
    <form className="space-y-5" noValidate onSubmit={handleSubmit(submit)}>
      <FormField label={t("billing.invoiceForm.visit")} required error={errors.visitId?.message}>
        <Select
          value={visitId ?? ""}
          onValueChange={(value) => setValue("visitId", value, { shouldValidate: true })}
        >
          <SelectTrigger>
            <SelectValue placeholder={t("billing.invoiceForm.selectVisit")} />
          </SelectTrigger>
          <SelectContent>
            {visits.map((visit) => (
              <SelectItem key={visit.id} value={visit.id}>
                {visit.encounterNumber} · {visit.patientName} · {visit.departmentName}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <input type="hidden" {...register("visitId", { required: t("billing.invoiceForm.visitRequired") })} />
      </FormField>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <FormField label={t("billing.invoiceForm.linkedClaim")}>
          <Select
            value={watch("insuranceClaimId") ?? "none"}
            onValueChange={(value) =>
              setValue("insuranceClaimId", value === "none" ? undefined : value)
            }
          >
            <SelectTrigger>
              <SelectValue placeholder={t("billing.invoiceForm.optionalClaim")} />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="none">{t("pages.billing.noClaim")}</SelectItem>
              {relatedClaims.map((claim) => (
                <SelectItem key={claim.id} value={claim.id}>
                  {claim.claimNumber} · {claim.providerName}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </FormField>
        <FormField label={t("billing.invoiceForm.issueDate")} htmlFor="issueDate">
          <Input id="issueDate" type="date" readOnly {...register("issueDate")} />
        </FormField>
        <FormField label={t("billing.invoiceForm.dueDate")} htmlFor="dueDate" error={errors.dueDate?.message}>
          <Input id="dueDate" type="date" {...register("dueDate", { validate: validateDueDate })} />
        </FormField>
      </div>

      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <p className="text-sm font-medium">{t("billing.invoiceForm.lineItemsTitle")}</p>
          <Button type="button" size="sm" variant="outline" onClick={() => append(defaultLineItem(visitId))}>
            <Plus className="h-3.5 w-3.5" /> {t("billing.invoiceForm.addLine")}
          </Button>
        </div>
        {pricesLoading ? (
          <div className="rounded-lg border border-border bg-surface/40 p-3 text-sm text-muted-foreground" role="status">
            {t("billing.invoiceForm.loadingTariffs")}
          </div>
        ) : pricesError ? (
          <div className="rounded-lg border border-destructive/40 p-3 text-sm text-destructive" role="alert">
            <p>{t("billing.invoiceForm.tariffLoadFailed")}: {pricesError}</p>
            {onRetryPrices ? (
              <Button type="button" size="sm" variant="outline" className="mt-2" onClick={onRetryPrices}>
                {t("common.retry")}
              </Button>
            ) : null}
          </div>
        ) : priceOptions.length === 0 && usesInitialPriceDate ? (
          <div className="rounded-lg border border-warning/40 p-3 text-sm text-muted-foreground" role="status">
            {t("billing.invoiceForm.emptyTariffs")}
          </div>
        ) : null}
        {fields.map((field, index) => {
          const serviceDate = watch(`lineItems.${index}.serviceDate`) ?? "";
          const linePriceOptions = priceOptionsForDate(serviceDate);
          const linePricesLoading = Boolean(datedPricesLoading[serviceDate]);
          const linePricesError = datedPricesError[serviceDate];
          return (
            <div key={field.id} className="rounded-lg border border-border p-3">
              <input type="hidden" {...register(`lineItems.${index}.visitId`)} />
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <FormField label={t("billing.invoiceForm.catalogTariff")} required error={errors.lineItems?.[index]?.priceOptionKey?.message}>
                <Select
                  value={watch(`lineItems.${index}.priceOptionKey`) ?? ""}
                  disabled={pricesLoading || linePricesLoading || Boolean(pricesError) || Boolean(linePricesError)}
                  onValueChange={(value) =>
                    setValue(`lineItems.${index}.priceOptionKey`, value, { shouldValidate: true })
                  }
                >
                  <SelectTrigger>
                    <SelectValue placeholder={t("billing.invoiceForm.selectCatalogTariff")} />
                  </SelectTrigger>
                  <SelectContent>
                    {linePriceOptions.map((option) => (
                      <SelectItem
                        key={`${option.catalogItemId}-${option.tariffPlanId}`}
                        value={`${option.catalogItemId}::${option.tariffPlanId}`}
                      >
                        {option.catalogCode} · {option.catalogName} · {option.tariffName}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <input
                  type="hidden"
                  {...register(`lineItems.${index}.priceOptionKey`, {
                    required: t("billing.invoiceForm.catalogTariffRequired"),
                  })}
                />
              </FormField>
              <FormField label={t("billing.invoiceForm.serviceDate")} required error={errors.lineItems?.[index]?.serviceDate?.message}>
                <Input
                  type="date"
                  {...register(`lineItems.${index}.serviceDate`, {
                    required: t("billing.invoiceForm.serviceDateRequired"),
                    onChange: (event) => void loadPriceOptionsForDate(index, event.target.value),
                  })}
                />
              </FormField>
              <FormField label={t("billing.invoiceForm.unitPrice")}>
                <Input
                  aria-label={t("billing.invoiceForm.unitPrice")}
                  readOnly
                  value={selectedPrice(index) ? formatCurrency(selectedPrice(index)!.unitPrice, selectedPrice(index)!.currency) : "—"}
                />
              </FormField>
              </div>
              {linePricesLoading ? (
                <p className="mt-2 text-sm text-muted-foreground" role="status">
                  {t("billing.invoiceForm.loadingTariffs")}
                </p>
              ) : linePricesError ? (
                <p className="mt-2 text-sm text-destructive" role="alert">
                  {t("billing.invoiceForm.tariffLoadFailed")}: {linePricesError}
                </p>
              ) : priceOptionsServiceDate &&
                serviceDate !== priceOptionsServiceDate &&
                !pricesLoading &&
                !pricesError &&
                linePriceOptions.length === 0 ? (
                <p className="mt-2 text-sm text-muted-foreground" role="status">
                  {t("billing.invoiceForm.emptyTariffs")}
                </p>
              ) : null}
              <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-4">
              <FormField label={t("billing.invoiceForm.qty")} error={errors.lineItems?.[index]?.quantity?.message}>
                <Input
                  type="number"
                  min="0.01"
                  step="0.01"
                  {...register(`lineItems.${index}.quantity`, {
                    valueAsNumber: true,
                    validate: (value) =>
                      validatePositiveLineAmount(value, t("billing.invoiceForm.quantityGreaterThanZero")) === true
                        ? validateResponsibilitySplit(index)
                        : validatePositiveLineAmount(value, t("billing.invoiceForm.quantityGreaterThanZero")),
                  })}
                />
              </FormField>
              <FormField label={t("common.insurance")} error={errors.lineItems?.[index]?.insuranceResponsibilityAmount?.message}>
                <Input
                  type="number"
                  min="0"
                  step="0.01"
                  {...register(`lineItems.${index}.insuranceResponsibilityAmount`, {
                    valueAsNumber: true,
                    validate: (value) => validateResponsibilityAmount(index, value),
                  })}
                />
              </FormField>
              <FormField label={t("common.patient")} error={errors.lineItems?.[index]?.patientResponsibilityAmount?.message}>
                <Input
                  type="number"
                  min="0"
                  step="0.01"
                  {...register(`lineItems.${index}.patientResponsibilityAmount`, {
                    valueAsNumber: true,
                    validate: (value) => validateResponsibilityAmount(index, value),
                  })}
                />
              </FormField>
              </div>
              {fields.length > 1 ? (
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  className="mt-3 text-destructive hover:text-destructive"
                  onClick={() => remove(index)}
                >
                  <Trash2 className="h-3.5 w-3.5" /> {t("billing.invoiceForm.removeLine")}
                </Button>
              ) : null}
            </div>
          );
        })}
      </div>

      <FormField label={t("billing.invoiceForm.notes")} htmlFor="notes">
        <Textarea id="notes" rows={3} {...register("notes")} />
      </FormField>

      <div className="flex justify-end gap-2">
        <Button type="button" variant="outline" onClick={onCancel}>
          {t("common.cancel")}
        </Button>
        <Button
          type="submit"
          disabled={loading || pricesLoading || Boolean(pricesError) || linePricesUnavailable || visits.length === 0}
        >
          {loading ? t("billing.invoiceForm.creating") : t("pages.billing.createInvoice")}
        </Button>
      </div>
    </form>
  );
}

function defaults(): InvoiceFormValues {
  return {
    visitId: "",
    issueDate: todayDateInputValue(),
    dueDate: "",
    insuranceClaimId: undefined,
    notes: "",
    lineItems: [defaultLineItem("")],
  };
}

function todayDateInputValue(): string {
  const today = new Date();
  today.setMinutes(today.getMinutes() - today.getTimezoneOffset());
  return today.toISOString().slice(0, 10);
}

function defaultLineItem(visitId: string): InvoiceLineFormValues {
  return {
    visitId,
    serviceDate: todayDateInputValue(),
    priceOptionKey: "",
    quantity: 1,
    insuranceResponsibilityAmount: 0,
    patientResponsibilityAmount: 0,
  };
}
