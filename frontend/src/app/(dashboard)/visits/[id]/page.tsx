"use client";

import { Activity, CheckCircle2, ClipboardList, FileText, LogOut, Stethoscope } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";

import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { AcuityBadge } from "@/components/visits/acuity-badge";
import { ProviderAssignmentDialog } from "@/components/visits/provider-assignment-dialog";
import { VisitStatusBadge } from "@/components/visits/visit-status-badge";
import { VitalsStrip } from "@/components/visits/vitals-strip";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@/components/ui/tabs";
import { routes } from "@/config/routes";
import { useI18n, type TranslationKey } from "@/i18n";
import { enumLabel } from "@/i18n/enum-labels";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { ROLES } from "@/lib/constants/roles";
import { useAppointmentProviders } from "@/lib/hooks/use-appointments";
import { useClinicalNotes } from "@/lib/hooks/use-clinical";
import { useAssignVisitProvider, useTakeVisit, useUpdateVisit, useVisit } from "@/lib/hooks/use-visits";
import { formatDate, formatDateTime, formatRelative, initials } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import { type AppointmentType } from "@/types/appointment";
import { type VisitType } from "@/types/visit";

const VISIT_TYPE_LABEL_KEY: Record<VisitType, TranslationKey> = {
  outpatient: "visit.type.outpatient",
  inpatient: "visit.type.inpatient",
  emergency: "visit.type.emergency",
  telehealth: "visit.type.telehealth",
};

const SERVICE_TYPE_LABEL_KEY: Record<AppointmentType, TranslationKey> = {
  consultation: "appointment.type.consultation",
  follow_up: "appointment.type.follow_up",
  procedure: "appointment.type.procedure",
  lab: "appointment.type.lab",
  imaging: "appointment.type.imaging",
  telehealth: "appointment.type.telehealth",
};

