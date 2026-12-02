"use client";

import { Ban, CheckCircle2, LogIn, Video } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { type ReactNode, useState } from "react";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { AppointmentStatusBadge } from "@/components/appointments/appointment-status-badge";
import { AppointmentTypeBadge } from "@/components/appointments/appointment-type-badge";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import {
  PatientBanner,
  PatientBannerSkeleton,
} from "@/components/patients/patient-banner";
import {
  nextActionFromStage,
  PatientLifecycleStepper,
} from "@/components/patients/patient-lifecycle-stepper";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { routes } from "@/config/routes";
import { useI18n, type TranslationKey } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { useAppointment, useUpdateAppointment } from "@/lib/hooks/use-appointments";
import { usePatient } from "@/lib/hooks/use-patients";
import { formatDateTime } from "@/lib/utils/format";
import { deriveLifecycle } from "@/lib/utils/patient";
import { useAuthStore } from "@/store/auth-store";
import { type AppointmentType } from "@/types/appointment";

const APPOINTMENT_TYPE_KEY: Record<AppointmentType, TranslationKey> = {
  consultation: "appointment.type.consultation",
  follow_up: "appointment.type.follow_up",
  procedure: "appointment.type.procedure",
  lab: "appointment.type.lab",
  imaging: "appointment.type.imaging",
  telehealth: "appointment.type.telehealth",
};

