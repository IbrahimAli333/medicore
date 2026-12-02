"use client";

import { ArrowLeftRight, Bed, ClipboardCheck, Eye, HeartPulse, Plus, ShieldAlert, Stethoscope } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";

import { CapabilityGate } from "@/components/auth/capability-gate";
import {
  AdmissionSourceBadge,
  AdmissionStatusBadge,
  InpatientTaskStatusBadge,
  PriorityBadge,
  TransferRequestStatusBadge,
} from "@/components/inpatient/inpatient-badges";
import { AdmissionWorkflowDialog, DischargeWorkflowDialog, TransferWorkflowDialog } from "@/components/inpatient/workflow-dialogs";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { StatCard } from "@/components/dashboard/stat-card";
import { DataTable, type Column } from "@/components/shared/data-table";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { RowActions, type RowAction } from "@/components/shared/row-actions";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { ROLES } from "@/lib/constants/roles";
import { useDepartments } from "@/lib/hooks/use-departments";
import {
  useCancelInpatientTransferRequest,
  useCompleteInpatientTask,
  useCompleteInpatientTransferRequest,
  useCreateInpatientAdmission,
  useDischargeInpatientAdmission,
  useInpatientAdmissions,
  useInpatientBeds,
  useInpatientDashboard,
  useInpatientDischargeQueue,
  useInpatientMedicationQueue,
  useInpatientTaskQueue,
  useInpatientTransferQueue,
  useInpatientWards,
  useMarkInpatientDeceased,
  useTransferInpatientAdmission,
} from "@/lib/hooks/use-inpatient";
import { usePatients } from "@/lib/hooks/use-patients";
import { useStaff } from "@/lib/hooks/use-staff";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { cn } from "@/lib/utils/cn";
import { formatRelative } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import {
  type AdmissionStatus,
  type InpatientAdmission,
  type InpatientMedicationQueueItem,
  type InpatientTask,
  type InpatientTransferRequest,
} from "@/types/inpatient";

const STATUSES: AdmissionStatus[] = ["pending", "admitted", "transferred", "discharged", "deceased"];

function patientLabel(admission: InpatientAdmission) {
  return admission.patient
    ? `${admission.patient.firstName} ${admission.patient.lastName}`
    : admission.patientId.slice(0, 8);
}

function bedLabel(admission: InpatientAdmission) {
  const ward = admission.currentWard?.name ?? admission.currentWardId?.slice(0, 8);
  const room = admission.currentRoom?.roomNumber ?? admission.currentRoomId?.slice(0, 8);
  const bed = admission.currentBed?.label ?? admission.currentBed?.bedNumber ?? admission.currentBedId?.slice(0, 8);
  return [ward, room, bed].filter(Boolean).join(" / ") || "-";
}

