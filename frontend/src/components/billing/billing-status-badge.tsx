import { Badge } from "@/components/ui/badge";
import { useI18n, type TranslationKey } from "@/i18n";
import { type InvoiceStatus, type PaymentMethod, type PaymentStatus } from "@/types/billing";

export const PAYMENT_METHOD_LABEL_KEY: Record<PaymentMethod, TranslationKey> = {
  cash: "billing.paymentForm.cash",
  card: "billing.paymentForm.card",
  bank_transfer: "billing.paymentForm.bankTransfer",
  check: "billing.paymentForm.check",
  insurance_remittance: "billing.paymentForm.insuranceRemittance",
  other: "common.other",
};

/** Localized payment method; values the UI does not know fall back to the raw code. */
export function paymentMethodLabel(method: string, t: (key: TranslationKey) => string): string {
  const key = PAYMENT_METHOD_LABEL_KEY[method as PaymentMethod];
  return key ? t(key) : method.replaceAll("_", " ");
}

const INVOICE_VARIANT: Record<InvoiceStatus, React.ComponentProps<typeof Badge>["variant"]> = {
  draft: "muted",
  issued: "default",
  partially_paid: "warning",
  paid: "success",
  voided: "destructive",
  refunded: "muted",
};

const INVOICE_LABEL_KEY: Record<InvoiceStatus, TranslationKey> = {
  draft: "common.draft",
  issued: "common.issued",
  partially_paid: "common.partiallyPaid",
  paid: "common.paid",
  voided: "common.voided",
  refunded: "common.refunded",
};

const PAYMENT_VARIANT: Record<PaymentStatus, React.ComponentProps<typeof Badge>["variant"]> = {
  posted: "success",
  voided: "destructive",
  partially_refunded: "warning",
  refunded: "muted",
};

const PAYMENT_LABEL_KEY: Record<PaymentStatus, TranslationKey> = {
  posted: "common.posted",
  voided: "common.voided",
  partially_refunded: "common.partiallyRefunded",
  refunded: "common.refunded",
};

export function InvoiceStatusBadge({ status }: { status: InvoiceStatus }) {
  const { t } = useI18n();
  return <Badge variant={INVOICE_VARIANT[status]}>{t(INVOICE_LABEL_KEY[status])}</Badge>;
}

export function PaymentStatusBadge({ status }: { status: PaymentStatus }) {
  const { t } = useI18n();
  return <Badge variant={PAYMENT_VARIANT[status]}>{t(PAYMENT_LABEL_KEY[status])}</Badge>;
}
