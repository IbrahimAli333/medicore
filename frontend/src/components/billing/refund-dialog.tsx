"use client";

import { Undo2 } from "lucide-react";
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
import { useI18n } from "@/i18n";
import { formatCurrency } from "@/lib/utils/format";

interface RefundDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** The payment row being refunded — used for labels and the max amount. */
  paymentLabel: string;
  /** Total amount eligible for refund (payment.amount − payment.refundedAmount). */
  maxAmount: number;
  loading?: boolean;
  onConfirm: (amount: number, reason: string) => Promise<void> | void;
}

/**
 * Partial / full refund dialog. Replaces a window.prompt() flow with a
 * proper validated amount input and optional reason field.
 */
export function RefundDialog({
  open,
  onOpenChange,
  paymentLabel,
  maxAmount,
  loading,
  onConfirm,
}: RefundDialogProps) {
  const { t } = useI18n();
  const [amount, setAmount] = React.useState("");
  const [reason, setReason] = React.useState("");

  React.useEffect(() => {
    if (!open) {
      setAmount("");
      setReason("");
      return;
    }
    setAmount(maxAmount > 0 ? String(maxAmount) : "");
  }, [open, maxAmount]);

  const amountN = Number(amount);
  const invalid =
    !Number.isFinite(amountN) ||
    amountN <= 0 ||
    amountN > maxAmount + 0.001;
  const disabled = loading || invalid;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <div className="flex items-start gap-3">
            <span className="mt-0.5 flex h-8 w-8 items-center justify-center rounded-full bg-warning/10 text-warning">
              <Undo2 className="h-4 w-4" />
            </span>
            <div className="space-y-1">
              <DialogTitle>{t("billing.refundDialog.title")}</DialogTitle>
              <DialogDescription>
                {paymentLabel} · {t("billing.refundDialog.upTo")}{" "}
                <span className="font-mono">{formatCurrency(maxAmount)}</span>
              </DialogDescription>
            </div>
          </div>
        </DialogHeader>
        <div className="space-y-3">
          <FormField
            label={t("billing.refundDialog.refundAmount")}
            required
            error={
              amount && invalid
                ? amountN > maxAmount
                  ? t("billing.refundDialog.cannotExceed", { amount: formatCurrency(maxAmount) })
                  : t("billing.refundDialog.positiveAmount")
                : undefined
            }
            description={t("billing.refundDialog.balanceAdjusted")}
          >
            <Input
              type="number"
              min="0.01"
              max={maxAmount}
              step="0.01"
              inputMode="decimal"
              value={amount}
              autoFocus
              onChange={(e) => setAmount(e.target.value)}
            />
          </FormField>
          <FormField label={t("billing.refundDialog.reason")} description={t("billing.refundDialog.auditTrail")}>
            <Textarea
              rows={2}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder={t("billing.refundDialog.reasonPlaceholder")}
            />
          </FormField>
        </div>
        <DialogFooter className="gap-2 sm:gap-2">
          <Button
            variant="ghost"
            onClick={() => onOpenChange(false)}
            disabled={loading}
          >
            {t("common.cancel")}
          </Button>
          <Button
            variant="destructive"
            onClick={() => onConfirm(amountN, reason.trim())}
            disabled={disabled}
            loading={loading}
          >
            <Undo2 className="h-4 w-4" /> {t("billing.refundDialog.refund")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
