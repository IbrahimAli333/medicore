"use client";

import {
  CalendarCheck,
  CalendarPlus,
  ClipboardList,
  Clock,
  Search,
  Stethoscope,
  UserPlus,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";

import { AppointmentStatusBadge } from "@/components/appointments/appointment-status-badge";
import { StatCard } from "@/components/dashboard/stat-card";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@/components/ui/tabs";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { VisitStatusBadge } from "@/components/visits/visit-status-badge";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { useAppointments } from "@/lib/hooks/use-appointments";
import { useDebounce } from "@/lib/hooks/use-debounce";
import { usePatients } from "@/lib/hooks/use-patients";
import { useVisits } from "@/lib/hooks/use-visits";
import { cn } from "@/lib/utils/cn";
import { formatDateTime, formatPhone } from "@/lib/utils/format";
import { type Appointment } from "@/types/appointment";
import { type Visit } from "@/types/visit";

const TODAY_PAGE_SIZE = 100;
const PATIENT_SEARCH_LIMIT = 25;
const WAIT_DELAY_MINUTES = 30;

export function ReceptionWorkspace() {
  const { t } = useI18n();
  const router = useRouter();
  const [search, setSearch] = React.useState("");
  const debouncedSearch = useDebounce(search, 250);
  const todayBounds = React.useMemo(() => {
    const from = new Date();
    from.setHours(0, 0, 0, 0);
    const to = new Date();
    to.setHours(23, 59, 59, 999);
    return { from: from.toISOString(), to: to.toISOString() };
  }, []);

  const appointmentsQuery = useAppointments({
    page: 1,
    pageSize: TODAY_PAGE_SIZE,
    from: todayBounds.from,
    to: todayBounds.to,
    search: debouncedSearch || undefined,
  });
  const visitsQuery = useVisits({
    page: 1,
    pageSize: TODAY_PAGE_SIZE,
    search: debouncedSearch || undefined,
  });
  const patientsQuery = usePatients({
    page: 1,
    pageSize: PATIENT_SEARCH_LIMIT,
    status: "active",
    search: debouncedSearch || undefined,
  });

  const appointments = appointmentsQuery.data?.data ?? [];
  const visits = (visitsQuery.data?.data ?? []).filter(isClinicVisit);
  const waitingVisits = visits.filter((visit) =>
    visit.status === "checked_in" || visit.status === "triaged",
  );
  const activeVisits = visits.filter((visit) =>
    visit.status === "with_provider" || visit.status === "ready_for_discharge",
  );
  const scheduledAppointments = appointments.filter((appointment) =>
    appointment.status === "scheduled" || appointment.status === "confirmed",
  );
  const firstError = appointmentsQuery.error ?? visitsQuery.error ?? patientsQuery.error;
  const loading = appointmentsQuery.isLoading || visitsQuery.isLoading;
  const searchPatients = debouncedSearch.trim()
    ? patientsQuery.data?.data ?? []
    : [];

  return (
    <>
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("pages.reception.title") },
        ]}
      />
      <PageHeader
        title={t("pages.reception.title")}
        description={t("pages.reception.description")}
        actions={
          <>
            <Button variant="outline" asChild>
              <Link href={routes.receptionSearch}>
                <Search className="h-4 w-4" />
                {t("pages.receptionSearch.globalSearch")}
              </Link>
            </Button>
            <Button variant="outline" asChild>
              <Link href={routes.appointments.new}>
                <CalendarPlus className="h-4 w-4" />
                {t("pages.appointments.new")}
              </Link>
            </Button>
            <Button asChild>
              <Link href={routes.patients.new}>
                <UserPlus className="h-4 w-4" />
                {t("pages.patients.new")}
              </Link>
            </Button>
          </>
        }
      />

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <StatCard
          label={t("pages.reception.waitingRoom")}
          value={`${waitingVisits.length}`}
          icon={ClipboardList}
          delta={{ value: t("common.live"), direction: "flat" }}
        />
        <StatCard
          label={t("pages.reception.scheduledToday")}
          value={`${scheduledAppointments.length}`}
          icon={CalendarCheck}
          hint={t("pages.reception.awaitingArrival")}
        />
        <StatCard
          label={t("pages.reception.inVisit")}
          value={`${activeVisits.length}`}
          icon={Stethoscope}
          hint={t("pages.reception.outpatientFlow")}
        />
      </section>

      <Card>
        <CardHeader className="flex flex-col gap-3 pb-3 lg:flex-row lg:items-start lg:justify-between">
          <div className="space-y-1">
            <CardTitle>{t("pages.reception.todayBoard")}</CardTitle>
            <p className="text-xs text-muted-foreground">
              {t("pages.reception.todayBoardDesc")}
            </p>
          </div>
          <div className="w-full max-w-xl space-y-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder={t("pages.reception.search")}
                className="pl-9"
              />
            </div>
            {searchPatients.length > 0 ? (
              <div className="rounded-md border border-border bg-surface p-2">
                <p className="mb-1 px-1 text-[10px] font-semibold uppercase tracking-widest text-muted-foreground">
                  {t("pages.reception.matchingPatients")}
                </p>
                <div className="grid gap-1 sm:grid-cols-2">
                  {searchPatients.slice(0, 4).map((patient) => (
                    <button
                      key={patient.id}
                      type="button"
                      onClick={() => router.push(routes.patients.chart(patient.id, { returnTo: routes.reception }))}
                      className="rounded-md px-2 py-1.5 text-left text-xs hover:bg-accent focus:outline-none focus:ring-2 focus:ring-ring"
                    >
                      <span className="block truncate font-medium">
                        {patient.firstName} {patient.lastName}
                      </span>
                      <span className="block truncate text-muted-foreground">
                        {t("common.mrn")} {patient.mrn} · {formatPhone(patient.phone)}
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            ) : null}
          </div>
        </CardHeader>
        <CardContent className="pt-0">
          {firstError ? (
            <ErrorState
              description={getApiErrorMessage(firstError)}
              onRetry={() => {
                appointmentsQuery.refetch();
                visitsQuery.refetch();
                patientsQuery.refetch();
              }}
            />
          ) : loading ? (
            <ReceptionSkeleton />
          ) : (
            <Tabs defaultValue="waiting">
              <div className="max-w-full overflow-x-auto pb-1">
                <TabsList className="w-max min-w-full justify-start">
                  <TabsTrigger value="waiting">
                    {t("pages.reception.waitingRoom")} ({waitingVisits.length})
                  </TabsTrigger>
                  <TabsTrigger value="scheduled">
                    {t("pages.reception.scheduledToday")} ({scheduledAppointments.length})
                  </TabsTrigger>
                  <TabsTrigger value="checked-in">
                    {t("pages.reception.inVisit")} ({activeVisits.length})
                  </TabsTrigger>
                </TabsList>
              </div>
              <TabsContent value="waiting">
                <VisitTable
                  visits={waitingVisits}
                  delayedAfterMinutes={WAIT_DELAY_MINUTES}
                  emptyTitle={t("pages.reception.noWaitingPatients")}
                  emptyDescription={t("pages.reception.noWaitingPatientsDesc")}
                />
              </TabsContent>
              <TabsContent value="scheduled">
                <AppointmentTable appointments={scheduledAppointments} />
              </TabsContent>
              <TabsContent value="checked-in">
                <VisitTable
                  visits={[...activeVisits]}
                  delayedAfterMinutes={WAIT_DELAY_MINUTES}
                  emptyTitle={t("pages.reception.noActiveVisits")}
                  emptyDescription={t("pages.reception.noActiveVisitsDesc")}
                />
              </TabsContent>
            </Tabs>
          )}
        </CardContent>
      </Card>
    </>
  );
}

function AppointmentTable({ appointments }: { appointments: Appointment[] }) {
  const { t } = useI18n();

  if (appointments.length === 0) {
    return (
      <EmptyState
        icon={CalendarCheck}
        title={t("pages.reception.noAppointments")}
        description={t("pages.reception.noAppointmentsDesc")}
        action={
          <Button asChild size="sm">
            <Link href={routes.appointments.new}>
              <CalendarPlus className="h-4 w-4" />
              {t("pages.appointments.new")}
            </Link>
          </Button>
        }
      />
    );
  }

  return (
    <div className="overflow-hidden rounded-lg border border-border">
      <Table>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            <TableHead>{t("common.patient")}</TableHead>
            <TableHead>{t("common.department")}</TableHead>
            <TableHead>{t("pages.reception.time")}</TableHead>
            <TableHead>{t("common.status")}</TableHead>
            <TableHead className="text-right">{t("common.actions")}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {appointments.map((appointment) => (
            <TableRow key={appointment.id}>
              <TableCell>
                <div className="flex flex-col">
                  <span className="font-medium">{appointment.patientName}</span>
                  <span className="text-xs text-muted-foreground">
                    {t("common.mrn")} {appointment.patientMrn} · {appointment.reason || t("pages.reception.noReason")}
                  </span>
                </div>
              </TableCell>
              <TableCell className="text-sm">
                <div className="flex flex-col">
                  <span>{appointment.departmentName}</span>
                  <span className="text-xs text-muted-foreground">{appointment.doctorName}</span>
                </div>
              </TableCell>
              <TableCell className="font-mono text-sm">
                {formatDateTime(appointment.startAt, "HH:mm")}
              </TableCell>
              <TableCell>
                <AppointmentStatusBadge status={appointment.status} />
              </TableCell>
              <TableCell className="text-right">
                <div className="flex justify-end gap-2">
                  <Button asChild variant="ghost" size="sm">
                    <Link href={routes.patients.chart(appointment.patientId, { returnTo: routes.reception })}>
                      {t("pages.reception.chart")}
                    </Link>
                  </Button>
                  <Button asChild size="sm">
                    <Link href={`${routes.checkIn}?appointmentId=${appointment.id}`}>
                      {t("pages.reception.checkIn")}
                    </Link>
                  </Button>
                </div>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}

function VisitTable({
  visits,
  delayedAfterMinutes,
  emptyTitle,
  emptyDescription,
}: {
  visits: Visit[];
  delayedAfterMinutes: number;
  emptyTitle: string;
  emptyDescription: string;
}) {
  const { t } = useI18n();

  if (visits.length === 0) {
    return (
      <EmptyState
        icon={ClipboardList}
        title={emptyTitle}
        description={emptyDescription}
      />
    );
  }

  return (
    <div className="overflow-hidden rounded-lg border border-border">
      <Table>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            <TableHead>{t("common.patient")}</TableHead>
            <TableHead>{t("pages.reception.reason")}</TableHead>
            <TableHead>{t("pages.reception.wait")}</TableHead>
            <TableHead>{t("common.status")}</TableHead>
            <TableHead className="text-right">{t("common.actions")}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {visits.map((visit) => {
            const minutes = waitMinutes(visit.arrivedAt);
            const delayed = minutes >= delayedAfterMinutes && (
              visit.status === "checked_in" || visit.status === "triaged"
            );
            return (
              <TableRow key={visit.id}>
                <TableCell>
                  <div className="flex flex-col">
                    <span className="font-medium">{visit.patientName}</span>
                    <span className="text-xs text-muted-foreground">
                      {visit.encounterNumber} · {t("common.mrn")} {visit.patientMrn}
                    </span>
                  </div>
                </TableCell>
                <TableCell className="text-sm">
                  <div className="flex flex-col">
                    <span className="line-clamp-1">{visit.chiefComplaint || t("pages.reception.noReason")}</span>
                    <span className="text-xs text-muted-foreground">{visit.departmentName}</span>
                  </div>
                </TableCell>
                <TableCell>
                  <Badge
                    variant={delayed ? "destructive" : "muted"}
                    className={cn("gap-1", delayed && "font-semibold")}
                  >
                    <Clock className="h-3 w-3" />
                    {minutes} {t("common.minShort")}
                  </Badge>
                </TableCell>
                <TableCell>
                  <VisitStatusBadge status={visit.status} />
                </TableCell>
                <TableCell className="text-right">
                  <div className="flex justify-end gap-2">
                    <Button asChild variant="ghost" size="sm">
                      <Link href={routes.patients.chart(visit.patientId, { visitId: visit.id, returnTo: routes.reception })}>
                        {t("pages.reception.chart")}
                      </Link>
                    </Button>
                    <Button asChild size="sm" variant="outline">
                      <Link href={routes.visits.detail(visit.id)}>
                        {t("common.open")}
                      </Link>
                    </Button>
                  </div>
                </TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
    </div>
  );
}

function ReceptionSkeleton() {
  return (
    <div className="space-y-3">
      <div className="flex gap-2">
        <Skeleton className="h-9 w-32" />
        <Skeleton className="h-9 w-36" />
        <Skeleton className="h-9 w-32" />
      </div>
      <Skeleton className="h-24" />
      <Skeleton className="h-24" />
      <Skeleton className="h-24" />
    </div>
  );
}

function isClinicVisit(visit: Visit) {
  return visit.type === "outpatient" || visit.type === "telehealth";
}

function waitMinutes(arrivedAt: string | undefined): number {
  if (!arrivedAt) return 0;
  return Math.max(0, Math.round((Date.now() - new Date(arrivedAt).getTime()) / 60_000));
}