export default function InpatientPage() {
  const { t } = useI18n();
  const router = useRouter();
  const role = useAuthStore((state) => state.user?.role);
  const canManage = hasCapability(role, "INPATIENT_MANAGE");
  const [filters, setFilters, resetFilters] = useUrlState({ search: "", status: "all", ward: "all" });
  const [page, setPage] = React.useState(1);
  const [admissionDialogOpen, setAdmissionDialogOpen] = React.useState(false);
  const [transferAdmission, setTransferAdmission] = React.useState<InpatientAdmission | null>(null);
  const [dischargeAdmission, setDischargeAdmission] = React.useState<InpatientAdmission | null>(null);
  const [deceasedAdmission, setDeceasedAdmission] = React.useState<InpatientAdmission | null>(null);

  const selectedWardId = filters.ward === "all" ? undefined : filters.ward;
  const dashboardQuery = useInpatientDashboard({ wardId: selectedWardId });
  const admissionsQuery = useInpatientAdmissions({
    page,
    pageSize: 25,
    search: filters.search,
    wardId: selectedWardId,
    status: filters.status === "all" ? undefined : (filters.status as AdmissionStatus),
  });
  const wardsQuery = useInpatientWards({ pageSize: 200, isActive: true });
  const bedsQuery = useInpatientBeds({ pageSize: 200 });
  const dischargeQueueQuery = useInpatientDischargeQueue({ pageSize: 10 });
  const transferQueueQuery = useInpatientTransferQueue({ pageSize: 10, status: "pending", wardId: selectedWardId });
  const medicationQueueQuery = useInpatientMedicationQueue({ pageSize: 10 });
  const taskQueueQuery = useInpatientTaskQueue({ pageSize: 10, status: "open" });
  const patientsQuery = usePatients({ pageSize: 200, status: "active" });
  const doctorsQuery = useStaff({ pageSize: 200, role: ROLES.DOCTOR, status: "active" });
  const nursesQuery = useStaff({ pageSize: 200, role: ROLES.NURSE, status: "active" });
  const departmentsQuery = useDepartments({ pageSize: 200, status: "active" });

  const createAdmission = useCreateInpatientAdmission();
  const transferAdmissionMutation = useTransferInpatientAdmission();
  const dischargeAdmissionMutation = useDischargeInpatientAdmission();
  const markDeceasedMutation = useMarkInpatientDeceased();
  const completeTransfer = useCompleteInpatientTransferRequest();
  const cancelTransfer = useCancelInpatientTransferRequest();
  const completeTask = useCompleteInpatientTask();

  const dashboard = dashboardQuery.data;
  const admissions = admissionsQuery.data?.data ?? [];
  const wards = wardsQuery.data?.data ?? [];
  const beds = bedsQuery.data?.data ?? [];

  async function submitAdmission(payload: Parameters<typeof createAdmission.mutateAsync>[0]) {
    try {
      const admission = await createAdmission.mutateAsync(payload);
      toastSaved(t("pages.inpatient.admissionCreated"));
      setAdmissionDialogOpen(false);
      router.push(routes.inpatient.admissionDetail(admission.id));
    } catch (error) {
      toastError(t("pages.inpatient.admissionSaveError"), getApiErrorMessage(error));
    }
  }

  async function submitTransfer(admissionId: string, payload: Parameters<typeof transferAdmissionMutation.mutateAsync>[0]["payload"]) {
    try {
      await transferAdmissionMutation.mutateAsync({ id: admissionId, payload });
      toastSaved(t("pages.inpatient.transferCompleted"));
      setTransferAdmission(null);
    } catch (error) {
      toastError(t("pages.inpatient.transferError"), getApiErrorMessage(error));
    }
  }

  async function submitDischarge(admission: InpatientAdmission, payload: Parameters<typeof dischargeAdmissionMutation.mutateAsync>[0]["payload"]) {
    try {
      await dischargeAdmissionMutation.mutateAsync({ id: admission.id, payload });
      toastSaved(t("pages.inpatient.dischargeCompleted"));
      setDischargeAdmission(null);
    } catch (error) {
      toastError(t("pages.inpatient.dischargeError"), getApiErrorMessage(error));
    }
  }

  async function submitDeceased(admission: InpatientAdmission, payload: Parameters<typeof markDeceasedMutation.mutateAsync>[0]["payload"]) {
    try {
      await markDeceasedMutation.mutateAsync({ id: admission.id, payload });
      toastSaved(t("pages.inpatient.deceasedRecorded"));
      setDeceasedAdmission(null);
    } catch (error) {
      toastError(t("pages.inpatient.dischargeError"), getApiErrorMessage(error));
    }
  }

  const admissionColumns = React.useMemo<Column<InpatientAdmission>[]>(
    () => [
      {
        key: "admission",
        header: t("pages.inpatient.admission"),
        cell: (admission) => (
          <Link href={routes.inpatient.admissionDetail(admission.id)} className="block min-w-0 hover:underline">
            <span className="font-mono text-xs font-medium">{admission.admissionNumber}</span>
            <span className="block text-[11px] text-muted-foreground">{formatRelative(admission.createdAt)}</span>
          </Link>
        ),
      },
      {
        key: "patient",
        header: t("pages.inpatient.patient"),
        cell: (admission) => (
          <Link href={routes.patients.detail(admission.patientId)} className="block min-w-0 hover:underline">
            <span className="font-medium">{patientLabel(admission)}</span>
            <span className="block text-[11px] text-muted-foreground">MRN {admission.patient?.mrn ?? "-"}</span>
          </Link>
        ),
      },
      { key: "status", header: t("common.status"), cell: (admission) => <AdmissionStatusBadge status={admission.status} /> },
      { key: "source", header: t("pages.inpatient.source"), responsive: "md", cell: (admission) => <AdmissionSourceBadge source={admission.admissionSource} /> },
      { key: "bed", header: t("pages.inpatient.location"), responsive: "md", cell: (admission) => <span className="text-xs">{bedLabel(admission)}</span> },
      { key: "attending", header: t("pages.inpatient.attending"), responsive: "lg", cell: (admission) => admission.attendingPhysician?.fullName ?? "-" },
      {
        key: "actions",
        header: "",
        width: "48px",
        className: "text-right",
        cell: (admission) => {
          const active = admission.status === "admitted" || admission.status === "transferred";
          const actions: RowAction[] = [
            { id: "open", label: t("common.open"), icon: Eye, onSelect: () => router.push(routes.inpatient.admissionDetail(admission.id)) },
          ];
          if (canManage && active) {
            actions.push(
              { id: "transfer", label: t("pages.inpatient.transferPatient"), icon: ArrowLeftRight, onSelect: () => setTransferAdmission(admission) },
              { id: "discharge", label: t("pages.inpatient.dischargePatient"), icon: ClipboardCheck, onSelect: () => setDischargeAdmission(admission) },
              { id: "deceased", label: t("pages.inpatient.markDeceased"), icon: ShieldAlert, destructive: true, onSelect: () => setDeceasedAdmission(admission) },
            );
          }
          return <RowActions actions={actions} />;
        },
      },
    ],
    [canManage, router, t],
  );

  const transferColumns = React.useMemo<Column<InpatientTransferRequest>[]>(
    () => [
      { key: "priority", header: t("common.priority"), width: "110px", cell: (request) => <PriorityBadge priority={request.priority} /> },
      {
        key: "patient",
        header: t("pages.inpatient.patient"),
        cell: (request) => (
          <Link href={routes.inpatient.admissionDetail(request.admissionId)} className="block min-w-0 hover:underline">
            <span className="font-medium">{request.admission ? patientLabel(request.admission) : request.patient?.lastName ?? request.patientId.slice(0, 8)}</span>
            <span className="block text-[11px] text-muted-foreground">{request.reason}</span>
          </Link>
        ),
      },
      { key: "status", header: t("common.status"), cell: (request) => <TransferRequestStatusBadge status={request.status} /> },
      { key: "requested", header: t("pages.inpatient.requested"), responsive: "lg", cell: (request) => formatRelative(request.requestedAt) },
      {
        key: "actions",
        header: "",
        width: "48px",
        className: "text-right",
        cell: (request) => (
          <RowActions
            actions={[
              { id: "open", label: t("common.open"), icon: Eye, onSelect: () => router.push(routes.inpatient.admissionDetail(request.admissionId)) },
              ...(canManage
                ? [
                    { id: "complete", label: t("pages.inpatient.completeTransfer"), icon: ClipboardCheck, onSelect: () => completeTransfer.mutate({ id: request.id, payload: { bedId: request.requestedBedId, reason: request.reason } }) },
                    { id: "cancel", label: t("common.cancel"), destructive: true, onSelect: () => cancelTransfer.mutate({ id: request.id, payload: { reason: t("pages.inpatient.cancelledFromDashboard") } }) },
                  ]
                : []),
            ]}
          />
        ),
      },
    ],
    [canManage, cancelTransfer, completeTransfer, router, t],
  );

  const medicationColumns = React.useMemo<Column<InpatientMedicationQueueItem>[]>(
    () => [
      { key: "priority", header: t("common.priority"), width: "110px", cell: (order) => <PriorityBadge priority={order.priority} /> },
      { key: "patient", header: t("pages.inpatient.patient"), cell: (order) => <span className="font-medium">{order.patientName}</span> },
      { key: "med", header: t("pages.inpatient.medication"), cell: (order) => <span>{order.medicationName} · {order.dose}{order.doseUnit ? ` ${order.doseUnit}` : ""}</span> },
      { key: "due", header: t("pages.inpatient.dueAt"), responsive: "md", cell: (order) => order.nextDueAt ? formatRelative(order.nextDueAt) : "-" },
    ],
    [t],
  );

  const taskColumns = React.useMemo<Column<InpatientTask>[]>(
    () => [
      { key: "priority", header: t("common.priority"), width: "110px", cell: (task) => <PriorityBadge priority={task.priority} /> },
      { key: "task", header: t("pages.inpatient.task"), cell: (task) => <span className="font-medium">{task.title}</span> },
      { key: "status", header: t("common.status"), cell: (task) => <InpatientTaskStatusBadge status={task.status} /> },
      { key: "due", header: t("pages.inpatient.dueAt"), responsive: "md", cell: (task) => task.dueAt ? formatRelative(task.dueAt) : "-" },
      { key: "actions", header: "", width: "48px", className: "text-right", cell: (task) => canManage ? <Button size="sm" variant="outline" onClick={() => completeTask.mutate(task.id)}>{t("common.completed")}</Button> : null },
    ],
    [canManage, completeTask, t],
  );

  return (
    <CapabilityGate capability="INPATIENT_VIEW">
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("pages.inpatient.title") }]} />
      <PageHeader
        title={t("pages.inpatient.title")}
        description={t("pages.inpatient.description")}
        actions={
          <>
            <Button asChild variant="outline"><Link href={routes.inpatient.bedBoard}><Bed className="h-4 w-4" /> {t("pages.inpatient.bedBoard")}</Link></Button>
            <CapabilityGate capability="INPATIENT_MANAGE" fallback="hide">
              <Button onClick={() => setAdmissionDialogOpen(true)}><Plus className="h-4 w-4" /> {t("pages.inpatient.admitPatient")}</Button>
            </CapabilityGate>
          </>
        }
      />

      {dashboardQuery.isError ? (
        <ErrorState title={t("pages.inpatient.loadError")} description={getApiErrorMessage(dashboardQuery.error)} onRetry={() => dashboardQuery.refetch()} />
      ) : (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          <StatCard label={t("pages.inpatient.activeAdmissions")} value={String(dashboard?.activeAdmissions ?? 0)} icon={Stethoscope} hint={t("pages.inpatient.activeAdmissionsHint")} />
          <StatCard label={t("pages.inpatient.occupancy")} value={`${Math.round(dashboard?.occupancy.occupancyRate ?? 0)}%`} icon={Bed} hint={`${dashboard?.occupancy.occupiedBeds ?? 0}/${dashboard?.occupancy.totalBeds ?? 0}`} />
          <StatCard label={t("pages.inpatient.transferQueue")} value={String(dashboard?.transferQueue ?? 0)} icon={ArrowLeftRight} hint={t("pages.inpatient.pendingTransfers")} />
          <StatCard label={t("pages.inpatient.criticalVitals")} value={String(dashboard?.criticalVitals ?? 0)} icon={HeartPulse} hint={t("pages.inpatient.lastCriticalVitals")} />
        </div>
      )}

      <div className="grid gap-4 xl:grid-cols-[1.6fr_1fr]">
        <div className="space-y-4">
          <FilterBar
            search={filters.search}
            onSearchChange={(search) => { setPage(1); setFilters({ search }); }}
            searchPlaceholder={t("pages.inpatient.search")}
            filters={[
              { id: "status", label: t("common.status"), options: STATUSES.map((status) => ({ value: status, label: t(`inpatient.admissionStatus.${status}` as never) })) },
              { id: "ward", label: t("pages.inpatient.ward"), options: wards.map((ward) => ({ value: ward.id, label: ward.name })) },
            ]}
            values={filters}
            onChange={(id, value) => { setPage(1); setFilters({ [id]: value } as never); }}
            onReset={() => { setPage(1); resetFilters(); }}
          />
          <DataTable
            columns={admissionColumns}
            rows={admissions}
            rowKey={(admission) => admission.id}
            onRowClick={(admission) => router.push(routes.inpatient.admissionDetail(admission.id))}
            isLoading={admissionsQuery.isLoading}
            error={admissionsQuery.isError ? { message: getApiErrorMessage(admissionsQuery.error), onRetry: () => admissionsQuery.refetch() } : null}
            emptyTitle={t("pages.inpatient.noAdmissions")}
            emptyDescription={t("pages.inpatient.noAdmissionsDesc")}
            page={page}
            pageSize={25}
            total={admissionsQuery.data?.total ?? 0}
            onPageChange={setPage}
          />
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader><CardTitle>{t("pages.inpatient.wardOccupancy")}</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              {(dashboard?.wardOccupancy ?? []).slice(0, 6).map((ward) => (
                <div key={ward.id} className="space-y-1">
                  <div className="flex items-center justify-between text-sm">
                    <span className="font-medium">{ward.name}</span>
                    <span className="text-xs text-muted-foreground">{ward.occupiedBeds}/{ward.totalBeds}</span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-muted">
                    <div
                      className={cn(
                        "h-full rounded-full bg-success",
                        ward.occupancyRate > 75 && "bg-warning",
                        ward.occupancyRate > 90 && "bg-destructive",
                      )}
                      style={{ width: `${Math.min(100, ward.occupancyRate)}%` }}
                    />
                  </div>
                </div>
              ))}
              {(dashboard?.wardOccupancy ?? []).length === 0 ? <EmptyState title={t("pages.inpatient.noWards")} description={t("pages.inpatient.noWardsDesc")} /> : null}
            </CardContent>
          </Card>
        </div>
      </div>

      <Tabs defaultValue="transfers">
        <TabsList>
          <TabsTrigger value="transfers">{t("pages.inpatient.transferQueue")}</TabsTrigger>
          <TabsTrigger value="discharges">{t("pages.inpatient.dischargeQueue")}</TabsTrigger>
          <TabsTrigger value="medications">{t("pages.inpatient.medicationQueue")}</TabsTrigger>
          <TabsTrigger value="tasks">{t("pages.inpatient.taskQueue")}</TabsTrigger>
        </TabsList>
        <TabsContent value="transfers">
          <DataTable columns={transferColumns} rows={transferQueueQuery.data?.data ?? []} rowKey={(row) => row.id} isLoading={transferQueueQuery.isLoading} emptyTitle={t("pages.inpatient.noTransfers")} />
        </TabsContent>
        <TabsContent value="discharges">
          <DataTable columns={admissionColumns} rows={dischargeQueueQuery.data?.data ?? []} rowKey={(row) => row.id} isLoading={dischargeQueueQuery.isLoading} emptyTitle={t("pages.inpatient.noDischarges")} />
        </TabsContent>
        <TabsContent value="medications">
          <DataTable columns={medicationColumns} rows={medicationQueueQuery.data?.data ?? []} rowKey={(row) => row.id} isLoading={medicationQueueQuery.isLoading} emptyTitle={t("pages.inpatient.noMedications")} />
        </TabsContent>
        <TabsContent value="tasks">
          <DataTable columns={taskColumns} rows={taskQueueQuery.data?.data ?? []} rowKey={(row) => row.id} isLoading={taskQueueQuery.isLoading} emptyTitle={t("pages.inpatient.noTasks")} />
        </TabsContent>
      </Tabs>

      <AdmissionWorkflowDialog
        open={admissionDialogOpen}
        onOpenChange={setAdmissionDialogOpen}
        patients={patientsQuery.data?.data ?? []}
        departments={departmentsQuery.data?.data ?? []}
        doctors={doctorsQuery.data?.data ?? []}
        nurses={nursesQuery.data?.data ?? []}
        wards={wards}
        beds={beds}
        loading={createAdmission.isPending}
        onConfirm={submitAdmission}
      />
      <TransferWorkflowDialog
        open={Boolean(transferAdmission)}
        onOpenChange={(open) => !open && setTransferAdmission(null)}
        admission={transferAdmission ?? undefined}
        beds={beds}
        loading={transferAdmissionMutation.isPending}
        onConfirm={submitTransfer}
      />
      <DischargeWorkflowDialog
        open={Boolean(dischargeAdmission)}
        onOpenChange={(open) => !open && setDischargeAdmission(null)}
        loading={dischargeAdmissionMutation.isPending}
        onConfirm={(payload) => {
          if (dischargeAdmission) return submitDischarge(dischargeAdmission, payload);
        }}
      />
      <DischargeWorkflowDialog
        open={Boolean(deceasedAdmission)}
        onOpenChange={(open) => !open && setDeceasedAdmission(null)}
        deceased
        loading={markDeceasedMutation.isPending}
        onConfirm={(payload) => {
          if (deceasedAdmission) return submitDeceased(deceasedAdmission, payload);
        }}
      />
    </CapabilityGate>
  );
}
