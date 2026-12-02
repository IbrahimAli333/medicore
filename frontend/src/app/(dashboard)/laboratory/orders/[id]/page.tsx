"use client";

import {
  AlertTriangle,
  ArrowLeft,
  Ban,
  Beaker,
  ClipboardCheck,
  Stethoscope,
} from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";

import {
  CriticalAcknowledgeDialog,
  type CriticalAcknowledgePayload,
} from "@/components/laboratory/critical-acknowledge-dialog";
import {
  LabOrderStatusBadge,
  LabPriorityBadge,
  ResultFlagChip,
} from "@/components/laboratory/lab-badges";
import { PatientLabHistory } from "@/components/laboratory/patient-lab-history";
import { ResultEntry, type ResultEntryRow } from "@/components/laboratory/result-entry";
import { SpecimenTimeline } from "@/components/laboratory/specimen-timeline";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { PatientBanner } from "@/components/patients/patient-banner";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import {
  useAcknowledgeCriticalResult,
  useCancelLabOrder,
  useEnterLabResults,
  useLabOrder,
  usePatientLabHistory,
  useVerifyLabOrder,
} from "@/lib/hooks/use-laboratory";
import { usePatient } from "@/lib/hooks/use-patients";
import { formatDateTime, formatRelative } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { type LabOrder, type LabResult } from "@/types/laboratory";

