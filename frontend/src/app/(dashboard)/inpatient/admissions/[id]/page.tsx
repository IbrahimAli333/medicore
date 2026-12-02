"use client";

import { ArrowLeft, ArrowLeftRight, ClipboardCheck, HeartPulse, PackageMinus, Plus, ShieldAlert, UserRoundPlus } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import * as React from "react";

import { CapabilityGate } from "@/components/auth/capability-gate";
import {
  AdmissionSourceBadge,
  AdmissionStatusBadge,
  CareTeamRoleBadge,
  InpatientFlags,
  InpatientTaskStatusBadge,
  PriorityBadge,
} from "@/components/inpatient/inpatient-badges";
import { MovementTimeline } from "@/components/inpatient/movement-timeline";
import {
  CareTeamAssignmentDialog,
  DischargeWorkflowDialog,
  InpatientTaskDialog,
  SupplyUsageDialog,
  TransferWorkflowDialog,
  VitalSignDialog,
} from "@/components/inpatient/workflow-dialogs";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { DataTable, type Column } from "@/components/shared/data-table";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { ROLES } from "@/lib/constants/roles";
import {
  useAddAdmissionCareTeam,
  useAdmissionCareTeam,
  useAdmissionMovements,
  useCompleteInpatientTask,
  useConsumeInpatientSupply,
  useCreateInpatientTask,
  useCreateInpatientVital,
  useDischargeInpatientAdmission,
  useEscalateInpatientIcu,
  useInpatientAdmission,
  useInpatientBeds,
  useInpatientMedicationQueue,
  useInpatientTaskQueue,
  useInpatientVitals,
  useMarkInpatientDeceased,
  useTransferInpatientAdmission,
} from "@/lib/hooks/use-inpatient";
import { useInventoryItems } from "@/lib/hooks/use-inventory";
import { useStaff } from "@/lib/hooks/use-staff";
import { formatDateTime, formatRelative } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import {
  type CareTeamAssignment,
  type InpatientAdmission,
  type InpatientMedicationQueueItem,
  type InpatientTask,
  type InpatientVitalSign,
} from "@/types/inpatient";

function locationSummary(admission: InpatientAdmission) {
  const ward = admission.currentWard?.name ?? admission.currentWardId?.slice(0, 8);
  const room = admission.currentRoom?.roomNumber ?? admission.currentRoomId?.slice(0, 8);
  const bed = admission.currentBed?.label ?? admission.currentBed?.bedNumber ?? admission.currentBedId?.slice(0, 8);
  return [ward, room, bed].filter(Boolean).join(" / ") || "-";
}

