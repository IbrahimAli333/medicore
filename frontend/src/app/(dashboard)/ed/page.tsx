"use client";

import {
  AlertTriangle,
  Ambulance,
  ArrowRightLeft,
  Bed,
  ClipboardCheck,
  DoorOpen,
  FilePlus2,
  HeartPulse,
  RefreshCcw,
  ShieldAlert,
  Stethoscope,
  UserCheck,
  Users,
} from "lucide-react";
import Link from "next/link";
import * as React from "react";

import { CapabilityGate } from "@/components/auth/capability-gate";
import { StatCard } from "@/components/dashboard/stat-card";
import {
  EDAcuityBadge,
  EDArrivalBadge,
  EDFlagBadges,
  EDRoomStatusBadge,
  EDRoomTypeBadge,
  EDStatusBadge,
} from "@/components/emergency/ed-badges";
import { EDTimerWidget } from "@/components/emergency/timer-widget";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { DataTable, type Column } from "@/components/shared/data-table";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { RowActions, type RowAction } from "@/components/shared/row-actions";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { routes } from "@/config/routes";
import { useI18n, type TranslationKey } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { ROLES } from "@/lib/constants/roles";
import { useDepartments } from "@/lib/hooks/use-departments";
import {
  useAssignEDProvider,
  useAssignEDRoom,
  useCreateEDEncounter,
  useEDAcuityLevels,
  useEDEncounters,
  useEDRooms,
  useEDStaffOptions,
  useEmergencyDashboard,
  useRunEDEscalations,
  useSetEDDisposition,
  useTriageEDEncounter,
} from "@/lib/hooks/use-emergency";
import { usePatients } from "@/lib/hooks/use-patients";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { cn } from "@/lib/utils/cn";
import { formatRelative } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import { type ID } from "@/types/common";
import { type Department } from "@/types/department";
import {
  type EDAcuityLevel,
  type EDArrivalMode,
  type EDDisposition,
  type EDEncounter,
  type EDEncounterStatus,
  type EDQueueName,
  type EDRoom,
  type EDUserSummary,
} from "@/types/emergency";
import { type Patient } from "@/types/patient";

const NONE = "__none__";

const STATUS_FILTERS: EDEncounterStatus[] = [
  "waiting_triage",
  "in_triage",
  "waiting_provider",
  "with_provider",
  "lab_imaging_pending",
  "admission_pending",
  "discharge_pending",
];

const QUEUE_FILTERS: EDQueueName[] = [
  "waiting_room",
  "triage",
  "provider",
  "lab_imaging_pending",
  "admission",
  "discharge",
  "critical",
];

const ARRIVAL_FILTERS: EDArrivalMode[] = ["walk_in", "ambulance"];
const DISPOSITIONS: EDDisposition[] = [
  "discharge",
  "admit_inpatient",
  "transfer_icu",
  "transfer_or",
  "transfer_external",
  "left_without_being_seen",
];

const ROLE_BOARD_KEYS: Record<string, TranslationKey> = {
  triage_nurse: "ed.roleBoard.triage_nurse",
  ed_physician: "ed.roleBoard.ed_physician",
  charge_nurse: "ed.roleBoard.charge_nurse",
  ed_operations: "ed.roleBoard.ed_operations",
  ambulance_arrival: "ed.roleBoard.ambulance_arrival",
};

const QUEUE_KEYS: Record<EDQueueName, TranslationKey> = {
  waiting_room: "ed.queue.waiting_room",
  triage: "ed.queue.triage",
  provider: "ed.queue.provider",
  lab_imaging_pending: "ed.queue.lab_imaging_pending",
  admission: "ed.queue.admission",
  discharge: "ed.queue.discharge",
  critical: "ed.queue.critical",
};

function patientName(encounter: EDEncounter) {
  if (!encounter.patient) return encounter.patientId.slice(0, 8);
  return `${encounter.patient.firstName} ${encounter.patient.lastName}`;
}

function patientOptionLabel(patient: Patient) {
  return `${patient.lastName}, ${patient.firstName} - ${patient.mrn}`;
}

function staffName(staff: EDUserSummary) {
  return staff.fullName;
}

function roomLabel(room?: EDRoom) {
  if (!room) return "-";
  return [room.roomNumber, room.name].filter(Boolean).join(" / ");
}

function minuteValue(value: number | undefined) {
  return value == null ? "-" : `${value}m`;
}