export default function VisitDetailPage() {
  const { t } = useI18n();
  const params = useParams<{ id: string }>();
  const currentUser = useAuthStore((s) => s.user);
  const userRole = currentUser?.role;
  const canManageVisits = hasCapability(userRole, "VISITS_MANAGE");
  const canViewClinical = hasCapability(userRole, "CLINICAL_VIEW");
  const visitQuery = useVisit(params.id);
  const notesQuery = useClinicalNotes(
    { visitId: canViewClinical ? visitQuery.data?.id : undefined, pageSize: 100 },
    { enabled: canViewClinical && Boolean(visitQuery.data?.id) },
  );
  const providersQuery = useAppointmentProviders(
    {
      page: 1,
      pageSize: 100,
      departmentId: visitQuery.data?.departmentId || undefined,
    },
    { enabled: canManageVisits && Boolean(visitQuery.data) },
  );
  const updateVisit = useUpdateVisit();
  const assignVisitProvider = useAssignVisitProvider();
  const takeVisitMutation = useTakeVisit();
  const visit = visitQuery.data;
  const clinicalNotes = canViewClinical ? notesQuery.data ?? [] : [];
  const [completeOpen, setCompleteOpen] = useState(false);
  const [assignOpen, setAssignOpen] = useState(false);

  async function updateStatus(status: "with_provider" | "ready_for_discharge" | "completed") {
    if (!visit) return;
    if (status === "with_provider" && currentUser?.role !== ROLES.DOCTOR) {
      toastError(t("pages.visits.takeUnavailable"), t("pages.visits.takeDoctorOnly"));
      return;
    }
    try {
      if (status === "with_provider") {
        await takeVisitMutation.mutateAsync(visit.id);
      } else {
        await updateVisit.mutateAsync({
          id: visit.id,
          payload: {
            status,
            dischargedAt: status === "completed" ? new Date().toISOString() : undefined,
          },
        });
      }
      toastSaved(
        status === "with_provider"
          ? `${t("pages.visits.startVisit")}: ${visit.patientName}`
          : status === "ready_for_discharge"
            ? `${t("pages.visits.readyToast")}: ${visit.patientName}`
            : `${t("pages.visits.completedToast")}: ${visit.patientName}`,
      );
      setCompleteOpen(false);
    } catch (error) {
      toastError(t("pages.visits.toastUpdateError"), getApiErrorMessage(error));
    }
  }

  async function assignProvider(doctorId: string) {
    if (!visit) return;
    try {
      const updated = await assignVisitProvider.mutateAsync({
        id: visit.id,
        doctorId,
      });
      toastSaved(`${t("pages.visits.providerAssigned")}: ${updated.patientName}`, updated.doctorName);
      setAssignOpen(false);
    } catch (error) {
      toastError(t("pages.visits.toastUpdateError"), getApiErrorMessage(error));
    }
  }

  if (visitQuery.isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-24" />
        <Skeleton className="h-80" />
      </div>
    );
  }

  if (visitQuery.isError || !visit) {
    return <ErrorState description={getApiErrorMessage(visitQuery.error)} onRetry={() => visitQuery.refetch()} />;
  }

  return (
    <>
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("pages.visits.title"), href: routes.visits.list },
          { label: visit.encounterNumber },
        ]}
      />
      <PageHeader
        title={`${visit.patientName} · ${visit.encounterNumber}`}
        description={`${visit.departmentName} · ${visit.location ?? t("pages.visits.locationPending")}`}
        actions={
          <>
            <VisitStatusBadge status={visit.status} />
            {canManageVisits ? (
              <>
                <Button
                  variant="outline"
                  onClick={() => setAssignOpen(true)}
                >
                  <Stethoscope className="h-4 w-4" /> {t("pages.visits.reassign")}
                </Button>
                {visit.status === "checked_in" || visit.status === "triaged" ? (
                  <Button onClick={() => updateStatus("with_provider")}>
                    <Stethoscope className="h-4 w-4" />
                    {t("pages.visits.startVisit")}
                  </Button>
                ) : null}
                {visit.status === "with_provider" ? (
                  <Button onClick={() => updateStatus("ready_for_discharge")}>
                    <LogOut className="h-4 w-4" />
                    {t("pages.visits.markReady")}
                  </Button>
                ) : null}
                {visit.status === "ready_for_discharge" ? (
                  <Button onClick={() => setCompleteOpen(true)}>
                    <CheckCircle2 className="h-4 w-4" />
                    {t("pages.visits.completeVisit")}
                  </Button>
                ) : null}
              </>
            ) : null}
          </>
        }
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card>
          <CardContent className="space-y-4 p-5">
            <div className="flex items-center gap-3">
              <Avatar className="h-14 w-14">
                <AvatarFallback className="bg-primary/15 text-primary text-lg">
                  {initials(visit.patientName)}
                </AvatarFallback>
              </Avatar>
              <div>
                <p className="text-base font-semibold">{visit.patientName}</p>
                <p className="text-xs text-muted-foreground">
                  {t("common.mrn")} {visit.patientMrn} · {visit.patientSex ? t(`common.${visit.patientSex}` as TranslationKey) : "—"}
                  {visit.patientDob ? ` · ${t("common.dob")} ${formatDate(visit.patientDob)}` : ""}
                </p>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              <AcuityBadge level={visit.acuity} />
              <Badge variant="muted">{t(VISIT_TYPE_LABEL_KEY[visit.type])}</Badge>
              {visit.serviceType ? (
                <Badge variant="secondary">{t(SERVICE_TYPE_LABEL_KEY[visit.serviceType])}</Badge>
              ) : null}
            </div>
            <Button asChild variant="outline" size="sm" className="w-full">
              <Link href={routes.patients.chart(visit.patientId, { visitId: visit.id, returnTo: routes.visits.list })}>
                {t("patientChart.actions.openChart")}
              </Link>
            </Button>
            <div className="space-y-2 text-sm">
              <Row label={t("pages.visits.arrived")} value={visit.arrivedAt ? formatDateTime(visit.arrivedAt, "d MMM · HH:mm") : "—"} />
              <Row label={t("pages.visits.triaged")} value={visit.triagedAt ? formatRelative(visit.triagedAt) : "—"} />
              <Row label={t("pages.visits.seen")} value={visit.seenAt ? formatRelative(visit.seenAt) : "—"} />
              <Row label={t("checkIn.serviceType")} value={visit.serviceType ? t(SERVICE_TYPE_LABEL_KEY[visit.serviceType]) : "—"} />
              <Row label={t("pages.visits.doctor")} value={visit.doctorName ?? t("pages.visits.unassigned")} />
              <Row label={t("pages.visits.nurse")} value={visit.assignedNurseName ?? "—"} />
            </div>
          </CardContent>
        </Card>

        <div className="space-y-4 lg:col-span-2">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
              <CardTitle>{t("pages.visits.latestVitals")}</CardTitle>
              <span className="text-xs text-muted-foreground">
                {visit.latestVitals
                  ? `${t("pages.visits.captured")} ${formatRelative(visit.latestVitals.capturedAt)}`
                  : t("common.noData")}
              </span>
            </CardHeader>
            <CardContent>
              <VitalsStrip vitals={visit.latestVitals} />
            </CardContent>
          </Card>

          <Tabs defaultValue="overview">
            <TabsList>
              <TabsTrigger value="overview">
                <Activity className="mr-1 h-3.5 w-3.5" /> {t("pages.visits.overview")}
              </TabsTrigger>
              {canViewClinical ? (
                <TabsTrigger value="notes">
                  <FileText className="mr-1 h-3.5 w-3.5" /> {t("pages.visits.notes")}
                </TabsTrigger>
              ) : null}
              <TabsTrigger value="orders">
                <ClipboardList className="mr-1 h-3.5 w-3.5" /> {t("pages.visits.orders")}
              </TabsTrigger>
              <TabsTrigger value="discharge">{t("pages.visits.dischargePlan")}</TabsTrigger>
            </TabsList>

            <TabsContent value="overview">
              <Card>
                <CardHeader>
                  <CardTitle>{t("pages.visits.chiefComplaint")}</CardTitle>
                </CardHeader>
                <CardContent className="text-sm">
                  {visit.chiefComplaint ?? "—"}
                </CardContent>
              </Card>
            </TabsContent>

            {canViewClinical ? (
              <TabsContent value="notes">
                <Card>
                  <CardContent className="space-y-3 py-4">
                    {notesQuery.isLoading ? (
                      <>
                        <Skeleton className="h-20" />
                        <Skeleton className="h-20" />
                      </>
                    ) : notesQuery.isError ? (
                      <ErrorState
                        description={getApiErrorMessage(notesQuery.error)}
                        onRetry={() => notesQuery.refetch()}
                      />
                    ) : clinicalNotes.length === 0 ? (
                      <div className="py-8 text-center text-sm text-muted-foreground">
                        {t("pages.visits.notesEmpty")}
                      </div>
                    ) : (
                      clinicalNotes.map((note) => (
                        <article
                          key={note.id}
                          className="rounded-md border border-border bg-surface-elevated p-3"
                        >
                          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                            <div>
                              <p className="text-sm font-medium">{note.title}</p>
                              <p className="text-xs text-muted-foreground">
                                {note.author?.fullName ?? note.authorId} · {formatRelative(note.createdAt)}
                              </p>
                            </div>
                            <Badge variant={note.status === "signed" ? "default" : "muted"}>
                              {enumLabel(t, "clinical.noteStatus", note.status)}
                            </Badge>
                          </div>
                          <p className="whitespace-pre-wrap text-sm text-muted-foreground">
                            {note.body ?? note.subjective ?? note.objective ?? note.assessment ?? note.plan ?? "—"}
                          </p>
                        </article>
                      ))
                    )}
                  </CardContent>
                </Card>
              </TabsContent>
            ) : null}

            <TabsContent value="orders">
              <Card>
                <CardContent className="py-12 text-center text-sm text-muted-foreground">
                  {t("pages.visits.ordersEmpty")}
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="discharge">
              <Card>
                <CardContent className="py-12 text-center text-sm text-muted-foreground">
                  {t("pages.visits.dischargeEmpty")}
                </CardContent>
              </Card>
            </TabsContent>
          </Tabs>
        </div>
      </div>

      <ConfirmDialog
        open={completeOpen}
        onOpenChange={setCompleteOpen}
        title={t("pages.visits.completeVisitTitle", { patient: visit.patientName })}
        description={t("pages.visits.completeVisitDesc")}
        confirmLabel={t("pages.visits.completeVisit")}
        loading={updateVisit.isPending}
        onConfirm={() => updateStatus("completed")}
      />
      <ProviderAssignmentDialog
        open={assignOpen}
        onOpenChange={setAssignOpen}
        visit={visit}
        doctors={providersQuery.data?.data ?? []}
        providersLoading={providersQuery.isLoading}
        loading={assignVisitProvider.isPending}
        onConfirm={assignProvider}
      />
    </>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-3 border-b border-border/50 pb-1.5 last:border-b-0">
      <span className="text-xs uppercase tracking-wider text-muted-foreground">
        {label}
      </span>
      <span className="text-right text-sm">{value}</span>
    </div>
  );
}