export default function InpatientAdmissionDetailPage() {
  const { t } = useI18n();
  const params = useParams<{ id: string }>();
  const admissionId = params.id;
  const role = useAuthStore((state) => state.user?.role);
  const canManage = hasCapability(role, "INPATIENT_MANAGE");

  const [transferOpen, setTransferOpen] = React.useState(false);
  const [icuOpen, setIcuOpen] = React.useState(false);
  const [dischargeOpen, setDischargeOpen] = React.useState(false);
  const [deceasedOpen, setDeceasedOpen] = React.useState(false);
  const [careTeamOpen, setCareTeamOpen] = React.useState(false);
  const [vitalsOpen, setVitalsOpen] = React.useState(false);
  const [taskOpen, setTaskOpen] = React.useState(false);
  const [supplyOpen, setSupplyOpen] = React.useState(false);

  const admissionQuery = useInpatientAdmission(admissionId);
  const movementsQuery = useAdmissionMovements(admissionId);
  const careTeamQuery = useAdmissionCareTeam(admissionId);
  const vitalsQuery = useInpatientVitals({ admissionId, pageSize: 25 });
  const tasksQuery = useInpatientTaskQueue({ admissionId, pageSize: 25 });
  const medicationQuery = useInpatientMedicationQueue({ admissionId, pageSize: 25 });
  const bedsQuery = useInpatientBeds({ pageSize: 200, availableOnly: true });
  const nursesQuery = useStaff({ pageSize: 200, role: ROLES.NURSE, status: "active" });
  const doctorsQuery = useStaff({ pageSize: 200, role: ROLES.DOCTOR, status: "active" });
  const itemsQuery = useInventoryItems({ pageSize: 200, isActive: true });

  const transferAdmission = useTransferInpatientAdmission();
  const icuEscalate = useEscalateInpatientIcu();
  const dischargeAdmission = useDischargeInpatientAdmission();
  const markDeceased = useMarkInpatientDeceased();
  const addCareTeam = useAddAdmissionCareTeam();
  const createVital = useCreateInpatientVital();
  const createTask = useCreateInpatientTask();
  const completeTask = useCompleteInpatientTask();
  const consumeSupply = useConsumeInpatientSupply();

  const admission = admissionQuery.data;
  const activeAdmission = admission?.status === "admitted" || admission?.status === "transferred";

  async function submitTransfer(id: string, payload: Parameters<typeof transferAdmission.mutateAsync>[0]["payload"]) {
    try {
      await transferAdmission.mutateAsync({ id, payload });
      toastSaved(t("pages.inpatient.transferCompleted"));
      setTransferOpen(false);
    } catch (error) {
      toastError(t("pages.inpatient.transferError"), getApiErrorMessage(error));
    }
  }

  async function submitIcu(_id: string, payload: Parameters<typeof transferAdmission.mutateAsync>[0]["payload"]) {
    try {
      await icuEscalate.mutateAsync({ id: admissionId, payload: { bedId: payload.bedId, reason: payload.reason, occurredAt: payload.occurredAt } });
      toastSaved(t("pages.inpatient.icuEscalated"));
      setIcuOpen(false);
    } catch (error) {
      toastError(t("pages.inpatient.transferError"), getApiErrorMessage(error));
    }
  }

  const taskColumns = React.useMemo<Column<InpatientTask>[]>(
    () => [
      { key: "priority", header: t("common.priority"), width: "110px", cell: (task) => <PriorityBadge priority={task.priority} /> },
      { key: "title", header: t("pages.inpatient.task"), cell: (task) => <span className="font-medium">{task.title}</span> },
      { key: "status", header: t("common.status"), cell: (task) => <InpatientTaskStatusBadge status={task.status} /> },
      { key: "assigned", header: t("pages.inpatient.assignedTo"), responsive: "md", cell: (task) => task.assignedTo?.fullName ?? "-" },
      { key: "due", header: t("pages.inpatient.dueAt"), responsive: "md", cell: (task) => task.dueAt ? formatRelative(task.dueAt) : "-" },
      { key: "actions", header: "", width: "90px", className: "text-right", cell: (task) => canManage && task.status !== "done" ? <Button size="sm" variant="outline" onClick={() => completeTask.mutate(task.id)}>{t("common.completed")}</Button> : null },
    ],
    [canManage, completeTask, t],
  );

  const vitalColumns = React.useMemo<Column<InpatientVitalSign>[]>(
    () => [
      { key: "time", header: t("pages.inpatient.recorded"), cell: (vital) => <span className="tabular-nums">{formatDateTime(vital.recordedAt)}</span> },
      { key: "temp", header: t("pages.inpatient.temperature"), cell: (vital) => vital.temperatureC ?? "-" },
      { key: "hr", header: t("pages.inpatient.heartRate"), cell: (vital) => vital.heartRate ?? "-" },
      { key: "bp", header: t("pages.inpatient.bp"), cell: (vital) => vital.systolicBp ? `${vital.systolicBp}/${vital.diastolicBp ?? "-"}` : "-" },
      { key: "spo2", header: t("pages.inpatient.oxygen"), responsive: "md", cell: (vital) => vital.oxygenSaturation ?? "-" },
      { key: "critical", header: t("common.critical"), cell: (vital) => vital.isCritical ? t("common.critical") : t("common.stable") },
    ],
    [t],
  );

  const medicationColumns = React.useMemo<Column<InpatientMedicationQueueItem>[]>(
    () => [
      { key: "priority", header: t("common.priority"), width: "110px", cell: (order) => <PriorityBadge priority={order.priority} /> },
      { key: "med", header: t("pages.inpatient.medication"), cell: (order) => <span className="font-medium">{order.medicationName}</span> },
      { key: "dose", header: t("pages.inpatient.dose"), cell: (order) => `${order.dose}${order.doseUnit ? ` ${order.doseUnit}` : ""} · ${order.frequency}` },
      { key: "due", header: t("pages.inpatient.dueAt"), responsive: "md", cell: (order) => order.nextDueAt ? formatRelative(order.nextDueAt) : "-" },
    ],
    [t],
  );

  const careTeamColumns = React.useMemo<Column<CareTeamAssignment>[]>(
    () => [
      { key: "role", header: t("pages.inpatient.careRole"), width: "150px", cell: (assignment) => <CareTeamRoleBadge role={assignment.role} /> },
      { key: "staff", header: t("pages.inpatient.staff"), cell: (assignment) => assignment.user?.fullName ?? assignment.staffProfile?.user?.fullName ?? "-" },
      { key: "shift", header: t("pages.inpatient.shift"), responsive: "md", cell: (assignment) => assignment.shiftStartAt ? `${formatDateTime(assignment.shiftStartAt)} - ${assignment.shiftEndAt ? formatDateTime(assignment.shiftEndAt) : ""}` : "-" },
      { key: "active", header: t("common.status"), cell: (assignment) => assignment.isActive ? t("common.active") : t("common.inactive") },
    ],
    [t],
  );

  if (admissionQuery.isLoading) {
    return <Skeleton className="h-96 w-full" />;
  }

  if (admissionQuery.isError || !admission) {
    return (
      <ErrorState
        title={t("pages.inpatient.loadError")}
        description={getApiErrorMessage(admissionQuery.error)}
        onRetry={() => admissionQuery.refetch()}
      />
    );
  }

  return (
    <CapabilityGate capability="INPATIENT_VIEW">
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("pages.inpatient.title"), href: routes.inpatient.list }, { label: admission.admissionNumber }]} />
      <PageHeader
        title={admission.admissionNumber}
        description={`${admission.patient ? `${admission.patient.firstName} ${admission.patient.lastName}` : admission.patientId} · ${locationSummary(admission)}`}
        actions={
          <>
            <Button asChild variant="outline"><Link href={routes.inpatient.list}><ArrowLeft className="h-4 w-4" /> {t("pages.inpatient.dashboard")}</Link></Button>
            {canManage && activeAdmission ? (
              <>
                <Button variant="outline" onClick={() => setTransferOpen(true)}><ArrowLeftRight className="h-4 w-4" /> {t("pages.inpatient.transferPatient")}</Button>
                <Button variant="outline" onClick={() => setIcuOpen(true)}><ShieldAlert className="h-4 w-4" /> {t("pages.inpatient.icuEscalation")}</Button>
                <Button onClick={() => setDischargeOpen(true)}><ClipboardCheck className="h-4 w-4" /> {t("pages.inpatient.dischargePatient")}</Button>
                <Button variant="destructive" onClick={() => setDeceasedOpen(true)}><ShieldAlert className="h-4 w-4" /> {t("pages.inpatient.markDeceased")}</Button>
              </>
            ) : null}
          </>
        }
      />

      <div className="grid gap-4 lg:grid-cols-4">
        <Card>
          <CardHeader><CardTitle>{t("common.status")}</CardTitle></CardHeader>
          <CardContent className="space-y-2">
            <AdmissionStatusBadge status={admission.status} />
            <AdmissionSourceBadge source={admission.admissionSource} />
            <InpatientFlags isIcu={admission.isIcu} isolation={admission.isolationRequired} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>{t("pages.inpatient.location")}</CardTitle></CardHeader>
          <CardContent className="text-sm">{locationSummary(admission)}</CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>{t("pages.inpatient.attending")}</CardTitle></CardHeader>
          <CardContent className="text-sm">{admission.attendingPhysician?.fullName ?? "-"}</CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>{t("pages.inpatient.primaryNurse")}</CardTitle></CardHeader>
          <CardContent className="text-sm">{admission.primaryNurse?.fullName ?? "-"}</CardContent>
        </Card>
      </div>

      <Tabs defaultValue="timeline">
        <TabsList className="flex-wrap">
          <TabsTrigger value="timeline">{t("pages.inpatient.timeline")}</TabsTrigger>
          <TabsTrigger value="team">{t("pages.inpatient.careTeam")}</TabsTrigger>
          <TabsTrigger value="tasks">{t("pages.inpatient.taskQueue")}</TabsTrigger>
          <TabsTrigger value="vitals">{t("pages.inpatient.vitals")}</TabsTrigger>
          <TabsTrigger value="medications">{t("pages.inpatient.medicationQueue")}</TabsTrigger>
        </TabsList>
        <TabsContent value="timeline">
          <MovementTimeline movements={movementsQuery.data ?? []} />
        </TabsContent>
        <TabsContent value="team" className="space-y-3">
          <CapabilityGate capability="INPATIENT_MANAGE" fallback="hide">
            <Button onClick={() => setCareTeamOpen(true)}><UserRoundPlus className="h-4 w-4" /> {t("pages.inpatient.assignCareTeam")}</Button>
          </CapabilityGate>
          <DataTable columns={careTeamColumns} rows={careTeamQuery.data ?? []} rowKey={(row) => row.id} isLoading={careTeamQuery.isLoading} emptyTitle={t("pages.inpatient.noCareTeam")} />
        </TabsContent>
        <TabsContent value="tasks" className="space-y-3">
          <CapabilityGate capability="INPATIENT_MANAGE" fallback="hide">
            <Button onClick={() => setTaskOpen(true)}><Plus className="h-4 w-4" /> {t("pages.inpatient.createTask")}</Button>
          </CapabilityGate>
          <DataTable columns={taskColumns} rows={tasksQuery.data?.data ?? []} rowKey={(row) => row.id} isLoading={tasksQuery.isLoading} emptyTitle={t("pages.inpatient.noTasks")} />
        </TabsContent>
        <TabsContent value="vitals" className="space-y-3">
          <CapabilityGate capability="INPATIENT_MANAGE" fallback="hide">
            <Button onClick={() => setVitalsOpen(true)}><HeartPulse className="h-4 w-4" /> {t("pages.inpatient.recordVitals")}</Button>
          </CapabilityGate>
          <DataTable columns={vitalColumns} rows={vitalsQuery.data?.data ?? []} rowKey={(row) => row.id} isLoading={vitalsQuery.isLoading} emptyTitle={t("pages.inpatient.noVitals")} />
        </TabsContent>
        <TabsContent value="medications" className="space-y-3">
          <CapabilityGate capability="INPATIENT_MANAGE" fallback="hide">
            <Button variant="outline" onClick={() => setSupplyOpen(true)}><PackageMinus className="h-4 w-4" /> {t("pages.inpatient.consumeSupply")}</Button>
          </CapabilityGate>
          <DataTable columns={medicationColumns} rows={medicationQuery.data?.data ?? []} rowKey={(row) => row.id} isLoading={medicationQuery.isLoading} emptyTitle={t("pages.inpatient.noMedications")} />
        </TabsContent>
      </Tabs>

      <TransferWorkflowDialog open={transferOpen} onOpenChange={setTransferOpen} admission={admission} beds={bedsQuery.data?.data ?? []} loading={transferAdmission.isPending} onConfirm={submitTransfer} />
      <TransferWorkflowDialog open={icuOpen} onOpenChange={setIcuOpen} admission={admission} beds={bedsQuery.data?.data ?? []} icuOnly loading={icuEscalate.isPending} onConfirm={submitIcu} />
      <DischargeWorkflowDialog open={dischargeOpen} onOpenChange={setDischargeOpen} loading={dischargeAdmission.isPending} onConfirm={async (payload) => {
        try {
          await dischargeAdmission.mutateAsync({ id: admissionId, payload });
          toastSaved(t("pages.inpatient.dischargeCompleted"));
          setDischargeOpen(false);
        } catch (error) {
          toastError(t("pages.inpatient.dischargeError"), getApiErrorMessage(error));
        }
      }} />
      <DischargeWorkflowDialog open={deceasedOpen} onOpenChange={setDeceasedOpen} deceased loading={markDeceased.isPending} onConfirm={async (payload) => {
        try {
          await markDeceased.mutateAsync({ id: admissionId, payload });
          toastSaved(t("pages.inpatient.deceasedRecorded"));
          setDeceasedOpen(false);
        } catch (error) {
          toastError(t("pages.inpatient.dischargeError"), getApiErrorMessage(error));
        }
      }} />
      <CareTeamAssignmentDialog open={careTeamOpen} onOpenChange={setCareTeamOpen} staff={[...(nursesQuery.data?.data ?? []), ...(doctorsQuery.data?.data ?? [])]} loading={addCareTeam.isPending} onConfirm={async (payload) => {
        try {
          await addCareTeam.mutateAsync({ admissionId, payload });
          toastSaved(t("pages.inpatient.careTeamAssigned"));
          setCareTeamOpen(false);
        } catch (error) {
          toastError(t("pages.inpatient.careTeamError"), getApiErrorMessage(error));
        }
      }} />
      <VitalSignDialog open={vitalsOpen} onOpenChange={setVitalsOpen} admissionId={admissionId} loading={createVital.isPending} onConfirm={async (payload) => {
        try {
          await createVital.mutateAsync(payload);
          toastSaved(t("pages.inpatient.vitalsRecorded"));
          setVitalsOpen(false);
        } catch (error) {
          toastError(t("pages.inpatient.vitalsError"), getApiErrorMessage(error));
        }
      }} />
      <InpatientTaskDialog open={taskOpen} onOpenChange={setTaskOpen} admissionId={admissionId} staff={[...(nursesQuery.data?.data ?? []), ...(doctorsQuery.data?.data ?? [])]} loading={createTask.isPending} onConfirm={async (payload) => {
        try {
          await createTask.mutateAsync(payload);
          toastSaved(t("pages.inpatient.taskCreated"));
          setTaskOpen(false);
        } catch (error) {
          toastError(t("pages.inpatient.taskError"), getApiErrorMessage(error));
        }
      }} />
      <SupplyUsageDialog open={supplyOpen} onOpenChange={setSupplyOpen} items={itemsQuery.data?.data ?? []} loading={consumeSupply.isPending} onConfirm={async (payload) => {
        try {
          await consumeSupply.mutateAsync({ admissionId, payload });
          toastSaved(t("pages.inpatient.supplyConsumed"));
          setSupplyOpen(false);
        } catch (error) {
          toastError(t("pages.inpatient.supplyError"), getApiErrorMessage(error));
        }
      }} />
    </CapabilityGate>
  );
}
