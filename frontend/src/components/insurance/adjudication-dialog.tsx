"use client";

import { AlertTriangle, CheckCircle2, MinusCircle, XCircle } from "lucide-react";
import * as React from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useI18n, type TranslationKey } from "@/i18n";
import { cn } from "@/lib/utils/cn";
import { formatCurrency } from "@/lib/utils/format";
import {
  type Claim,
  type ClaimStatus,
  type ClaimStatusPayload,
} from "@/types/insurance";

interface AdjudicationDialogProps {
  claim: Claim | null;
  /** The status the claim is moving TO. */
  nextStatus: ClaimStatus | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  loading?: boolean;
  onConfirm: (payload: ClaimStatusPayload) => Promise<void> | void;
}

const STATUS_META: Record<
  Exclude<ClaimStatus, "pending" | "submitted">,
  { titleKey: TranslationKey; verbKey: TranslationKey; icon: React.ElementType; tone: string }
> = {
  approved: {
    titleKey: "insurance.adjudication.approvedTitle",
    verbKey: "insurance.adjudication.approvedVerb",
    icon: CheckCircle2,
    tone: "text-success bg-success/10",
  },
  partially_approved: {
    titleKey: "insurance.adjudication.partialTitle",
    verbKey: "insurance.adjudication.partialVerb",
    icon: MinusCircle,
    tone: "text-warning bg-warning/10",
  },
  denied: {
    titleKey: "insurance.adjudication.deniedTitle",
    verbKey: "insurance.adjudication.deniedVerb",
    icon: XCircle,
    tone: "text-destructive bg-destructive/10",
  },
};

/**
 * Used when transitioning a claim into a paid / denied / partial state.
 * Captures the financial breakdown the backend needs to adjudicate and the
 * structured denial reason that replaces the old window.prompt() flow.
 */
