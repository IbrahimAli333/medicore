"use client";

import { CheckCircle2, Send, Truck, XCircle } from "lucide-react";
import { useParams } from "next/navigation";
import * as React from "react";

import { CapabilityGate } from "@/components/auth/capability-gate";
import { MovementTypeBadge, TransferStatusBadge } from "@/components/inventory/inventory-badges";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { DataTable, type Column } from "@/components/shared/data-table";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { routes } from "@/config/routes";
import { useI18n, type TranslationKey } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import {
  useApproveInventoryStockTransfer,
  useCancelInventoryStockTransfer,
  useCompleteInventoryStockTransfer,
  useDispatchInventoryStockTransfer,
  useInventoryMovements,
  useInventoryTransfer,
  useRejectInventoryStockTransfer,
  useRequestInventoryStockTransfer,
} from "@/lib/hooks/use-inventory";
import { formatDate, formatDateTime } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import { type InventoryMovement } from "@/types/inventory";

type TransferAction = "request" | "approve" | "reject" | "dispatch" | "complete" | "cancel";

function ActionReasonDialog({
  open,
  onOpenChange,
  title,
  confirmLabel,
  loading,
  destructive,
  onConfirm,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  confirmLabel: string;
  loading?: boolean;
  destructive?: boolean;
  onConfirm: (payload: { reason?: string; comments?: string }) => void | Promise<void>;
}) {
  const { t } = useI18n();
  const [reason, setReason] = React.useState("");
  const [comments, setComments] = React.useState("");

  React.useEffect(() => {
    if (open) {
      setReason("");
      setComments("");
    }
  }, [open]);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader><DialogTitle>{title}</DialogTitle></DialogHeader>
        <div className="space-y-3">
          <div className="space-y-1.5">
            <Label>{t("pages.inventory.reason")}</Label>
            <Textarea value={reason} onChange={(event) => setReason(event.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label>{t("pages.inventory.comments")}</Label>
            <Textarea value={comments} onChange={(event) => setComments(event.target.value)} />
          </div>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>{t("common.cancel")}</Button>
          <Button variant={destructive ? "destructive" : "default"} loading={loading} onClick={() => onConfirm({ reason, comments })}>
            {confirmLabel}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export default function InventoryTransferDetailPage() {
  const { t } = useI18n();
  const params = useParams<{ id: string }>();
  const role = useAuthStore((state) => state.user?.role);
  const canManage = hasCapability(role, "INVENTORY_MANAGE");
  const transferQuery = useInventoryTransfer(params.id);
  const movementsQuery = useInventoryMovements({ referenceType: "inventory_transfer", referenceId: params.id, pageSize: 50 });
  const requestTransfer = useRequestInventoryStockTransfer();
  const approveTransfer = useApproveInventoryStockTransfer();
  const rejectTransfer = useRejectInventoryStockTransfer();
  const dispatchTransfer = useDispatchInventoryStockTransfer();
  const completeTransfer = useCompleteInventoryStockTransfer();
  const cancelTransfer = useCancelInventoryStockTransfer();
  const [confirmAction, setConfirmAction] = React.useState<TransferAction | null>(null);
  const [reasonAction, setReasonAction] = React.useState<TransferAction | null>(null);
  const transfer = transferQuery.data;

  const movementColumns = React.useMemo<Column<InventoryMovement>[]>(
    () => [
      { key: "type", header: t("pages.inventory.movement"), cell: (movement) => <MovementTypeBadge type={movement.movementType} /> },
      { key: "qty", header: t("pages.inventory.quantity"), cell: (movement) => <span className="tabular-nums">{movement.quantity}</span> },
      { key: "source", header: t("pages.inventory.source"), responsive: "md", cell: (movement) => movement.sourceLocationName ?? movement.sourceDepartmentName ?? "-" },
      { key: "destination", header: t("pages.inventory.destination"), responsive: "md", cell: (movement) => movement.destinationLocationName ?? movement.destinationDepartmentName ?? "-" },
      { key: "by", header: t("pages.inventory.performedBy"), responsive: "lg", cell: (movement) => movement.performedByName ?? "-" },
      { key: "at", header: t("pages.inventory.performedAt"), cell: (movement) => <span className="tabular-nums">{formatDateTime(movement.performedAt)}</span> },
    ],
    [t],
  );

  async function runAction(action: TransferAction, payload?: { reason?: string; comments?: string }) {
    try {
      if (action === "request") await requestTransfer.mutateAsync(params.id);
      if (action === "approve") await approveTransfer.mutateAsync(params.id);
      if (action === "reject") await rejectTransfer.mutateAsync({ id: params.id, payload });
      if (action === "dispatch") await dispatchTransfer.mutateAsync(params.id);
      if (action === "complete") await completeTransfer.mutateAsync(params.id);
      if (action === "cancel") await cancelTransfer.mutateAsync({ id: params.id, payload });
      toastSaved(t(`pages.inventory.transferAction.${action}` as TranslationKey));
      setConfirmAction(null);
      setReasonAction(null);
    } catch (error) {
      toastError(t("pages.inventory.transferActionError"), getApiErrorMessage(error));
    }
  }

  const isPending =
    requestTransfer.isPending ||
    approveTransfer.isPending ||
    rejectTransfer.isPending ||
    dispatchTransfer.isPending ||
    completeTransfer.isPending ||
    cancelTransfer.isPending;

  if (transferQuery.isError) {
    return <ErrorState description={getApiErrorMessage(transferQuery.error)} onRetry={() => transferQuery.refetch()} />;
  }

  return (
    <CapabilityGate capability="INVENTORY_VIEW">
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("pages.inventory.title"), href: routes.inventory.list },
          { label: t("pages.inventory.transfers"), href: routes.inventory.transfers },
          { label: transfer?.transferNumber ?? t("pages.inventory.transfer") },
        ]}
      />
      <PageHeader
        title={transfer?.transferNumber ?? t("pages.inventory.transfer")}
        description={transfer ? `${transfer.itemName} - ${transfer.fromLocationName} -> ${transfer.toLocationName}` : t("pages.inventory.transferDetailDesc")}
        actions={
          transfer ? (
            <div className="flex flex-wrap gap-2">
              {transfer.status === "draft" ? (
                <Button variant="outline" onClick={() => setConfirmAction("request")}><Send className="h-4 w-4" /> {t("pages.inventory.requestTransfer")}</Button>
              ) : null}
              {canManage && transfer.status === "requested" ? (
                <>
                  <Button variant="outline" onClick={() => setReasonAction("reject")}><XCircle className="h-4 w-4" /> {t("pages.inventory.reject")}</Button>
                  <Button onClick={() => setConfirmAction("approve")}><CheckCircle2 className="h-4 w-4" /> {t("pages.inventory.approve")}</Button>
                </>
              ) : null}
              {canManage && transfer.status === "approved" ? (
                <Button variant="outline" onClick={() => setConfirmAction("dispatch")}><Truck className="h-4 w-4" /> {t("pages.inventory.dispatch")}</Button>
              ) : null}
              {canManage && (transfer.status === "approved" || transfer.status === "in_transit") ? (
                <Button onClick={() => setConfirmAction("complete")}><CheckCircle2 className="h-4 w-4" /> {t("pages.inventory.completeTransfer")}</Button>
              ) : null}
              {!["completed", "rejected", "cancelled"].includes(transfer.status) ? (
                <Button variant="destructive" onClick={() => setReasonAction("cancel")}><XCircle className="h-4 w-4" /> {t("pages.inventory.cancelTransfer")}</Button>
              ) : null}
            </div>
          ) : undefined
        }
      />

      {transfer ? (
        <div className="grid gap-4 lg:grid-cols-[1fr_360px]">
          <Card>
            <CardHeader><CardTitle>{t("pages.inventory.transferWorkflow")}</CardTitle></CardHeader>
            <CardContent>
              <div className="grid gap-3 md:grid-cols-4">
                {[
                  { key: "requested", label: t("inventory.transferStatus.requested"), by: transfer.requestedByName, at: transfer.requestedAt },
                  { key: "approved", label: t("inventory.transferStatus.approved"), by: transfer.approvedByName, at: transfer.approvedAt },
                  { key: "in_transit", label: t("inventory.transferStatus.in_transit"), by: undefined, at: undefined },
                  { key: "completed", label: t("inventory.transferStatus.completed"), by: transfer.completedByName, at: transfer.completedAt },
                ].map((step) => {
                  const done =
                    step.key === "in_transit"
                      ? ["in_transit", "completed"].includes(transfer.status)
                      : Boolean(step.at) || transfer.status === step.key || (step.key === "requested" && transfer.status !== "draft");
                  return (
                    <div key={step.key} className={`rounded-md border px-3 py-2 ${done ? "border-primary/60 bg-primary/5" : "border-border bg-surface"}`}>
                      <p className="text-sm font-semibold">{step.label}</p>
                      <p className="text-xs text-muted-foreground">{step.by ?? "-"}</p>
                      <p className="text-xs tabular-nums text-muted-foreground">{step.at ? formatDateTime(step.at) : "-"}</p>
                    </div>
                  );
                })}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle>{t("pages.inventory.transferSummary")}</CardTitle></CardHeader>
            <CardContent className="space-y-3 text-sm">
              <div className="flex items-center justify-between gap-3">
                <span className="text-muted-foreground">{t("common.status")}</span>
                <TransferStatusBadge status={transfer.status} />
              </div>
              <div className="flex justify-between gap-3"><span className="text-muted-foreground">{t("pages.inventory.item")}</span><span className="text-right font-medium">{transfer.itemName}</span></div>
              <div className="flex justify-between gap-3"><span className="text-muted-foreground">{t("pages.inventory.quantity")}</span><span className="tabular-nums">{transfer.quantity}</span></div>
              <div className="flex justify-between gap-3"><span className="text-muted-foreground">{t("pages.inventory.fromLocation")}</span><span className="text-right">{transfer.fromLocationName}</span></div>
              <div className="flex justify-between gap-3"><span className="text-muted-foreground">{t("pages.inventory.toLocation")}</span><span className="text-right">{transfer.toLocationName}</span></div>
              <div className="flex justify-between gap-3"><span className="text-muted-foreground">{t("pages.inventory.lotBatch")}</span><span className="font-mono text-xs">{transfer.lotNumber ?? transfer.batchNumber ?? "-"}</span></div>
              <div className="flex justify-between gap-3"><span className="text-muted-foreground">{t("pages.inventory.expiration")}</span><span>{transfer.expirationDate ? formatDate(transfer.expirationDate) : "-"}</span></div>
              <div className="border-t border-border pt-3">
                <p className="text-xs font-medium uppercase text-muted-foreground">{t("pages.inventory.reason")}</p>
                <p className="mt-1">{transfer.reason}</p>
              </div>
              {transfer.comments ? (
                <div>
                  <p className="text-xs font-medium uppercase text-muted-foreground">{t("pages.inventory.comments")}</p>
                  <p className="mt-1">{transfer.comments}</p>
                </div>
              ) : null}
            </CardContent>
          </Card>

          <Card className="lg:col-span-2">
            <CardHeader><CardTitle>{t("pages.inventory.movementHistory")}</CardTitle></CardHeader>
            <CardContent>
              <DataTable
                columns={movementColumns}
                rows={movementsQuery.data?.data ?? []}
                rowKey={(movement) => movement.id}
                density="compact"
                stickyHeader
                isLoading={movementsQuery.isLoading}
                error={movementsQuery.isError ? { message: getApiErrorMessage(movementsQuery.error), onRetry: () => movementsQuery.refetch() } : null}
                emptyTitle={t("pages.inventory.noMovements")}
                emptyDescription={t("pages.inventory.noMovementsDesc")}
              />
            </CardContent>
          </Card>
        </div>
      ) : null}

      <ConfirmDialog
        open={Boolean(confirmAction)}
        onOpenChange={(open) => !open && setConfirmAction(null)}
        title={confirmAction ? t(`pages.inventory.confirm.${confirmAction}` as TranslationKey) : ""}
        confirmLabel={confirmAction ? t(`pages.inventory.action.${confirmAction}` as TranslationKey) : t("common.confirm")}
        loading={isPending}
        onConfirm={() => {
          if (confirmAction) return runAction(confirmAction);
          return undefined;
        }}
      />
      <ActionReasonDialog
        open={Boolean(reasonAction)}
        onOpenChange={(open) => !open && setReasonAction(null)}
        title={reasonAction ? t(`pages.inventory.confirm.${reasonAction}` as TranslationKey) : ""}
        confirmLabel={reasonAction ? t(`pages.inventory.action.${reasonAction}` as TranslationKey) : t("common.confirm")}
        destructive={reasonAction === "reject" || reasonAction === "cancel"}
        loading={isPending}
        onConfirm={(payload) => {
          if (reasonAction) return runAction(reasonAction, payload);
          return undefined;
        }}
      />
    </CapabilityGate>
  );
}
