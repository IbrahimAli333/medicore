"use client";

import { Activity, Stethoscope, UserPlus } from "lucide-react";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";

import { StatCard } from "@/components/dashboard/stat-card";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { ErrorState } from "@/components/shared/error-state";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@/components/ui/tabs";
import { ActiveEncounters } from "@/components/visits/active-encounters";
import { ProviderAssignmentDialog } from "@/components/visits/provider-assignment-dialog";
import { WaitingQueue } from "@/components/visits/waiting-queue";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { useDepartments } from "@/lib/hooks/use-departments";
import { useAppointmentProviders } from "@/lib/hooks/use-appointments";
import { useKeyboardShortcut } from "@/lib/hooks/use-keyboard-shortcut";
import { useAssignVisitProvider, useTakeVisit, useUpdateVisit, useVisits } from "@/lib/hooks/use-visits";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { formatWaitMinutes, visitWaitMinutes } from "@/lib/utils/visit-wait";
import { useAuthStore } from "@/store/auth-store";
import { type Visit } from "@/types/visit";

export default function VisitsPage() {
  const { t } = useI18n();
  const router = useRouter();
  const [departmentId, setDepartmentId] = useState("all");
  const [search, setSearch] = useState("");
  const currentUser = useAuthStore((s) => s.user);
  const userRole = currentUser?.role;
  const canManagePatients = hasCapability(userRole, "PATIENTS_MANAGE");
  const canManageVisits = hasCapability(userRole, "VISITS_MANAGE");
  const canTakeVisits = hasCapability(userRole, "VISIT_TAKE");
  const canDischargeVisits = hasCapability(userRole, "VISIT_DISCHARGE");
  const [assigningVisit, setAssigningVisit] = useState<Visit | null>(null);
  const [readyTarget, setReadyTarget] = useState<Visit | null>(null);
  const [completeTarget, setCompleteTarget] = useState<Visit | null>(null);

  useKeyboardShortcut("mod+n", (e) => {
    e.preventDefault();
    if (canManagePatients) router.push(routes.patients.new);
  });

  const visitsQuery = useVisits({
    page: 1,
    pageSize: 100,
    status: ["checked_in", "triaged", "with_provider", "ready_for_discharge"],
    search: search || undefined,
    departmentId: departmentId === "all" ? undefined : departmentId,
  });
  const departmentsQuery = useDepartments({ page: 1, pageSize: 200, status: "active" });
  const assignmentProvidersQuery = useAppointmentProviders(
    {
      page: 1,
      pageSize: 100,
      departmentId: assigningVisit?.departmentId || undefined,
    },
    { enabled: Boolean(assigningVisit) },
  );
  const updateVisit = useUpdateVisit();
  const assignVisitProvider = useAssignVisitProvider();
  const takeVisitMutation = useTakeVisit();

  const visits = visitsQuery.data?.data ?? [];
  const waiting = visits.filter((v) => v.status === "checked_in" || v.status === "triaged");
  const active = visits.filter((v) => v.status === "with_provider");
  const dischargeReady = visits.filter((v) => v.status === "ready_for_discharge");

  const counts = useMemo(() => {
    return {
      waiting: waiting.length,
      active: active.length,
      discharge: dischargeReady.length,
      avgWait: estimateAvgWait(waiting),
    };
  }, [waiting, active, dischargeReady]);
  const averageWaitLabel = formatWaitMinutes(counts.avgWait, {
    minute: t("common.minShort"),
    hour: t("common.hourShort"),
    day: t("common.dayShort"),
  });

  function assignProvider(v: Visit) {
    setAssigningVisit(v);
  }

  async function confirmProviderAssignment(doctorId: string) {
    if (!assigningVisit) return;
    try {
      const visit = await assignVisitProvider.mutateAsync({
        id: assigningVisit.id,
        doctorId,
      });
      toastSaved(`${t("pages.visits.providerAssigned")}: ${visit.patientName}`, visit.doctorName);
      setAssigningVisit(null);
    } catch (error) {
      toastError(t("pages.visits.toastUpdateError"), getApiErrorMessage(error));
    }
  }

  async function takeVisit(v: Visit) {
    if (!canTakeVisits) {
      toastError(t("pages.visits.takeUnavailable"), t("pages.visits.takeDoctorOnly"));
      return;
    }
    try {
      await takeVisitMutation.mutateAsync(v.id);
      toastSaved(`${t("pages.visits.takingPatient")}: ${v.patientName}`);
    } catch (error) {
      toastError(t("pages.visits.toastUpdateError"), getApiErrorMessage(error));
    }
  }

  async function markReady(v: Visit) {
    try {
      await updateVisit.mutateAsync({
        id: v.id,
        payload: { status: "ready_for_discharge" },
      });
      toastSaved(`${t("pages.visits.readyToast")}: ${v.patientName}`);
      setReadyTarget(null);
    } catch (error) {
      toastError(t("pages.visits.toastUpdateError"), getApiErrorMessage(error));
    }
  }

  async function completeVisit(v: Visit) {
    try {
      await updateVisit.mutateAsync({
        id: v.id,
        payload: { status: "completed", dischargedAt: new Date().toISOString() },
      });
      toastSaved(`${t("pages.visits.completedToast")}: ${v.patientName}`);
      setCompleteTarget(null);
    } catch (error) {
      toastError(t("pages.visits.toastUpdateError"), getApiErrorMessage(error));
    }
  }

  return (
    <>
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("pages.visits.title") }]} />
      <PageHeader
        title={t("pages.visits.title")}
        description={
          t("pages.visits.description")
        }
        actions={
          canManagePatients ? (
            <Button onClick={() => router.push(routes.patients.new)}>
              <UserPlus className="h-4 w-4" /> {t("pages.patients.new")}
            </Button>
          ) : null
        }
      />

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label={t("common.waiting")} value={`${counts.waiting}`} icon={Activity} delta={{ value: t("common.live"), direction: "flat" }} />
        <StatCard label={t("pages.visits.withProvider")} value={`${counts.active}`} icon={Stethoscope} />
        <StatCard label={t("pages.visits.readyDischarge")} value={`${counts.discharge}`} delta={{ value: counts.discharge > 0 ? t("common.advance") : "—", direction: "flat" }} />
        <StatCard label={t("pages.visits.avgWaitTime")} value={averageWaitLabel} delta={{ value: t("pages.visits.targetHint"), direction: counts.avgWait <= 14 ? "down" : "up" }} />
      </section>

      <FilterBar
        sticky
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder={t("pages.visits.search")}
        values={{ departmentId }}
        onChange={(id, v) => id === "departmentId" && setDepartmentId(v)}
        onReset={() => {
          setSearch("");
          setDepartmentId("all");
        }}
        filters={[
          {
            id: "departmentId",
            label: t("common.department"),
            width: "w-[200px]",
            options: departmentsQuery.data?.data.map((d) => ({ value: d.id, label: d.name })) ?? [],
          },
        ]}
      />

      {visitsQuery.isError ? (
        <ErrorState description={getApiErrorMessage(visitsQuery.error)} onRetry={() => visitsQuery.refetch()} />
      ) : visitsQuery.isLoading ? (
        <div className="space-y-3">
          <div className="flex gap-2">
            <Skeleton className="h-9 w-32" />
            <Skeleton className="h-9 w-24" />
            <Skeleton className="h-9 w-44" />
          </div>
          <Skeleton className="h-24" />
          <Skeleton className="h-24" />
          <Skeleton className="h-24" />
        </div>
      ) : (
        <Tabs defaultValue="waiting">
          <div className="max-w-full overflow-x-auto">
            <TabsList>
              <TabsTrigger value="waiting">
                {t("pages.visits.waitingQueue")} ({counts.waiting})
              </TabsTrigger>
              <TabsTrigger value="active">
                {t("common.active")} ({counts.active})
              </TabsTrigger>
              <TabsTrigger value="discharge">
                {t("pages.visits.readyDischarge")} ({counts.discharge})
              </TabsTrigger>
            </TabsList>
          </div>

          <TabsContent value="waiting">
            <WaitingQueue
              visits={waiting}
              onAssign={canManageVisits ? assignProvider : undefined}
              onTake={canTakeVisits ? takeVisit : undefined}
            />
          </TabsContent>

          <TabsContent value="active">
            <ActiveEncounters
              visits={active}
              onMarkReady={canDischargeVisits ? setReadyTarget : undefined}
            />
          </TabsContent>

          <TabsContent value="discharge">
            <ActiveEncounters
              visits={dischargeReady}
              onComplete={canDischargeVisits ? setCompleteTarget : undefined}
            />
          </TabsContent>
        </Tabs>
      )}

      <ProviderAssignmentDialog
        open={Boolean(assigningVisit)}
        onOpenChange={(open) => !open && setAssigningVisit(null)}
        visit={assigningVisit}
        doctors={assignmentProvidersQuery.data?.data ?? []}
        providersLoading={assignmentProvidersQuery.isLoading}
        loading={assignVisitProvider.isPending}
        onConfirm={confirmProviderAssignment}
      />
      <ConfirmDialog
        open={Boolean(readyTarget)}
        onOpenChange={(open) => !open && setReadyTarget(null)}
        title={t("pages.visits.readyVisitTitle", { patient: readyTarget?.patientName ?? "" })}
        description={t("pages.visits.readyVisitDesc")}
        confirmLabel={t("pages.visits.markReady")}
        loading={updateVisit.isPending}
        onConfirm={() => {
          if (readyTarget) return markReady(readyTarget);
        }}
      />
      <ConfirmDialog
        open={Boolean(completeTarget)}
        onOpenChange={(open) => !open && setCompleteTarget(null)}
        title={t("pages.visits.completeVisitTitle", { patient: completeTarget?.patientName ?? "" })}
        description={t("pages.visits.completeVisitDesc")}
        confirmLabel={t("pages.visits.completeVisit")}
        loading={updateVisit.isPending}
        onConfirm={() => {
          if (completeTarget) return completeVisit(completeTarget);
        }}
      />
    </>
  );
}

function estimateAvgWait(waiting: Visit[]): number {
  const samples = waiting
    .map((v) =>
      visitWaitMinutes(v),
    )
    .filter((n): n is number => n != null);
  if (samples.length === 0) return 0;
  return Math.round(samples.reduce((s, n) => s + n, 0) / samples.length);
}