export function AdjudicationDialog({
  claim,
  nextStatus,
  open,
  onOpenChange,
  loading,
  onConfirm,
}: AdjudicationDialogProps) {
  const { t } = useI18n();
  // Local state seeded from the claim on open so we don't fight controlled
  // inputs while the user types.
  const [allowed, setAllowed] = React.useState("");
  const [paid, setPaid] = React.useState("");
  const [deductible, setDeductible] = React.useState("");
  const [copay, setCopay] = React.useState("");
  const [coinsurance, setCoinsurance] = React.useState("");
  const [denialReason, setDenialReason] = React.useState("");
  const [notes, setNotes] = React.useState("");

  React.useEffect(() => {
    if (!open || !claim) return;
    setAllowed(formatNumber(claim.allowedAmount) || formatNumber(claim.billedAmount));
    setPaid(formatNumber(claim.payerPaidAmount));
    setDeductible(formatNumber(claim.deductibleAmount));
    setCopay(formatNumber(claim.copayAmount));
    setCoinsurance(formatNumber(claim.coinsuranceAmount));
    setDenialReason(claim.denialReason ?? "");
    setNotes(claim.notes ?? "");
  }, [open, claim]);

  if (!nextStatus || nextStatus === "pending" || nextStatus === "submitted") {
    return null;
  }

  if (!claim) return null;

  const meta = STATUS_META[nextStatus];
  const isDenial = nextStatus === "denied";
  const allowedN = toNumber(allowed);
  const paidN = toNumber(paid);
  const deductibleN = toNumber(deductible);
  const copayN = toNumber(copay);
  const coinsuranceN = toNumber(coinsurance);
  const patientTotal = deductibleN + copayN + coinsuranceN;
  const outstanding = Math.max(0, allowedN - paidN - patientTotal);

  // Validation: deny requires reason. Approval requires payer paid > 0.
  const reasonMissing = isDenial && denialReason.trim().length === 0;
  const paidExceedsAllowed = !isDenial && paidN > allowedN && allowedN > 0;
  const submitDisabled = loading || reasonMissing || paidExceedsAllowed;

  async function submit() {
    const payload: ClaimStatusPayload = {
      status: nextStatus!,
      notes: notes.trim() || undefined,
    };
    if (isDenial) {
      payload.denialReason = denialReason.trim();
    } else {
      payload.allowedAmount = allowedN;
      payload.payerPaidAmount = paidN;
      payload.deductibleAmount = deductibleN;
      payload.copayAmount = copayN;
      payload.coinsuranceAmount = coinsuranceN;
    }
    await onConfirm(payload);
  }

  const Icon = meta.icon;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-xl">
        <DialogHeader>
          <div className="flex items-start gap-3">
            <span
              className={cn(
                "mt-0.5 flex h-8 w-8 items-center justify-center rounded-full",
                meta.tone,
              )}
            >
              <Icon className="h-4 w-4" />
            </span>
            <div className="space-y-1">
              <DialogTitle>{t(meta.titleKey)}</DialogTitle>
              <DialogDescription>
                {t("common.claim")}{" "}
                <span className="font-mono">{claim.claimNumber}</span> ·{" "}
                {claim.patientName} · {claim.providerName}
              </DialogDescription>
            </div>
          </div>
        </DialogHeader>

        {/* Billed reference */}
        <div className="grid grid-cols-2 gap-2 rounded-md border border-border bg-surface-elevated p-3 text-xs sm:grid-cols-4">
          <Stat label={t("insurance.adjudication.billed")} value={formatCurrency(claim.billedAmount)} />
          <Stat
            label={t("insurance.adjudication.previouslyAllowed")}
            value={formatCurrency(claim.allowedAmount)}
          />
          <Stat
            label={t("insurance.adjudication.previouslyPaid")}
            value={formatCurrency(claim.payerPaidAmount)}
          />
          <Stat
            label={t("insurance.adjudication.patientResp")}
            value={formatCurrency(claim.patientResponsibilityAmount)}
          />
        </div>

        {isDenial ? (
          <div className="space-y-3">
            <FormField
              label={t("insurance.adjudication.denialReason")}
              htmlFor="denialReason"
              required
              error={reasonMissing ? t("insurance.adjudication.denialReasonRequired") : undefined}
              description={t("insurance.adjudication.denialReasonDesc")}
            >
              <Textarea
                id="denialReason"
                rows={3}
                autoFocus
                value={denialReason}
                onChange={(e) => setDenialReason(e.target.value)}
                placeholder={t("insurance.adjudication.denialReasonPlaceholder")}
              />
            </FormField>
            <FormField label={t("insurance.adjudication.internalNotes")} htmlFor="notes">
              <Input
                id="notes"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder={t("insurance.adjudication.optionalPlaceholder")}
              />
            </FormField>
          </div>
        ) : (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              <FormField
                label={t("insurance.adjudication.allowed")}
                htmlFor="allowed"
                required
                description={t("insurance.adjudication.allowedDesc")}
              >
                <Input
                  id="allowed"
                  type="number"
                  step="0.01"
                  min="0"
                  inputMode="decimal"
                  value={allowed}
                  onChange={(e) => setAllowed(e.target.value)}
                  autoFocus
                />
              </FormField>
              <FormField
                label={t("pages.insurance.payerPaid")}
                htmlFor="paid"
                required
                error={
                  paidExceedsAllowed
                    ? t("insurance.adjudication.paidExceedsAllowed")
                    : undefined
                }
              >
                <Input
                  id="paid"
                  type="number"
                  step="0.01"
                  min="0"
                  inputMode="decimal"
                  value={paid}
                  onChange={(e) => setPaid(e.target.value)}
                />
              </FormField>
              <FormField
                label={t("insurance.claimForm.deductible")}
                htmlFor="deductible"
                description={t("insurance.claimBreakdown.patientOwes")}
              >
                <Input
                  id="deductible"
                  type="number"
                  step="0.01"
                  min="0"
                  inputMode="decimal"
                  value={deductible}
                  onChange={(e) => setDeductible(e.target.value)}
                />
              </FormField>
              <FormField label={t("insurance.claimForm.copay")} htmlFor="copay">
                <Input
                  id="copay"
                  type="number"
                  step="0.01"
                  min="0"
                  inputMode="decimal"
                  value={copay}
                  onChange={(e) => setCopay(e.target.value)}
                />
              </FormField>
              <FormField label={t("insurance.claimForm.coinsurance")} htmlFor="coinsurance">
                <Input
                  id="coinsurance"
                  type="number"
                  step="0.01"
                  min="0"
                  inputMode="decimal"
                  value={coinsurance}
                  onChange={(e) => setCoinsurance(e.target.value)}
                />
              </FormField>
              <FormField label={t("insurance.adjudication.internalNotes")} htmlFor="notes-pay">
                <Input
                  id="notes-pay"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder={t("insurance.adjudication.optionalPlaceholder")}
                />
              </FormField>
            </div>

            {/* Live computed breakdown */}
            <div className="rounded-md border border-border bg-surface-elevated p-3 text-xs">
              <p className="mb-2 text-[10px] font-semibold uppercase tracking-widest text-muted-foreground">
                {t("insurance.adjudication.postingPreview")}
              </p>
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                <Stat label={t("insurance.adjudication.payerPays")} value={formatCurrency(paidN)} />
                <Stat
                  label={t("insurance.claimBreakdown.patientOwes")}
                  value={formatCurrency(patientTotal)}
                />
                <Stat
                  label={t("insurance.claimBreakdown.adjustment")}
                  value={formatCurrency(
                    Math.max(0, claim.billedAmount - allowedN),
                  )}
                />
                <Stat
                  label={t("insurance.claimBreakdown.outstanding")}
                  value={formatCurrency(outstanding)}
                  tone={outstanding > 0 ? "warning" : "success"}
                />
              </div>
            </div>
          </div>
        )}

        <DialogFooter className="gap-2 sm:gap-2">
          <Button
            variant="ghost"
            onClick={() => onOpenChange(false)}
            disabled={loading}
          >
            {t("common.cancel")}
          </Button>
          <Button
            variant={isDenial ? "destructive" : "default"}
            onClick={submit}
            disabled={submitDisabled}
            loading={loading}
          >
            {isDenial ? <AlertTriangle className="h-4 w-4" /> : <CheckCircle2 className="h-4 w-4" />}
            {t(meta.verbKey)}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function Stat({
  label,
  value,
  tone,
}: {
  label: string;
  value: string;
  tone?: "success" | "warning" | "destructive";
}) {
  return (
    <div className="flex flex-col">
      <span className="text-[10px] uppercase tracking-widest text-muted-foreground">
        {label}
      </span>
      <span
        className={cn(
          "font-mono text-sm tabular-nums",
          tone === "warning" && "text-warning",
          tone === "success" && "text-success",
          tone === "destructive" && "text-destructive",
        )}
      >
        {value}
      </span>
    </div>
  );
}

function formatNumber(n: number | undefined | null): string {
  if (!n || Number.isNaN(n)) return "";
  return n.toString();
}

function toNumber(s: string): number {
  if (!s) return 0;
  const n = Number(s);
  return Number.isFinite(n) ? Math.max(0, n) : 0;
}