export default function AppointmentDetailPage() {
  const { t } = useI18n();
  const params = useParams<{ id: string }>();
  const userRole = useAuthStore((s) => s.user?.role);
  const canManageAppointments = hasCapability(userRole, "APPOINTMENTS_MANAGE");
  const canManageVisits = hasCapability(userRole, "VISITS_MANAGE");
  const appointmentQuery = useAppointment(params.id);
  const updateAppointment = useUpdateAppointment();
  const appt = appointmentQuery.data;
  const patientQuery = usePatient(appt?.patientId ?? "");
  const patient = patientQuery.data;
  const lifecycle = patient
    ? deriveLifecycle({
        patient,
        appointments: appt ? [appt] : [],
      })
    : [];
  const canCheckIn =
    !!appt && (appt.status === "scheduled" || appt.status === "confirmed");
  const [cancelOpen, setCancelOpen] = useState(false);
  const [completeOpen, setCompleteOpen] = useState(false);

  // Check-in routes to /reception/check-in which runs identity + insurance +
  // vitals verification, then calls `createVisit` itself. Keeping the
  // mutation gated behind the dedicated flow avoids "wrong patient" errors.

  if (appointmentQuery.isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-24" />
        <Skeleton className="h-80" />
      </div>
    );
  }

  if (appointmentQuery.isError || !appt) {
    return <ErrorState description={getApiErrorMessage(appointmentQuery.error)} onRetry={() => appointmentQuery.refetch()} />;
  }

  return (
    <>
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("pages.appointments.title"), href: routes.appointments.list },
          { label: appt.id },
        ]}
      />
      <PageHeader
        title={`${appt.patientName} · ${t(APPOINTMENT_TYPE_KEY[appt.type])}`}
        description={formatDateTime(appt.startAt, "EEEE, d MMMM, HH:mm")}
        actions={
          <>
            <AppointmentStatusBadge status={appt.status} />
            {appt.joinUrl ? (
              <Button asChild variant="outline">
                <a href={appt.joinUrl} target="_blank" rel="noreferrer">
                  <Video className="h-4 w-4" /> {t("pages.appointments.joinVisit")}
                </a>
              </Button>
            ) : null}
            {canManageVisits ? (
              <Button
                asChild
                disabled={!canCheckIn}
                title={
                  canCheckIn
                    ? t("pages.appointments.verifyIdentityInsurance")
                    : t("pages.appointments.alreadyCheckedIn")
                }
              >
                <Link
                  href={
                    canCheckIn
                      ? `${routes.checkIn}?appointmentId=${appt.id}`
                      : "#"
                  }
                >
                  <LogIn className="h-4 w-4" /> {t("pages.reception.checkIn")}
                </Link>
              </Button>
            ) : null}
          </>
        }
      />

      {patientQuery.isLoading ? (
        <PatientBannerSkeleton />
      ) : patient ? (
        <PatientBanner
          patient={patient}
          status={
            canCheckIn
              ? { label: t("pages.appointments.awaitingCheckInStatus"), tone: "warning" }
              : appt.status === "checked_in"
              ? { label: t("common.checkedIn"), tone: "default" }
              : appt.status === "completed"
              ? { label: t("pages.appointments.visitComplete"), tone: "success" }
              : undefined
          }
        />
      ) : null}

      {patient && lifecycle.length > 0 ? (
        <PatientLifecycleStepper
          stages={lifecycle}
          nextAction={
            canCheckIn
              ? {
                  labelKey: "patientLifecycle.action.checkIn",
                  href: `${routes.checkIn}?appointmentId=${appt.id}`,
                  icon: LogIn,
                }
              : nextActionFromStage(lifecycle, patient.id)
          }
          hideOnSmall
        />
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>{t("pages.appointments.visitSummary")}</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-3 text-sm md:grid-cols-2">
          <Row label={t("pages.appointments.reason")} value={appt.reason ?? "—"} />
          <Row label={t("common.type")} value={<AppointmentTypeBadge type={appt.type} />} />
          <Row label={t("common.duration")} value={`${appt.durationMinutes} ${t("common.minutes")}`} />
          <Row label={t("common.department")} value={appt.departmentName} />
          <Row label={t("pages.appointments.clinician")} value={appt.doctorName} />
          <Row label={t("common.location")} value={appt.location ?? "—"} />
        </CardContent>
      </Card>

      {canManageAppointments ? (
        <Card>
          <CardHeader>
            <CardTitle>{t("pages.appointments.actions")}</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              disabled={appt.status === "completed" || appt.status === "cancelled"}
              onClick={() => setCompleteOpen(true)}
            >
              <CheckCircle2 className="h-4 w-4" /> {t("pages.appointments.markComplete")}
            </Button>
            <Button
              variant="outline"
              className="text-destructive hover:text-destructive"
              disabled={appt.status === "completed" || appt.status === "cancelled"}
              onClick={() => setCancelOpen(true)}
            >
              <Ban className="h-4 w-4" /> {t("common.cancel")}
            </Button>
          </CardContent>
        </Card>
      ) : null}

      <ConfirmDialog
        open={completeOpen}
        onOpenChange={setCompleteOpen}
        title={t("pages.appointments.markCompleteTitle")}
        description={t("pages.appointments.markCompleteDesc")}
        confirmLabel={t("pages.appointments.markComplete")}
        loading={updateAppointment.isPending}
        onConfirm={async () => {
          await updateAppointment.mutateAsync({
            id: appt.id,
            payload: { status: "completed" },
          });
          setCompleteOpen(false);
        }}
      />

      <ConfirmDialog
        open={cancelOpen}
        onOpenChange={setCancelOpen}
        title={t("pages.appointments.cancelTitle")}
        description={t("pages.appointments.cancelDesc")}
        confirmLabel={t("pages.appointments.cancelAppointment")}
        cancelLabel={t("pages.appointments.keepIt")}
        destructive
        loading={updateAppointment.isPending}
        onConfirm={async () => {
          await updateAppointment.mutateAsync({
            id: appt.id,
            payload: { status: "cancelled" },
          });
          setCancelOpen(false);
        }}
      />
    </>
  );
}

function Row({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-3 border-b border-border/50 pb-2 last:border-b-0">
      <span className="text-xs uppercase tracking-wider text-muted-foreground">
        {label}
      </span>
      <span className="text-right">{value}</span>
    </div>
  );
}
