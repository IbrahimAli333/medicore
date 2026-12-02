"use client";

import {
  AlertTriangle,
  ArrowLeft,
  Ban,
  CalendarPlus,
  CheckCircle2,
  Play,
  UserCheck,
} from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import * as React from "react";

import { CriticalFindingDialog } from "@/components/imaging/critical-finding-dialog";
import {
  FindingSeverityChip,
  ImagingOrderStatusBadge,
  ImagingPriorityBadge,
  ModalityChip,
  ReportStatusBadge,
} from "@/components/imaging/imaging-badges";
import { PatientImagingHistory } from "@/components/imaging/patient-imaging-history";
import { ReportEditor } from "@/components/imaging/report-editor";
import { StudyTimeline } from "@/components/imaging/study-timeline";
import { StudyViewer } from "@/components/imaging/study-viewer";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { PatientBanner } from "@/components/patients/patient-banner";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { routes } from "@/config/routes";
import { getApiErrorMessage } from "@/lib/api/errors";
import {
  useAcknowledgeCriticalFinding,
  useCancelImagingOrder,
  useCheckInImagingOrder,
  useCompleteImagingStudy,
  useFinalizeImagingReport,
  useImagingOrder,
  usePatientImagingHistory,
  useRecordCriticalFinding,
  useSaveImagingReport,
  useScheduleImagingOrder,
  useStartImagingStudy,
} from "@/lib/hooks/use-imaging";
import { usePatient } from "@/lib/hooks/use-patients";
import { formatDateTime, formatRelative } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { type CriticalFinding, type ImagingReportPayload } from "@/types/imaging";

function toDatetimeLocal(value?: string) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function fromDatetimeLocal(value: string) {
  return new Date(value).toISOString();
}

