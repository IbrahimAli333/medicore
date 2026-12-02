"use client";

import { CalendarPlus, ChevronLeft, ChevronRight, LayoutGrid, List } from "lucide-react";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { addDays, startOfWeek } from "date-fns";
import { toast } from "sonner";

import { AppointmentTable } from "@/components/appointments/appointment-table";
import { WeekView } from "@/components/appointments/week-view";
import { StatCard } from "@/components/dashboard/stat-card";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@/components/ui/tabs";
import { careSettingAllowedByOperatingProfile } from "@/config/operating-profile";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { useAppointmentProviders, useAppointments, useUpdateAppointment } from "@/lib/hooks/use-appointments";
import { useDepartments } from "@/lib/hooks/use-departments";
import { useKeyboardShortcut } from "@/lib/hooks/use-keyboard-shortcut";
import { useLocalStorage } from "@/lib/hooks/use-local-storage";
import { formatDate } from "@/lib/utils/format";
import { useAuthStore } from "@/store/auth-store";
import { type Appointment } from "@/types/appointment";

export default function AppointmentsPage() {
  const { t, locale } = useI18n();
  const router = useRouter();
  const [search, setSearch] = useState("");
  const [departmentId, setDepartmentId] = useState("all");
  const [doctorId, setDoctorId] = useState("all");
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useLocalStorage<number>("appointments:pageSize", 25);
  const [weekAnchor, setWeekAnchor] = useState<Date>(new Date());
  const userRole = useAuthStore((s) => s.user?.role);
  const canManageAppointments = hasCapability(userRole, "APPOINTMENTS_MANAGE");
  const canManageVisits = hasCapability(userRole, "VISITS_MANAGE");

  useKeyboardShortcut("mod+n", (e) => {
    e.preventDefault();
    if (canManageAppointments) router.push(routes.appointments.new);
  });

  const appointmentsQuery = useAppointments({
    page,
    pageSize,
    search: search || undefined,
    departmentId: departmentId === "all" ? undefined : departmentId,
    doctorId: doctorId === "all" ? undefined : doctorId,
    status: status === "all" ? undefined : status as never,
  });
  const departmentsQuery = useDepartments({ page: 1, pageSize: 200, status: "active" });
  const doctorsQuery = useAppointmentProviders({ page: 1, pageSize: 200 });
  const updateAppointment = useUpdateAppointment();
  const departments = useMemo(
    () =>
      departmentsQuery.data?.data.filter((department) =>
        careSettingAllowedByOperatingProfile(userRole, department.careSetting),
      ) ?? [],
    [departmentsQuery.data?.data, userRole],
  );
  const departmentIds = useMemo(
    () => new Set(departments.map((department) => department.id)),
    [departments],
  );
  const doctors = useMemo(
    () =>
      doctorsQuery.data?.data.filter((doctor) => !doctor.departmentId || departmentIds.has(doctor.departmentId)) ?? [],
    [departmentIds, doctorsQuery.data?.data],
  );

  const appointments = useMemo(
    () =>
      appointmentsQuery.data?.data.filter(
        (appointment) => !appointment.departmentId || departmentIds.has(appointment.departmentId),
      ) ?? [],
    [appointmentsQuery.data?.data, departmentIds],
  );
  const stats = useMemo(() => {
    const today = new Date().toDateString();
    const todays = appointments.filter(
      (a) => new Date(a.startAt).toDateString() === today,
    );
    return {
      today: todays.length,
      upcoming: todays.filter((a) => a.status === "scheduled" || a.status === "confirmed").length,
      checkedIn: todays.filter((a) => a.status === "checked_in").length,
      completed: todays.filter((a) => a.status === "completed").length,
    };
  }, [appointments]);

  const weekRangeLabel = useMemo(() => {
    const monday = startOfWeek(weekAnchor, { weekStartsOn: 1 });
    const sunday = addDays(monday, 6);
    return `${formatDate(monday, "d MMM", locale)} – ${formatDate(sunday, "d MMM yyyy", locale)}`;
  }, [weekAnchor, locale]);

  function checkInAppointment(appointment: Appointment) {
    const params = new URLSearchParams({ appointmentId: String(appointment.id) });
    router.push(`${routes.checkIn}?${params.toString()}`);
  }

  return (
    <>
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("pages.appointments.title") }]} />
      <PageHeader
        title={t("pages.appointments.title")}
        description={t("pages.appointments.description")}
        actions={
          canManageAppointments ? (
            <Button onClick={() => router.push(routes.appointments.new)}>
              <CalendarPlus className="h-4 w-4" /> {t("pages.appointments.new")}
              <span className="ml-1 hidden text-[10px] font-mono text-primary-foreground/70 sm:inline">
                ⌘N
              </span>
            </Button>
          ) : null
        }
      />

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label={t("pages.appointments.today")} value={`${stats.today}`} />
        <StatCard label={t("pages.appointments.awaitingCheckIn")} value={`${stats.upcoming}`} delta={{ value: t("common.live"), direction: "flat" }} />
        <StatCard label={t("common.checkedIn")} value={`${stats.checkedIn}`} delta={{ value: "+0", direction: "flat" }} hint={t("common.live")} />
        <StatCard label={t("pages.appointments.completedToday")} value={`${stats.completed}`} delta={{ value: "+0", direction: "flat" }} hint={t("common.live")} />
      </section>

      <FilterBar
        sticky
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder={t("pages.appointments.search")}
        values={{ departmentId, doctorId, status }}
        onChange={(id, v) => {
          if (id === "departmentId") setDepartmentId(v);
          if (id === "doctorId") setDoctorId(v);
          if (id === "status") setStatus(v);
        }}
        onReset={() => {
          setSearch("");
          setDepartmentId("all");
          setDoctorId("all");
          setStatus("all");
        }}
        filters={[
          {
            id: "departmentId",
            label: t("common.department"),
            width: "w-[200px]",
            options: departments.map((d) => ({ value: d.id, label: d.name })),
          },
          {
            id: "doctorId",
            label: t("common.clinician"),
            width: "w-[200px]",
            options: doctors.map((s) => ({
              value: s.id,
              label: `${s.firstName} ${s.lastName}`,
            })),
          },
          {
            id: "status",
            label: t("common.status"),
            options: [
              { value: "scheduled", label: t("common.scheduled") },
              { value: "confirmed", label: t("common.confirmed") },
              { value: "checked_in", label: t("common.checkedIn") },
              { value: "in_progress", label: t("common.inProgress") },
              { value: "completed", label: t("common.completed") },
              { value: "cancelled", label: t("common.cancelled") },
              { value: "no_show", label: t("common.noShow") },
            ],
          },
        ]}
      />

      <Tabs defaultValue="list">
        <TabsList>
          <TabsTrigger value="list">
            <List className="mr-1 h-3.5 w-3.5" /> {t("pages.appointments.list")}
          </TabsTrigger>
          <TabsTrigger value="week">
            <LayoutGrid className="mr-1 h-3.5 w-3.5" /> {t("pages.appointments.calendar")}
          </TabsTrigger>
        </TabsList>

        <TabsContent value="list">
          <AppointmentTable
            appointments={appointments}
            isLoading={appointmentsQuery.isLoading}
            page={page}
            pageSize={pageSize}
            total={appointmentsQuery.data?.total ?? 0}
            totalIsEstimated={appointmentsQuery.data?.totalIsEstimated}
            onPageChange={setPage}
            onPageSizeChange={setPageSize}
            error={
              appointmentsQuery.isError
                ? { message: getApiErrorMessage(appointmentsQuery.error), onRetry: () => appointmentsQuery.refetch() }
                : null
            }
            emptyAction={
              canManageAppointments ? (
                <Button size="sm" onClick={() => router.push(routes.appointments.new)}>
                  <CalendarPlus className="h-4 w-4" /> {t("pages.appointments.book")}
                </Button>
              ) : null
            }
            onCheckIn={canManageVisits ? checkInAppointment : undefined}
            onComplete={
              canManageAppointments
                ? (a) => updateAppointment.mutate({ id: a.id, payload: { status: "completed" } })
                : undefined
            }
            onReschedule={
              canManageAppointments
                ? () => toast.message(t("pages.appointments.reschedule"), { description: t("pages.appointments.rescheduleHint") })
                : undefined
            }
            onCancel={
              canManageAppointments
                ? (a) => updateAppointment.mutate({ id: a.id, payload: { status: "cancelled" } })
                : undefined
            }
          />
        </TabsContent>

        <TabsContent value="week">
          <div className="mb-3 flex items-center justify-between">
            <p className="text-sm font-medium">{weekRangeLabel}</p>
            <div className="flex items-center gap-1">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setWeekAnchor((d) => addDays(d, -7))}
              >
                <ChevronLeft className="h-4 w-4" /> {t("common.previous")}
              </Button>
              <Button variant="outline" size="sm" onClick={() => setWeekAnchor(new Date())}>
                {t("pages.appointments.today")}
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setWeekAnchor((d) => addDays(d, 7))}
              >
                {t("common.next")} <ChevronRight className="h-4 w-4" />
              </Button>
            </div>
          </div>
          <WeekView anchor={weekAnchor} appointments={appointments} />
        </TabsContent>
      </Tabs>
    </>
  );
}