export default function LabOrderDetailPage() {
  const { t } = useI18n();
  const params = useParams<{ id: string }>();
  const [cancelOpen, setCancelOpen] = useState(false);
  const [ackTarget, setAckTarget] = useState<LabResult | null>(null);
  const orderQuery = useLabOrder(params.id);
  const order = orderQuery.data;
  const patientQuery = usePatient(order?.patientId ?? "");
  const patientHistoryQuery = usePatientLabHistory(order?.patientId);
  const enterResults = useEnterLabResults();
  const verifyOrder = useVerifyLabOrder();
  const acknowledgeCritical = useAcknowledgeCriticalResult();
  const cancelLabOrder = useCancelLabOrder();

  if (orderQuery.isError) {
    return (
      <ErrorState
        title="Order not found"
        description={getApiErrorMessage(orderQuery.error)}
        onRetry={() => orderQuery.refetch()}
      />
    );
  }
  if (orderQuery.isLoading || !order) {
    return <Skeleton className="h-96" />;
  }

  // Snapshot the narrowed order so async callbacks below keep the type.
  const current: LabOrder = order;

  const readOnly =
    current.status === "resulted" || current.status === "cancelled";
  const allowCancel =
    current.status !== "resulted" && current.status !== "cancelled";

  async function saveDraft(rows: ResultEntryRow[]) {
    try {
      await enterResults.mutateAsync({
        id: current.id,
        results: rows
          .filter((row) => row.value.trim().length > 0)
          .map((row) => ({
            testCode: row.testCode,
            value: row.value,
          })),
      });
      toastSaved(
        `Saved ${rows.filter((r) => r.dirty && r.value).length} results`,
        `${current.orderNumber} marked pending verify`,
      );
    } catch (err) {
      toastError(
        "Couldn't save results",
        getApiErrorMessage(err),
      );
    }
  }

  async function verify(rows: ResultEntryRow[]) {
    try {
      await enterResults.mutateAsync({
        id: current.id,
        results: rows
          .filter((row) => row.value.trim().length > 0)
          .map((row) => ({
            testCode: row.testCode,
            value: row.value,
          })),
      });
      await verifyOrder.mutateAsync(current.id);
      toastSaved(`Released ${current.orderNumber}`, "Results posted to chart");
    } catch (err) {
      toastError(
        "Couldn't verify results",
        getApiErrorMessage(err),
      );
    }
  }

  function ackCriticalFromRow(row: ResultEntryRow) {
    setAckTarget(row.existing ?? {
      id: `r_new_${row.testCode}`,
      orderId: current.id,
      testCode: row.testCode,
      testName: row.test.name,
      value: row.value,
      unit: row.test.unit,
      flag: row.flag,
    } as LabResult);
  }

  async function commitAck(payload: CriticalAcknowledgePayload) {
    if (!ackTarget) return;
    if (ackTarget.id.startsWith("r_new_")) {
      toastError("Save result before acknowledgement", "Critical values must be saved before the acknowledgement can be audited.");
      return;
    }
    try {
      await acknowledgeCritical.mutateAsync({
        id: ackTarget.id,
        payload: { notifiedTo: payload.notifiedTo, notes: payload.notes },
      });
      toastSaved(`Acknowledged ${ackTarget.testName}`, `Called to ${payload.notifiedTo}`);
      setAckTarget(null);
    } catch (error) {
      toastError("Couldn't acknowledge critical value", getApiErrorMessage(error));
    }
  }

  async function cancelOrder() {
    try {
      await cancelLabOrder.mutateAsync({
        id: current.id,
        reason: "Cancelled from laboratory order detail",
      });
      toastSaved(`Cancelled ${current.orderNumber}`);
      setCancelOpen(false);
    } catch (error) {
      toastError("Couldn't cancel lab order", getApiErrorMessage(error));
    }
  }

  const unacknowledgedCritical = order.results.filter(
    (r) =>
      (r.flag === "critical_low" || r.flag === "critical_high") &&
      !r.criticalAck,
  );

  return (
    <>
      <Breadcrumbs
        items={[
          { label: "Home", href: routes.dashboard },
          { label: "Laboratory", href: routes.laboratory.list },
          { label: "Orders", href: routes.laboratory.orders },
          { label: order.orderNumber },
        ]}
      />
      <PageHeader
        title={`${order.orderNumber} · ${order.panelName}`}
        description={`${order.panelCode} · ${order.tests.length} test${order.tests.length === 1 ? "" : "s"} · ordered by ${order.orderedByName}`}
        actions={
          <>
            <LabPriorityBadge priority={order.priority} />
            <LabOrderStatusBadge status={order.status} />
            <Button variant="outline" size="sm" asChild>
              <Link href={routes.laboratory.orders}>
                <ArrowLeft className="h-4 w-4" /> Back to queue
              </Link>
            </Button>
            {allowCancel ? (
              <Button
                variant="outline"
                size="sm"
                className="text-destructive hover:text-destructive"
                onClick={() => setCancelOpen(true)}
              >
                <Ban className="h-4 w-4" /> Cancel order
              </Button>
            ) : null}
          </>
        }
      />

      {patientQuery.data ? (
        <PatientBanner
          patient={patientQuery.data}
          status={
            order.hasCriticalResult || unacknowledgedCritical.length > 0
              ? { label: "Critical value", tone: "destructive" }
              : order.priority === "stat"
              ? { label: "STAT order", tone: "warning" }
              : undefined
          }
        />
      ) : null}

      {unacknowledgedCritical.length > 0 ? (
        <Card className="border-2 border-destructive/50 bg-destructive/5">
          <CardContent className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center">
            <div className="flex items-start gap-3">
              <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-destructive/15 text-destructive ring-2 ring-destructive/30">
                <AlertTriangle className="h-4 w-4" />
              </span>
              <div>
                <p className="text-sm font-semibold text-destructive">
                  {unacknowledgedCritical.length} unacknowledged critical{" "}
                  {unacknowledgedCritical.length === 1 ? "value" : "values"}
                </p>
                <p className="text-xs text-muted-foreground">
                  Call the ordering clinician and record the read-back before
                  releasing the report.
                </p>
              </div>
            </div>
            <div className="ml-auto flex flex-wrap gap-2">
              {unacknowledgedCritical.map((r) => (
                <Button
                  key={r.testCode}
                  size="sm"
                  variant="outline"
                  className="border-destructive/40 text-destructive hover:bg-destructive/10"
                  onClick={() => setAckTarget(r)}
                >
                  {r.testCode}{" "}
                  <span className="ml-1 font-mono tabular-nums">
                    {r.value}
                    {r.unit ? ` ${r.unit}` : ""}
                  </span>
                  <ResultFlagChip flag={r.flag} compact className="ml-1" />
                </Button>
              ))}
            </div>
          </CardContent>
        </Card>
      ) : null}

      <Card>
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle>Specimen</CardTitle>
              <CardDescription>
                {order.specimen ? (
                  <>
                    <span className="font-mono">
                      {order.specimen.accessionNumber}
                    </span>
                    <span className="mx-2">·</span>
                    {order.specimen.type}
                    {order.specimen.container ? (
                      <span className="ml-1 text-muted-foreground">
                        · {order.specimen.container}
                      </span>
                    ) : null}
                  </>
                ) : (
                  "Awaiting collection."
                )}
              </CardDescription>
            </div>
            {order.specimen?.collectedByName ? (
              <span className="text-[11px] text-muted-foreground">
                Drawn by {order.specimen.collectedByName}
                {order.specimen.collectedAt ? (
                  <>
                    {" · "}
                    <span title={formatDateTime(order.specimen.collectedAt)}>
                      {formatRelative(order.specimen.collectedAt)}
                    </span>
                  </>
                ) : null}
              </span>
            ) : null}
          </div>
        </CardHeader>
        <CardContent>
          <SpecimenTimeline order={order} />
          {order.specimen?.conditions?.length ? (
            <p className="mt-3 rounded-md border border-warning/40 bg-warning/10 p-2 text-xs text-warning">
              <strong>Conditions:</strong>{" "}
              {order.specimen.conditions.join(", ")}
            </p>
          ) : null}
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between gap-2">
              <CardTitle className="flex items-center gap-2">
                <Beaker className="h-4 w-4 text-muted-foreground" />
                Results
              </CardTitle>
              {order.results.length > 0 && readOnly ? (
                <span className="text-[11px] text-muted-foreground">
                  Released {order.reportedAt ? formatRelative(order.reportedAt) : ""}
                </span>
              ) : null}
            </div>
            <CardDescription>
              {readOnly
                ? "Results have been verified and released to the chart."
                : "Enter values per analyte. The form flags out-of-range numbers as you type."}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ResultEntry
              tests={order.tests}
              initialResults={order.results}
              readOnly={readOnly}
              onSave={readOnly ? undefined : saveDraft}
              onVerify={readOnly ? undefined : verify}
              onAcknowledgeCritical={readOnly ? undefined : ackCriticalFromRow}
              saving={enterResults.isPending}
              verifying={verifyOrder.isPending}
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2">
              <ClipboardCheck className="h-4 w-4 text-muted-foreground" />
              Order context
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <Row label="Ordered by" value={order.orderedByName} />
            <Row label="Department" value={order.departmentName ?? "—"} />
            <Row
              label="Encounter"
              value={
                order.visitId ? (
                  <Link
                    href={routes.visits.detail(order.visitId)}
                    className="font-mono text-xs hover:underline"
                  >
                    {order.encounterNumber ?? order.visitId}
                  </Link>
                ) : (
                  "—"
                )
              }
            />
            <Row
              label="Requested"
              value={
                <span title={formatDateTime(order.requestedAt)}>
                  {formatRelative(order.requestedAt)}
                </span>
              }
            />
            <Row
              label="Collected"
              value={
                order.collectedAt ? (
                  <span title={formatDateTime(order.collectedAt)}>
                    {formatRelative(order.collectedAt)}
                  </span>
                ) : (
                  "Pending"
                )
              }
            />
            <Row
              label="Reported"
              value={
                order.reportedAt ? (
                  <span title={formatDateTime(order.reportedAt)}>
                    {formatRelative(order.reportedAt)}
                  </span>
                ) : (
                  "—"
                )
              }
            />
            {order.clinicalNote ? (
              <div className="mt-2 rounded-md border border-border bg-surface-elevated p-2 text-xs">
                <p className="mb-1 font-semibold uppercase tracking-widest text-muted-foreground">
                  Clinical note
                </p>
                <p>{order.clinicalNote}</p>
              </div>
            ) : null}
            <div className="pt-2">
              <Button
                asChild
                variant="outline"
                size="sm"
                className="w-full"
              >
                <Link href={routes.patients.chart(order.patientId, { tab: "labs", returnTo: routes.laboratory.orders })}>
                  <Stethoscope className="h-4 w-4" /> {t("patientChart.actions.openChart")}
                </Link>
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>

      <PatientLabHistory
        patientId={order.patientId}
        currentOrderId={order.id}
        orders={(patientHistoryQuery.data ?? []).filter((item) => item.id !== order.id)}
      />

      <ConfirmDialog
        open={cancelOpen}
        onOpenChange={setCancelOpen}
        title={`Cancel ${order.orderNumber}?`}
        description="The lab will stop processing this order. Any collected specimen must be discarded or reassigned per SOP. The action is audited."
        confirmLabel="Cancel order"
        cancelLabel="Keep order"
        destructive
        onConfirm={cancelOrder}
      />

      <CriticalAcknowledgeDialog
        open={Boolean(ackTarget)}
        onOpenChange={(open) => !open && setAckTarget(null)}
        target={
          ackTarget
            ? {
                testName: ackTarget.testName,
                value: ackTarget.value,
                unit: ackTarget.unit,
                flag: ackTarget.flag as "critical_low" | "critical_high",
                orderingProviderName: order.orderedByName,
                patientName: order.patientName,
              }
            : null
        }
        onConfirm={commitAck}
      />
    </>
  );
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-3 border-b border-border/40 pb-1.5 last:border-b-0 last:pb-0">
      <span className="text-xs uppercase tracking-wider text-muted-foreground">
        {label}
      </span>
      <span className="max-w-[60%] text-right text-sm">{value}</span>
    </div>
  );
}