export default function EmergencyDepartmentPage() {
  const { t, formatNumber } = useI18n();
  const role = useAuthStore((state) => state.user?.role);
  const canManage = hasCapability(role, "ED_MANAGE");
  const [filters, setFilters, resetFilters] = useUrlState({
    search: "",
    status: "all",
    queue: "all",
    acuity: "all",
    arrival: "all",
    department: "all",
  });
  const [page, setPage] = React.useState(1);
  const [arrivalOpen, setArrivalOpen] = React.useState(false);
  const [triageEncounter, setTriageEncounter] = React.useState<EDEncounter | null>(null);
  const [providerEncounter, setProviderEncounter] = React.useState<EDEncounter | null>(null);
  const [roomEncounter, setRoomEncounter] = React.useState<EDEncounter | null>(null);
  const [dispositionEncounter, setDispositionEncounter] = React.useState<EDEncounter | null>(null);

  const selectedDepartmentId = filters.department === "all" ? undefined : filters.department;
  const dashboardQuery = useEmergencyDashboard({ departmentId: selectedDepartmentId });
  const encountersQuery = useEDEncounters({
    page,
    pageSize: 25,
    search: filters.search,
    departmentId: selectedDepartmentId,
    status: filters.status === "all" ? undefined : (filters.status as EDEncounterStatus),
    queue: filters.queue === "all" ? undefined : (filters.queue as EDQueueName),
    acuityScore: filters.acuity === "all" ? undefined : Number(filters.acuity),
    arrivalMode: filters.arrival === "all" ? undefined : (filters.arrival as EDArrivalMode),
  });
  const roomsQuery = useEDRooms({ pageSize: 200, departmentId: selectedDepartmentId });
  const acuityQuery = useEDAcuityLevels();
  const patientsQuery = usePatients({ pageSize: 200, status: "active" });
  const departmentsQuery = useDepartments({ pageSize: 200, status: "active" });
  const staffOptionsQuery = useEDStaffOptions({ departmentId: selectedDepartmentId });

  const createEncounter = useCreateEDEncounter();
  const triageMutation = useTriageEDEncounter();
  const assignProvider = useAssignEDProvider();
  const assignRoom = useAssignEDRoom();
  const setDisposition = useSetEDDisposition();
  const runEscalationChecks = useRunEDEscalations();

  const dashboard = dashboardQuery.data;
  const encounters = encountersQuery.data?.data ?? [];
  const rooms = roomsQuery.data?.data ?? dashboard?.rooms ?? [];
  const acuityLevels = acuityQuery.data ?? dashboard?.acuityLevels ?? [];
  const patients = patientsQuery.data?.data ?? [];
  const departments = departmentsQuery.data?.data ?? [];
  const edDepartments = departments.filter((department) => department.careSetting === "emergency");
  const departmentOptions = edDepartments.length > 0 ? edDepartments : departments;
  const staffOptions = staffOptionsQuery.data ?? [];
  const doctors = staffOptions.filter((staff) => staff.role === ROLES.DOCTOR);
  const nurses = staffOptions.filter((staff) => staff.role === ROLES.NURSE);
  const criticalRows = dashboard?.queues.criticalPatientQueue ?? [];
  const criticalSignalCount = criticalRows.length + (dashboard?.escalations.length ?? 0);
  const roleBoardKey = ROLE_BOARD_KEYS[dashboard?.roleBoard ?? ""] ?? "ed.roleBoard.ed_operations";

  React.useEffect(() => {
    setPage(1);
  }, [filters.search, filters.status, filters.queue, filters.acuity, filters.arrival, filters.department]);

  async function runEscalations() {
    try {
      await runEscalationChecks.mutateAsync();
      toastSaved(t("pages.ed.escalationsRun"));
    } catch (error) {
      toastError(t("pages.ed.escalationsError"), getApiErrorMessage(error));
    }
  }

  const columns = React.useMemo<Column<EDEncounter>[]>(
    () => [
      {
        key: "encounter",
        header: t("pages.ed.encounter"),
        width: "160px",
        sortAccessor: (row) => row.arrivedAt,
        cell: (encounter) => (
          <div className="min-w-0">
            <span className="block font-mono text-xs font-medium">{encounter.encounterNumber}</span>
            <span className="block text-[11px] text-muted-foreground">{formatRelative(encounter.arrivedAt)}</span>
          </div>
        ),
      },
      {
        key: "patient",
        header: t("pages.ed.patient"),
        cell: (encounter) => (
          <Link href={routes.patients.detail(encounter.patientId)} className="block min-w-[11rem] hover:underline">
            <span className="block truncate font-medium">{patientName(encounter)}</span>
            <span className="block text-[11px] text-muted-foreground">
              {t("pages.ed.mrn")} {encounter.patient?.mrn ?? "-"}
            </span>
            <EDFlagBadges encounter={encounter} />
          </Link>
        ),
      },
      {
        key: "acuity",
        header: t("pages.ed.acuity"),
        width: "120px",
        sortAccessor: (row) => row.acuityScore ?? 99,
        cell: (encounter) => <EDAcuityBadge score={encounter.acuityScore} label={encounter.acuityLevel?.name} />,
      },
      {
        key: "status",
        header: t("common.status"),
        width: "150px",
        cell: (encounter) => <EDStatusBadge status={encounter.status} />,
      },
      {
        key: "arrival",
        header: t("pages.ed.arrivalMode"),
        responsive: "md",
        cell: (encounter) => (
          <span className="inline-flex flex-col items-start gap-1">
            <EDArrivalBadge mode={encounter.arrivalMode} />
            {encounter.ambulanceUnit ? (
              <span className="text-[11px] text-muted-foreground">{encounter.ambulanceUnit}</span>
            ) : null}
          </span>
        ),
      },
      {
        key: "timers",
        header: t("pages.ed.timers"),
        responsive: "lg",
        cell: (encounter) => <EDTimerWidget timer={encounter.timerSummary} />,
      },
      {
        key: "location",
        header: t("pages.ed.location"),
        responsive: "md",
        cell: (encounter) => (
          <div className="min-w-[9rem] text-xs">
            <span className="block font-medium">{roomLabel(encounter.room)}</span>
            <span className="block truncate text-muted-foreground">
              {encounter.assignedProvider?.fullName ?? t("pages.ed.noProvider")}
            </span>
          </div>
        ),
      },
      {
        key: "complaint",
        header: t("pages.ed.chiefComplaint"),
        responsive: "lg",
        cell: (encounter) => <span className="line-clamp-2 min-w-[12rem] text-xs">{encounter.chiefComplaint}</span>,
      },
      {
        key: "actions",
        header: "",
        width: "48px",
        className: "text-right",
        cell: (encounter) => {
          const actions: (RowAction | "separator")[] = [
            { id: "open", label: t("pages.ed.actions.openChart"), icon: UserCheck, href: routes.patients.detail(encounter.patientId) },
          ];
          if (canManage) {
            actions.push(
              { id: "triage", label: t("pages.ed.actions.triage"), icon: ClipboardCheck, onSelect: () => setTriageEncounter(encounter) },
              { id: "provider", label: t("pages.ed.actions.assignProvider"), icon: Stethoscope, onSelect: () => setProviderEncounter(encounter) },
              { id: "room", label: t("pages.ed.actions.assignRoom"), icon: Bed, onSelect: () => setRoomEncounter(encounter) },
              "separator",
              { id: "disposition", label: t("pages.ed.actions.disposition"), icon: ArrowRightLeft, onSelect: () => setDispositionEncounter(encounter) },
            );
          }
          return <RowActions actions={actions} />;
        },
      },
    ],
    [canManage, t],
  );

  const queueGroups = [
    { key: "waiting_room" as EDQueueName, icon: Users, rows: dashboard?.queues.waitingRoom ?? [] },
    { key: "triage" as EDQueueName, icon: ClipboardCheck, rows: dashboard?.queues.triageQueue ?? [] },
    { key: "provider" as EDQueueName, icon: Stethoscope, rows: dashboard?.queues.providerQueue ?? [] },
    { key: "lab_imaging_pending" as EDQueueName, icon: HeartPulse, rows: dashboard?.queues.labImagingPendingQueue ?? [] },
    { key: "admission" as EDQueueName, icon: Bed, rows: dashboard?.queues.admissionQueue ?? [] },
    { key: "discharge" as EDQueueName, icon: DoorOpen, rows: dashboard?.queues.dischargeQueue ?? [] },
    { key: "critical" as EDQueueName, icon: ShieldAlert, rows: criticalRows },
  ];

  return (
    <CapabilityGate capability="ED_VIEW">
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("pages.ed.title") }]} />
      <PageHeader
        title={t("pages.ed.title")}
        description={t("pages.ed.description")}
        actions={
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" onClick={runEscalations} loading={runEscalationChecks.isPending}>
              <RefreshCcw className="h-4 w-4" /> {t("pages.ed.runEscalations")}
            </Button>
            {canManage ? (
              <Button onClick={() => setArrivalOpen(true)}>
                <FilePlus2 className="h-4 w-4" /> {t("pages.ed.newArrival")}
              </Button>
            ) : null}
          </div>
        }
      />

      {dashboardQuery.isError ? (
        <ErrorState description={getApiErrorMessage(dashboardQuery.error)} onRetry={() => dashboardQuery.refetch()} />
      ) : null}

      <section className="grid grid-cols-2 gap-4 lg:grid-cols-3 xl:grid-cols-6">
        <StatCard label={t("pages.ed.metrics.active")} value={String(dashboard?.metrics.active ?? 0)} icon={Ambulance} hint={t(roleBoardKey)} />
        <StatCard label={t("common.critical")} value={String(dashboard?.metrics.critical ?? 0)} icon={ShieldAlert} delta={{ value: t("common.live"), direction: (dashboard?.metrics.critical ?? 0) > 0 ? "up" : "flat" }} />
        <StatCard label={t("common.waiting")} value={String(dashboard?.metrics.waiting ?? 0)} icon={Users} />
        <StatCard label={t("pages.ed.metrics.averageWait")} value={minuteValue(dashboard?.metrics.averageWaitMinutes)} icon={HeartPulse} />
        <StatCard label={t("pages.ed.metrics.roomOccupancy")} value={`${formatNumber(dashboard?.metrics.roomOccupancyRate ?? 0)}%`} icon={Bed} hint={`${dashboard?.metrics.occupiedRooms ?? 0}/${dashboard?.metrics.totalRooms ?? 0}`} />
        <StatCard label={t("pages.ed.metrics.ambulance")} value={String(dashboard?.metrics.ambulanceEnRouteOrArrived ?? 0)} icon={Ambulance} />
      </section>

      {criticalSignalCount > 0 ? (
        <section className="rounded-lg border border-destructive/30 bg-destructive/5 p-3">
          <div className="flex flex-col gap-2 md:flex-row md:items-start md:justify-between">
            <div className="flex min-w-0 gap-2">
              <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-destructive" />
              <div className="min-w-0">
                <p className="text-sm font-semibold text-destructive">{t("pages.ed.criticalBannerTitle")}</p>
                <p className="text-xs text-muted-foreground">{t("pages.ed.criticalBannerDesc", { count: criticalSignalCount })}</p>
              </div>
            </div>
            <div className="flex flex-wrap gap-1">
              {criticalRows.slice(0, 4).map((encounter) => (
                <Badge key={encounter.id} variant="destructive">
                  {encounter.encounterNumber} · ESI {encounter.acuityScore ?? "-"}
                </Badge>
              ))}
            </div>
          </div>
        </section>
      ) : null}

      <FilterBar
        sticky
        search={filters.search}
        onSearchChange={(search) => setFilters({ search })}
        searchPlaceholder={t("pages.ed.search")}
        values={{
          status: filters.status,
          queue: filters.queue,
          acuity: filters.acuity,
          arrival: filters.arrival,
          department: filters.department,
        }}
        onChange={(id, value) => setFilters({ [id]: value })}
        onReset={resetFilters}
        filters={[
          {
            id: "queue",
            label: t("common.queue"),
            width: "w-[170px]",
            options: QUEUE_FILTERS.map((queue) => ({ value: queue, label: t(QUEUE_KEYS[queue]) })),
          },
          {
            id: "status",
            label: t("common.status"),
            width: "w-[190px]",
            options: STATUS_FILTERS.map((status) => ({ value: status, label: t(`ed.status.${status}` as TranslationKey) })),
          },
          {
            id: "acuity",
            label: t("pages.ed.acuity"),
            width: "w-[130px]",
            options: [1, 2, 3, 4, 5].map((score) => ({ value: String(score), label: `ESI ${score}` })),
          },
          {
            id: "arrival",
            label: t("pages.ed.arrivalMode"),
            width: "w-[150px]",
            options: ARRIVAL_FILTERS.map((arrival) => ({ value: arrival, label: t(`ed.arrival.${arrival}` as TranslationKey) })),
          },
          {
            id: "department",
            label: t("common.department"),
            width: "w-[190px]",
            options: departmentOptions.map((department) => ({ value: department.id, label: department.name })),
          },
        ]}
      />

      <Tabs defaultValue="board">
        <div className="max-w-full overflow-x-auto pb-1">
          <TabsList className="w-max min-w-full justify-start">
            <TabsTrigger value="board">{t("pages.ed.tabs.board")}</TabsTrigger>
            <TabsTrigger value="queues">{t("pages.ed.tabs.queues")}</TabsTrigger>
            <TabsTrigger value="rooms">{t("pages.ed.tabs.rooms")}</TabsTrigger>
            <TabsTrigger value="ambulance">{t("pages.ed.tabs.ambulance")}</TabsTrigger>
          </TabsList>
        </div>

        <TabsContent value="board">
          <DataTable
            columns={columns}
            rows={encounters}
            rowKey={(encounter) => encounter.id}
            isLoading={encountersQuery.isLoading}
            error={encountersQuery.isError ? { message: getApiErrorMessage(encountersQuery.error), onRetry: () => encountersQuery.refetch() } : null}
            emptyTitle={t("pages.ed.noEncounters")}
            emptyDescription={t("pages.ed.noEncountersDesc")}
            density="compact"
            stickyHeader
            page={page}
            pageSize={encountersQuery.data?.pageSize ?? 25}
            total={encountersQuery.data?.total ?? encounters.length}
            onPageChange={setPage}
            footerLeft={<span>{t("pages.ed.generated")} {dashboard?.generatedAt ? formatRelative(dashboard.generatedAt) : "-"}</span>}
          />
        </TabsContent>

        <TabsContent value="queues">
          <div className="grid gap-3 lg:grid-cols-2 xl:grid-cols-3">
            {queueGroups.map(({ key, icon: Icon, rows }) => (
              <Card key={key}>
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardTitle className="flex items-center gap-2 text-sm">
                    <Icon className="h-4 w-4" />
                    {t(QUEUE_KEYS[key])}
                  </CardTitle>
                  <Badge variant={key === "critical" && rows.length > 0 ? "destructive" : "secondary"}>{rows.length}</Badge>
                </CardHeader>
                <CardContent className="space-y-2">
                  {rows.length === 0 ? (
                    <p className="text-xs text-muted-foreground">{t("pages.ed.queueEmpty")}</p>
                  ) : (
                    rows.slice(0, 6).map((encounter) => (
                      <button
                        key={encounter.id}
                        type="button"
                        className="flex w-full items-center justify-between gap-3 rounded-md border border-border bg-surface-sunken px-2 py-1.5 text-left hover:bg-accent"
                        onClick={() => canManage && setTriageEncounter(encounter)}
                      >
                        <span className="min-w-0">
                          <span className="block truncate text-xs font-medium">{patientName(encounter)}</span>
                          <span className="block truncate text-[11px] text-muted-foreground">{encounter.chiefComplaint}</span>
                        </span>
                        <span className="flex shrink-0 items-center gap-1">
                          <EDAcuityBadge score={encounter.acuityScore} />
                          <span className="text-[11px] tabular-nums text-muted-foreground">{minuteValue(encounter.timerSummary?.waitMinutes)}</span>
                        </span>
                      </button>
                    ))
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
        </TabsContent>

        <TabsContent value="rooms">
          {roomsQuery.isError ? (
            <ErrorState description={getApiErrorMessage(roomsQuery.error)} onRetry={() => roomsQuery.refetch()} />
          ) : roomsQuery.isLoading ? (
            <DataTable columns={roomColumns(t)} rows={[]} rowKey={(room) => room.id} isLoading skeletonRows={8} />
          ) : rooms.length === 0 ? (
            <EmptyState icon={Bed} title={t("pages.ed.noRooms")} description={t("pages.ed.noRoomsDesc")} />
          ) : (
            <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
              {rooms.map((room) => (
                <Card key={room.id} className={cn(room.status === "occupied" && "border-primary/40", room.traumaCapable && "border-warning/40")}>
                  <CardHeader className="space-y-2 pb-2">
                    <div className="flex items-start justify-between gap-2">
                      <CardTitle className="text-base">{room.roomNumber}</CardTitle>
                      <EDRoomStatusBadge status={room.status} />
                    </div>
                    <div className="flex flex-wrap gap-1">
                      <EDRoomTypeBadge roomType={room.roomType} />
                      {room.traumaCapable ? <Badge variant="warning">{t("pages.ed.room.trauma")}</Badge> : null}
                      {room.isolationCapable ? <Badge variant="warning">{t("pages.ed.room.isolation")}</Badge> : null}
                      {room.hallway ? <Badge variant="outline">{t("pages.ed.room.hallway")}</Badge> : null}
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-1 text-xs">
                    <p className="font-medium">{room.activePatientName ?? t("pages.ed.noRoomPatient")}</p>
                    <p className="text-muted-foreground">{room.department?.name ?? "-"}</p>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </TabsContent>

        <TabsContent value="ambulance">
          <DataTable
            columns={columns}
            rows={encounters.filter((encounter) => encounter.arrivalMode === "ambulance")}
            rowKey={(encounter) => encounter.id}
            isLoading={encountersQuery.isLoading}
            emptyTitle={t("pages.ed.noAmbulance")}
            emptyDescription={t("pages.ed.noAmbulanceDesc")}
            density="compact"
          />
        </TabsContent>
      </Tabs>

      <ArrivalDialog
        open={arrivalOpen}
        onOpenChange={setArrivalOpen}
        patients={patients}
        departments={departmentOptions}
        loading={createEncounter.isPending}
        onConfirm={async (payload) => {
          try {
            await createEncounter.mutateAsync(payload);
            toastSaved(t("pages.ed.arrivalCreated"));
            setArrivalOpen(false);
          } catch (error) {
            toastError(t("pages.ed.arrivalError"), getApiErrorMessage(error));
          }
        }}
      />
      <TriageDialog
        encounter={triageEncounter}
        acuityLevels={acuityLevels}
        loading={triageMutation.isPending}
        onOpenChange={(open) => !open && setTriageEncounter(null)}
        onConfirm={async (id, payload) => {
          try {
            await triageMutation.mutateAsync({ id, payload });
            toastSaved(t("pages.ed.triageSaved"));
            setTriageEncounter(null);
          } catch (error) {
            toastError(t("pages.ed.triageError"), getApiErrorMessage(error));
          }
        }}
      />
      <ProviderDialog
        encounter={providerEncounter}
        doctors={doctors}
        nurses={nurses}
        loading={assignProvider.isPending}
        onOpenChange={(open) => !open && setProviderEncounter(null)}
        onConfirm={async (id, payload) => {
          try {
            await assignProvider.mutateAsync({ id, payload });
            toastSaved(t("pages.ed.providerSaved"));
            setProviderEncounter(null);
          } catch (error) {
            toastError(t("pages.ed.providerError"), getApiErrorMessage(error));
          }
        }}
      />
      <RoomDialog
        encounter={roomEncounter}
        rooms={rooms}
        loading={assignRoom.isPending}
        onOpenChange={(open) => !open && setRoomEncounter(null)}
        onConfirm={async (id, payload) => {
          try {
            await assignRoom.mutateAsync({ id, payload });
            toastSaved(t("pages.ed.roomSaved"));
            setRoomEncounter(null);
          } catch (error) {
            toastError(t("pages.ed.roomError"), getApiErrorMessage(error));
          }
        }}
      />
      <DispositionDialog
        encounter={dispositionEncounter}
        doctors={doctors}
        nurses={nurses}
        departments={departments}
        loading={setDisposition.isPending}
        onOpenChange={(open) => !open && setDispositionEncounter(null)}
        onConfirm={async (id, payload) => {
          try {
            await setDisposition.mutateAsync({ id, payload });
            toastSaved(t("pages.ed.dispositionSaved"));
            setDispositionEncounter(null);
          } catch (error) {
            toastError(t("pages.ed.dispositionError"), getApiErrorMessage(error));
          }
        }}
      />
    </CapabilityGate>
  );
}

function roomColumns(t: (key: TranslationKey) => string): Column<EDRoom>[] {
  return [
    { key: "room", header: t("pages.ed.room"), cell: (room) => room.roomNumber },
    { key: "status", header: t("common.status"), cell: (room) => <EDRoomStatusBadge status={room.status} /> },
  ];
}

function ArrivalDialog({
  open,
  onOpenChange,
  patients,
  departments,
  loading,
  onConfirm,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  patients: Patient[];
  departments: Department[];
  loading: boolean;
  onConfirm: (payload: {
    patientId: ID;
    departmentId?: ID;
    arrivalMode: EDArrivalMode;
    ambulanceUnit?: string;
    chiefComplaint: string;
    traumaFlag: boolean;
    infectiousIsolation: boolean;
    sepsisFlag: boolean;
    strokeFlag: boolean;
  }) => Promise<void>;
}) {
  const { t } = useI18n();
  const [patientId, setPatientId] = React.useState(NONE);
  const [departmentId, setDepartmentId] = React.useState(NONE);
  const [arrivalMode, setArrivalMode] = React.useState<EDArrivalMode>("walk_in");
  const [ambulanceUnit, setAmbulanceUnit] = React.useState("");
  const [chiefComplaint, setChiefComplaint] = React.useState("");
  const [flags, setFlags] = React.useState({ traumaFlag: false, infectiousIsolation: false, sepsisFlag: false, strokeFlag: false });

  React.useEffect(() => {
    if (!open) return;
    setPatientId(NONE);
    setDepartmentId(NONE);
    setArrivalMode("walk_in");
    setAmbulanceUnit("");
    setChiefComplaint("");
    setFlags({ traumaFlag: false, infectiousIsolation: false, sepsisFlag: false, strokeFlag: false });
  }, [open]);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            if (patientId === NONE || !chiefComplaint.trim()) return;
            onConfirm({
              patientId,
              departmentId: departmentId === NONE ? undefined : departmentId,
              arrivalMode,
              ambulanceUnit: arrivalMode === "ambulance" ? ambulanceUnit.trim() || undefined : undefined,
              chiefComplaint: chiefComplaint.trim(),
              ...flags,
            });
          }}
        >
          <DialogHeader>
            <DialogTitle>{t("pages.ed.dialog.arrivalTitle")}</DialogTitle>
            <DialogDescription>{t("pages.ed.dialog.arrivalDesc")}</DialogDescription>
          </DialogHeader>
          <div className="grid gap-3 md:grid-cols-2">
            <Field label={t("pages.ed.patient")}>
              <Select value={patientId} onValueChange={setPatientId}>
                <SelectTrigger><SelectValue placeholder={t("pages.ed.selectPatient")} /></SelectTrigger>
                <SelectContent>
                  <SelectItem value={NONE}>{t("pages.ed.selectPatient")}</SelectItem>
                  {patients.map((patient) => <SelectItem key={patient.id} value={patient.id}>{patientOptionLabel(patient)}</SelectItem>)}
                </SelectContent>
              </Select>
            </Field>
            <Field label={t("common.department")}>
              <Select value={departmentId} onValueChange={setDepartmentId}>
                <SelectTrigger><SelectValue placeholder={t("pages.ed.selectDepartment")} /></SelectTrigger>
                <SelectContent>
                  <SelectItem value={NONE}>{t("pages.ed.defaultDepartment")}</SelectItem>
                  {departments.map((department) => <SelectItem key={department.id} value={department.id}>{department.name}</SelectItem>)}
                </SelectContent>
              </Select>
            </Field>
            <Field label={t("pages.ed.arrivalMode")}>
              <Select value={arrivalMode} onValueChange={(value) => setArrivalMode(value as EDArrivalMode)}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  {ARRIVAL_FILTERS.map((mode) => <SelectItem key={mode} value={mode}>{t(`ed.arrival.${mode}` as TranslationKey)}</SelectItem>)}
                </SelectContent>
              </Select>
            </Field>
            <Field label={t("pages.ed.ambulanceUnit")}>
              <Input value={ambulanceUnit} onChange={(event) => setAmbulanceUnit(event.target.value)} disabled={arrivalMode !== "ambulance"} />
            </Field>
          </div>
          <Field label={t("pages.ed.chiefComplaint")}>
            <Textarea value={chiefComplaint} onChange={(event) => setChiefComplaint(event.target.value)} />
          </Field>
          <FlagGrid flags={flags} setFlags={setFlags} />
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>{t("common.cancel")}</Button>
            <Button type="submit" loading={loading} disabled={patientId === NONE || !chiefComplaint.trim()}>{t("common.create")}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function TriageDialog({
  encounter,
  acuityLevels,
  loading,
  onOpenChange,
  onConfirm,
}: {
  encounter: EDEncounter | null;
  acuityLevels: EDAcuityLevel[];
  loading: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: (id: ID, payload: { acuityLevelId?: ID; acuityScore?: number; chiefComplaint?: string; triageNotes?: string; traumaFlag: boolean; infectiousIsolation: boolean; sepsisFlag: boolean; strokeFlag: boolean }) => Promise<void>;
}) {
  const { t } = useI18n();
  const [acuityLevelId, setAcuityLevelId] = React.useState(NONE);
  const [chiefComplaint, setChiefComplaint] = React.useState("");
  const [triageNotes, setTriageNotes] = React.useState("");
  const [flags, setFlags] = React.useState({ traumaFlag: false, infectiousIsolation: false, sepsisFlag: false, strokeFlag: false });

  React.useEffect(() => {
    if (!encounter) return;
    setAcuityLevelId(encounter.acuityLevelId ?? acuityLevels.find((level) => level.level === encounter.acuityScore)?.id ?? NONE);
    setChiefComplaint(encounter.chiefComplaint);
    setTriageNotes(encounter.triageNotes ?? "");
    setFlags({
      traumaFlag: encounter.traumaFlag,
      infectiousIsolation: encounter.infectiousIsolation,
      sepsisFlag: encounter.sepsisFlag,
      strokeFlag: encounter.strokeFlag,
    });
  }, [acuityLevels, encounter]);

  return (
    <Dialog open={Boolean(encounter)} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            if (!encounter || acuityLevelId === NONE) return;
            const acuity = acuityLevels.find((level) => level.id === acuityLevelId);
            onConfirm(encounter.id, {
              acuityLevelId,
              acuityScore: acuity?.level,
              chiefComplaint: chiefComplaint.trim(),
              triageNotes: triageNotes.trim() || undefined,
              ...flags,
            });
          }}
        >
          <DialogHeader>
            <DialogTitle>{t("pages.ed.dialog.triageTitle")}</DialogTitle>
            <DialogDescription>{encounter ? `${encounter.encounterNumber} - ${patientName(encounter)}` : ""}</DialogDescription>
          </DialogHeader>
          <div className="grid gap-3 md:grid-cols-2">
            <Field label={t("pages.ed.acuity")}>
              <Select value={acuityLevelId} onValueChange={setAcuityLevelId}>
                <SelectTrigger><SelectValue placeholder={t("pages.ed.selectAcuity")} /></SelectTrigger>
                <SelectContent>
                  <SelectItem value={NONE}>{t("pages.ed.selectAcuity")}</SelectItem>
                  {acuityLevels.map((level) => <SelectItem key={level.id} value={level.id}>ESI {level.level} - {level.name}</SelectItem>)}
                </SelectContent>
              </Select>
            </Field>
            <Field label={t("pages.ed.chiefComplaint")}>
              <Input value={chiefComplaint} onChange={(event) => setChiefComplaint(event.target.value)} />
            </Field>
          </div>
          <Field label={t("pages.ed.triageNotes")}>
            <Textarea value={triageNotes} onChange={(event) => setTriageNotes(event.target.value)} />
          </Field>
          <FlagGrid flags={flags} setFlags={setFlags} />
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>{t("common.cancel")}</Button>
            <Button type="submit" loading={loading} disabled={acuityLevelId === NONE}>{t("common.save")}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function ProviderDialog({
  encounter,
  doctors,
  nurses,
  loading,
  onOpenChange,
  onConfirm,
}: {
  encounter: EDEncounter | null;
  doctors: EDUserSummary[];
  nurses: EDUserSummary[];
  loading: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: (id: ID, payload: { providerId: ID; primaryNurseId?: ID }) => Promise<void>;
}) {
  const { t } = useI18n();
  const [providerId, setProviderId] = React.useState(NONE);
  const [nurseId, setNurseId] = React.useState(NONE);

  React.useEffect(() => {
    if (!encounter) return;
    setProviderId(encounter.assignedProviderId ?? NONE);
    setNurseId(encounter.primaryNurseId ?? NONE);
  }, [encounter]);

  return (
    <Dialog open={Boolean(encounter)} onOpenChange={onOpenChange}>
      <DialogContent>
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            if (!encounter || providerId === NONE) return;
            onConfirm(encounter.id, { providerId, primaryNurseId: nurseId === NONE ? undefined : nurseId });
          }}
        >
          <DialogHeader>
            <DialogTitle>{t("pages.ed.dialog.providerTitle")}</DialogTitle>
            <DialogDescription>{encounter ? `${encounter.encounterNumber} - ${patientName(encounter)}` : ""}</DialogDescription>
          </DialogHeader>
          <Field label={t("pages.ed.assignedProvider")}>
            <Select value={providerId} onValueChange={setProviderId}>
              <SelectTrigger><SelectValue placeholder={t("pages.ed.selectProvider")} /></SelectTrigger>
              <SelectContent>
                <SelectItem value={NONE}>{t("pages.ed.selectProvider")}</SelectItem>
                {doctors.map((doctor) => <SelectItem key={doctor.id} value={doctor.id}>{staffName(doctor)}</SelectItem>)}
              </SelectContent>
            </Select>
          </Field>
          <Field label={t("pages.ed.primaryNurse")}>
            <Select value={nurseId} onValueChange={setNurseId}>
              <SelectTrigger><SelectValue placeholder={t("pages.ed.selectNurse")} /></SelectTrigger>
              <SelectContent>
                <SelectItem value={NONE}>{t("common.none")}</SelectItem>
                {nurses.map((nurse) => <SelectItem key={nurse.id} value={nurse.id}>{staffName(nurse)}</SelectItem>)}
              </SelectContent>
            </Select>
          </Field>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>{t("common.cancel")}</Button>
            <Button type="submit" loading={loading} disabled={providerId === NONE}>{t("common.save")}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function RoomDialog({
  encounter,
  rooms,
  loading,
  onOpenChange,
  onConfirm,
}: {
  encounter: EDEncounter | null;
  rooms: EDRoom[];
  loading: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: (id: ID, payload: { roomId: ID; reason?: string }) => Promise<void>;
}) {
  const { t } = useI18n();
  const [roomId, setRoomId] = React.useState(NONE);
  const [reason, setReason] = React.useState("");
  const assignableRooms = rooms.filter((room) => room.status !== "maintenance" && room.status !== "out_of_service");

  React.useEffect(() => {
    if (!encounter) return;
    setRoomId(encounter.roomId ?? NONE);
    setReason("");
  }, [encounter]);

  return (
    <Dialog open={Boolean(encounter)} onOpenChange={onOpenChange}>
      <DialogContent>
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            if (!encounter || roomId === NONE) return;
            onConfirm(encounter.id, { roomId, reason: reason.trim() || undefined });
          }}
        >
          <DialogHeader>
            <DialogTitle>{t("pages.ed.dialog.roomTitle")}</DialogTitle>
            <DialogDescription>{encounter ? `${encounter.encounterNumber} - ${patientName(encounter)}` : ""}</DialogDescription>
          </DialogHeader>
          <Field label={t("pages.ed.room")}>
            <Select value={roomId} onValueChange={setRoomId}>
              <SelectTrigger><SelectValue placeholder={t("pages.ed.selectRoom")} /></SelectTrigger>
              <SelectContent>
                <SelectItem value={NONE}>{t("pages.ed.selectRoom")}</SelectItem>
                {assignableRooms.map((room) => (
                  <SelectItem key={room.id} value={room.id}>
                    {room.roomNumber} - {t(`ed.roomStatus.${room.status}` as TranslationKey)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </Field>
          <Field label={t("pages.ed.reason")}>
            <Input value={reason} onChange={(event) => setReason(event.target.value)} />
          </Field>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>{t("common.cancel")}</Button>
            <Button type="submit" loading={loading} disabled={roomId === NONE}>{t("common.save")}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function DispositionDialog({
  encounter,
  doctors,
  nurses,
  departments,
  loading,
  onOpenChange,
  onConfirm,
}: {
  encounter: EDEncounter | null;
  doctors: EDUserSummary[];
  nurses: EDUserSummary[];
  departments: Department[];
  loading: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: (id: ID, payload: { disposition: EDDisposition; destinationDepartmentId?: ID; destination?: string; notes?: string; attendingPhysicianId?: ID; primaryNurseId?: ID; finalize: boolean }) => Promise<void>;
}) {
  const { t } = useI18n();
  const [disposition, setDisposition] = React.useState<EDDisposition>("discharge");
  const [departmentId, setDepartmentId] = React.useState(NONE);
  const [destination, setDestination] = React.useState("");
  const [notes, setNotes] = React.useState("");
  const [attendingId, setAttendingId] = React.useState(NONE);
  const [nurseId, setNurseId] = React.useState(NONE);
  const [finalize, setFinalize] = React.useState(false);

  React.useEffect(() => {
    if (!encounter) return;
    setDisposition((encounter.disposition as EDDisposition) || "discharge");
    setDepartmentId(encounter.destinationDepartmentId ?? NONE);
    setDestination(encounter.destination ?? "");
    setNotes(encounter.dispositionNotes ?? "");
    setAttendingId(encounter.assignedProviderId ?? NONE);
    setNurseId(encounter.primaryNurseId ?? NONE);
    setFinalize(false);
  }, [encounter]);

  return (
    <Dialog open={Boolean(encounter)} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            if (!encounter) return;
            onConfirm(encounter.id, {
              disposition,
              destinationDepartmentId: departmentId === NONE ? undefined : departmentId,
              destination: destination.trim() || undefined,
              notes: notes.trim() || undefined,
              attendingPhysicianId: attendingId === NONE ? undefined : attendingId,
              primaryNurseId: nurseId === NONE ? undefined : nurseId,
              finalize,
            });
          }}
        >
          <DialogHeader>
            <DialogTitle>{t("pages.ed.dialog.dispositionTitle")}</DialogTitle>
            <DialogDescription>{encounter ? `${encounter.encounterNumber} - ${patientName(encounter)}` : ""}</DialogDescription>
          </DialogHeader>
          <div className="grid gap-3 md:grid-cols-2">
            <Field label={t("pages.ed.disposition")}>
              <Select value={disposition} onValueChange={(value) => setDisposition(value as EDDisposition)}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  {DISPOSITIONS.map((item) => <SelectItem key={item} value={item}>{t(`ed.disposition.${item}` as TranslationKey)}</SelectItem>)}
                </SelectContent>
              </Select>
            </Field>
            <Field label={t("pages.ed.destinationDepartment")}>
              <Select value={departmentId} onValueChange={setDepartmentId}>
                <SelectTrigger><SelectValue placeholder={t("pages.ed.selectDepartment")} /></SelectTrigger>
                <SelectContent>
                  <SelectItem value={NONE}>{t("common.none")}</SelectItem>
                  {departments.map((department) => <SelectItem key={department.id} value={department.id}>{department.name}</SelectItem>)}
                </SelectContent>
              </Select>
            </Field>
            <Field label={t("pages.ed.attending")}>
              <Select value={attendingId} onValueChange={setAttendingId}>
                <SelectTrigger><SelectValue placeholder={t("pages.ed.selectProvider")} /></SelectTrigger>
                <SelectContent>
                  <SelectItem value={NONE}>{t("common.none")}</SelectItem>
                  {doctors.map((doctor) => <SelectItem key={doctor.id} value={doctor.id}>{staffName(doctor)}</SelectItem>)}
                </SelectContent>
              </Select>
            </Field>
            <Field label={t("pages.ed.primaryNurse")}>
              <Select value={nurseId} onValueChange={setNurseId}>
                <SelectTrigger><SelectValue placeholder={t("pages.ed.selectNurse")} /></SelectTrigger>
                <SelectContent>
                  <SelectItem value={NONE}>{t("common.none")}</SelectItem>
                  {nurses.map((nurse) => <SelectItem key={nurse.id} value={nurse.id}>{staffName(nurse)}</SelectItem>)}
                </SelectContent>
              </Select>
            </Field>
          </div>
          <Field label={t("pages.ed.destination")}>
            <Input value={destination} onChange={(event) => setDestination(event.target.value)} />
          </Field>
          <Field label={t("pages.ed.notes")}>
            <Textarea value={notes} onChange={(event) => setNotes(event.target.value)} />
          </Field>
          <label className="flex items-center gap-2 text-sm">
            <Checkbox checked={finalize} onCheckedChange={(checked) => setFinalize(Boolean(checked))} />
            {t("pages.ed.finalize")}
          </label>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>{t("common.cancel")}</Button>
            <Button type="submit" loading={loading}>{t("common.save")}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function FlagGrid({
  flags,
  setFlags,
}: {
  flags: { traumaFlag: boolean; infectiousIsolation: boolean; sepsisFlag: boolean; strokeFlag: boolean };
  setFlags: React.Dispatch<React.SetStateAction<{ traumaFlag: boolean; infectiousIsolation: boolean; sepsisFlag: boolean; strokeFlag: boolean }>>;
}) {
  const { t } = useI18n();
  const items: Array<[keyof typeof flags, TranslationKey, typeof AlertTriangle]> = [
    ["traumaFlag", "ed.flags.trauma", AlertTriangle],
    ["infectiousIsolation", "ed.flags.isolation", DoorOpen],
    ["sepsisFlag", "ed.flags.sepsis", ShieldAlert],
    ["strokeFlag", "ed.flags.stroke", HeartPulse],
  ];
  return (
    <div className="grid gap-2 sm:grid-cols-2">
      {items.map(([key, labelKey, Icon]) => (
        <label key={key} className="flex items-center gap-2 rounded-md border border-border bg-surface-sunken px-3 py-2 text-sm">
          <Checkbox checked={flags[key]} onCheckedChange={(checked) => setFlags((current) => ({ ...current, [key]: Boolean(checked) }))} />
          <Icon className="h-4 w-4 text-muted-foreground" />
          <span>{t(labelKey)}</span>
        </label>
      ))}
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="space-y-1.5">
      <Label>{label}</Label>
      {children}
    </div>
  );
}