export default function ImagingOrderDetailPage() {
  const params = useParams<{ id: string }>();
  const orderQuery = useImagingOrder(params.id);
  const order = orderQuery.data;
  const patientQuery = usePatient(order?.patientId ?? "");
  const historyQuery = usePatientImagingHistory(order?.patientId);
  const schedule = useScheduleImagingOrder();
  const checkIn = useCheckInImagingOrder();
  const startStudy = useStartImagingStudy();
  const completeStudy = useCompleteImagingStudy();
  const saveReport = useSaveImagingReport();
  const finalizeReport = useFinalizeImagingReport();
  const recordCritical = useRecordCriticalFinding();
  const acknowledgeCritical = useAcknowledgeCriticalFinding();
  const cancelOrder = useCancelImagingOrder();
  const [scheduleStart, setScheduleStart] = React.useState("");
  const [scheduleEnd, setScheduleEnd] = React.useState("");
  const [criticalOpen, setCriticalOpen] = React.useState(false);
  const [cancelOpen, setCancelOpen] = React.useState(false);

  React.useEffect(() => {
    if (order) {
      setScheduleStart(toDatetimeLocal(order.scheduledStartAt));
      setScheduleEnd(toDatetimeLocal(order.scheduledEndAt));
    }
  }, [order]);

  if (orderQuery.isError) {
    return (
      <ErrorState
        title="Imaging order not found"
        description={getApiErrorMessage(orderQuery.error)}
        onRetry={() => orderQuery.refetch()}
      />
    );
  }
  if (orderQuery.isLoading || !order) return <Skeleton className="h-96" />;

  // Snapshot the narrowed order so async callbacks below keep the type.
  const current = order;
  const unacknowledged = current.criticalFindings.filter((finding) => !finding.acknowledgedAt);
  const readOnlyReport = current.report?.status === "final" || current.status === "cancelled";

  async function submitSchedule() {
    if (!scheduleStart) {
      toastError("Schedule start required");
      return;
    }
    try {
      await schedule.mutateAsync({
        id: current.id,
        payload: {
          scheduledStartAt: fromDatetimeLocal(scheduleStart),
          scheduledEndAt: scheduleEnd ? fromDatetimeLocal(scheduleEnd) : undefined,
        },
      });
      toastSaved(`Scheduled ${current.orderNumber}`);
    } catch (error) {
      toastError("Couldn't schedule imaging order", getApiErrorMessage(error));
    }
  }

  async function runWorkflow(action: "check_in" | "start" | "complete") {
    try {
      if (action === "check_in") await checkIn.mutateAsync(current.id);
      if (action === "start") await startStudy.mutateAsync(current.id);
      if (action === "complete") await completeStudy.mutateAsync(current.id);
      toastSaved(`Updated ${current.orderNumber}`);
    } catch (error) {
      toastError("Couldn't update imaging workflow", getApiErrorMessage(error));
    }
  }

  async function saveReportDraft(payload: ImagingReportPayload) {
    try {
      await saveReport.mutateAsync({ id: current.id, payload });
      toastSaved(`Saved draft ${current.orderNumber}`);
    } catch (error) {
      toastError("Couldn't save report", getApiErrorMessage(error));
    }
  }

  async function finalize(payload: ImagingReportPayload) {
    try {
      await finalizeReport.mutateAsync({ id: current.id, payload });
      toastSaved(`Finalized ${current.orderNumber}`);
    } catch (error) {
      toastError("Couldn't finalize report", getApiErrorMessage(error));
    }
  }

  async function acknowledge(finding: CriticalFinding) {
    try {
      await acknowledgeCritical.mutateAsync({ id: finding.id, payload: { notes: "Read-back documented from order detail." } });
      toastSaved("Critical finding acknowledged");
    } catch (error) {
      toastError("Couldn't acknowledge critical finding", getApiErrorMessage(error));
    }
  }

  async function confirmCancel() {
    try {
      await cancelOrder.mutateAsync({ id: current.id, reason: "Cancelled from imaging order detail" });
      toastSaved(`Cancelled ${current.orderNumber}`);
      setCancelOpen(false);
    } catch (error) {
      toastError("Couldn't cancel order", getApiErrorMessage(error));
    }
  }

  return (
    <>
      <Breadcrumbs
        items={[
          { label: "Home", href: routes.dashboard },
          { label: "Imaging", href: routes.imaging.list },
          { label: "Orders", href: routes.imaging.orders },
          { label: order.orderNumber },
        ]}
      />
      <PageHeader
        title={`${order.orderNumber} · ${order.studyDescription}`}
        description={`${order.modalityName} · ${order.bodyPart} · ordered by ${order.orderingProviderName}`}
        actions={
          <>
            <ImagingPriorityBadge priority={order.priority} />
            <ModalityChip modality={order.modalityCode} />
            <ImagingOrderStatusBadge status={order.status} />
            <ReportStatusBadge status={order.report?.status} />
            <Button variant="outline" size="sm" asChild>
              <Link href={routes.imaging.orders}>
                <ArrowLeft className="h-4 w-4" />
                Back to queue
              </Link>
            </Button>
            {order.status !== "completed" && order.status !== "cancelled" ? (
              <Button variant="outline" size="sm" className="text-destructive hover:text-destructive" onClick={() => setCancelOpen(true)}>
                <Ban className="h-4 w-4" />
                Cancel
              </Button>
            ) : null}
          </>
        }
      />

      {patientQuery.data ? (
        <PatientBanner
          patient={patientQuery.data}
          status={
            unacknowledged.length > 0
              ? { label: "Critical finding", tone: "destructive" }
              : order.priority === "stat"
                ? { label: "STAT order", tone: "warning" }
                : undefined
          }
        />
      ) : null}

      {unacknowledged.length > 0 ? (
        <Card className="border-2 border-destructive/50 bg-destructive/5">
          <CardContent className="space-y-3 p-4">
            <div className="flex items-start gap-3">
              <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-destructive/15 text-destructive ring-2 ring-destructive/30">
                <AlertTriangle className="h-4 w-4" />
              </span>
              <div>
                <p className="text-sm font-semibold text-destructive">Critical finding callback required</p>
                <p className="text-xs text-muted-foreground">Acknowledge after the ordering clinician has been notified.</p>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              {unacknowledged.map((finding) => (
                <Button
                  key={finding.id}
                  variant="outline"
                  size="sm"
                  className="border-destructive/40 text-destructive hover:bg-destructive/10"
                  onClick={() => acknowledge(finding)}
                >
                  <FindingSeverityChip severity={finding.severity} />
                  <span className="max-w-[260px] truncate">{finding.finding}</span>
                </Button>
              ))}
            </div>
          </CardContent>
        </Card>
      ) : null}

      <StudyTimeline order={order} />

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_380px]">
        <div className="space-y-4">
          <StudyViewer order={order} />
          <ReportEditor
            report={order.report}
            readOnly={readOnlyReport}
            saving={saveReport.isPending}
            finalizing={finalizeReport.isPending}
            onSave={saveReportDraft}
            onFinalize={finalize}
          />
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle>Scheduling workflow</CardTitle>
              <CardDescription>Book or adjust the study slot.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="space-y-1">
                <Label htmlFor="schedule-start">Start</Label>
                <Input id="schedule-start" type="datetime-local" value={scheduleStart} onChange={(event) => setScheduleStart(event.target.value)} />
              </div>
              <div className="space-y-1">
                <Label htmlFor="schedule-end">End</Label>
                <Input id="schedule-end" type="datetime-local" value={scheduleEnd} onChange={(event) => setScheduleEnd(event.target.value)} />
              </div>
              <Button className="w-full" onClick={submitSchedule} disabled={schedule.isPending || order.status === "cancelled"} loading={schedule.isPending}>
                <CalendarPlus className="h-4 w-4" />
                Schedule
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle>Status pipeline</CardTitle>
              <CardDescription>Advance the live order status.</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-2">
              <Button variant="outline" onClick={() => runWorkflow("check_in")} disabled={order.status !== "scheduled"}>
                <UserCheck className="h-4 w-4" />
                Check in
              </Button>
              <Button variant="outline" onClick={() => runWorkflow("start")} disabled={order.status !== "checked_in"}>
                <Play className="h-4 w-4" />
                Start study
              </Button>
              <Button variant="outline" onClick={() => runWorkflow("complete")} disabled={order.status !== "in_progress"}>
                <CheckCircle2 className="h-4 w-4" />
                Complete study
              </Button>
              <Button variant="outline" className="border-destructive/40 text-destructive hover:bg-destructive/10" onClick={() => setCriticalOpen(true)} disabled={order.status === "cancelled"}>
                <AlertTriangle className="h-4 w-4" />
                Critical finding
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle>Order context</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              <Info label="Patient" value={`${order.patientName} / MRN ${order.patientMrn}`} />
              <Info label="Department" value={order.departmentName ?? "-"} />
              <Info label="Ordered" value={formatDateTime(order.orderedAt)} />
              <Info label="Scheduled" value={order.scheduledStartAt ? formatDateTime(order.scheduledStartAt) : "Unscheduled"} />
              <Info label="Radiologist" value={order.assignedRadiologistName ?? "Unassigned"} />
              <Info label="Technologist" value={order.technologistName ?? "Unassigned"} />
              <Info label="Completed" value={order.completedAt ? formatRelative(order.completedAt) : "-"} />
            </CardContent>
          </Card>
        </div>
      </div>

      <PatientImagingHistory
        patientId={order.patientId}
        currentOrderId={order.id}
        orders={historyQuery.data ?? []}
      />

      <CriticalFindingDialog
        open={criticalOpen}
        onOpenChange={setCriticalOpen}
        defaultNotifiedTo={order.orderingProviderName}
        loading={recordCritical.isPending}
        onConfirm={async (payload) => {
          try {
            await recordCritical.mutateAsync({ id: order.id, payload });
            toastSaved("Critical finding documented");
            setCriticalOpen(false);
          } catch (error) {
            toastError("Couldn't document critical finding", getApiErrorMessage(error));
          }
        }}
      />
      <ConfirmDialog
        open={cancelOpen}
        onOpenChange={setCancelOpen}
        title="Cancel imaging order?"
        description={`${order.orderNumber} will be removed from active radiology work queues.`}
        confirmLabel="Cancel order"
        destructive
        onConfirm={confirmCancel}
      />
    </>
  );
}

function Info({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-3 border-b border-border/70 py-1.5 last:border-b-0">
      <span className="text-xs text-muted-foreground">{label}</span>
      <span className="text-right text-xs font-medium">{value}</span>
    </div>
  );
}
