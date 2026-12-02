"use client";

import { useRouter, useSearchParams } from "next/navigation";

import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { PatientBanner } from "@/components/patients/patient-banner";
import {
  nextActionFromStage,
  PatientLifecycleStepper,
} from "@/components/patients/patient-lifecycle-stepper";
import { PatientSearchCombobox } from "@/components/patients/patient-search-combobox";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { CheckInFlow, CheckInPatientMissing } from "@/components/visits/check-in-flow";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { useAppointment } from "@/lib/hooks/use-appointments";
import { useDepartments } from "@/lib/hooks/use-departments";
import { usePatient, usePatients } from "@/lib/hooks/use-patients";
import { useVisits } from "@/lib/hooks/use-visits";
import { deriveLifecycle } from "@/lib/utils/patient";

/**
 * Operational check-in page. Routed to from:
 *   - Appointment row "Check in" action  →  ?appointmentId=…
 *   - Patient row "Check in"             →  ?patientId=…
 *   - Sidebar / nav (manual lookup)      →  no query string
 *
 * Receptionist flow:
 *   Lookup → identity check → insurance check → intake → send to queue.
 *
 * Sticky `<PatientBanner/>` keeps the patient context visible across every
 * step so the receptionist never has to scroll back to confirm "who am I
 * looking at?".
 */
export default function CheckInPage() {
  const { t } = useI18n();
  const params = useSearchParams();
  const router = useRouter();
  const patientIdParam = params.get("patientId");
  const appointmentIdParam = params.get("appointmentId");

  const appointmentQuery = useAppointment(appointmentIdParam ?? "");
  const appointment = appointmentQuery.data ?? null;
  const resolvedPatientId = patientIdParam ?? appointment?.patientId;
  const patientQuery = usePatient(resolvedPatientId ?? "");
  const visitsQuery = useVisits({ page: 1, pageSize: 25, patientId: resolvedPatientId ?? undefined });
  const departmentsQuery = useDepartments({ page: 1, pageSize: 200, status: "active" });
  const patient = patientQuery.data ?? null;
  const lifecycle = patient
    ? deriveLifecycle({
        patient,
        appointments: appointment ? [appointment] : [],
        visits: visitsQuery.data?.data ?? [],
      })
    : [];

  return (
    <>
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("pages.reception.title"), href: routes.reception },
          { label: t("pages.reception.checkIn") },
        ]}
      />

      <PageHeader
        title={t("pages.reception.checkInTitle")}
        description={
          appointment
            ? `${t("pages.reception.checkInScheduledDesc")} ${appointment.doctorName} · ${appointment.departmentName}`
            : t("pages.reception.checkInWalkInDesc")
        }
      />

      {appointmentQuery.isError || patientQuery.isError ? (
        <ErrorState
          description={getApiErrorMessage(appointmentQuery.error ?? patientQuery.error)}
          onRetry={() => {
            appointmentQuery.refetch();
            patientQuery.refetch();
          }}
        />
      ) : appointmentQuery.isLoading || patientQuery.isLoading ? (
        <div className="space-y-4">
          <Skeleton className="h-24" />
          <Skeleton className="h-96" />
        </div>
      ) : !patient ? (
        <PatientLookup
          missingMessage={
            resolvedPatientId
              ? t("pages.reception.noPatientFound")
              : t("pages.reception.noPatientSelected")
          }
          onSelect={(id) => router.push(`${routes.checkIn}?patientId=${id}`)}
        />
      ) : (
        <>
          <PatientBanner
            patient={patient}
            sticky
            status={{
              label: appointment ? t("pages.reception.hasAppointment") : t("pages.reception.walkIn"),
              tone: appointment ? "default" : "warning",
            }}
          />

          <PatientLifecycleStepper
            stages={lifecycle}
            nextAction={nextActionFromStage(lifecycle, patient.id)}
            hideOnSmall
          />

          {!appointment && departmentsQuery.isError ? (
            <ErrorState
              title={t("pages.reception.departmentsUnavailable")}
              description={getApiErrorMessage(departmentsQuery.error)}
              onRetry={() => departmentsQuery.refetch()}
            />
          ) : !appointment && departmentsQuery.isLoading ? (
            <div className="space-y-4">
              <Skeleton className="h-24" />
              <Skeleton className="h-96" />
            </div>
          ) : (
            <CheckInFlow
              patient={patient}
              appointment={appointment ?? undefined}
              departments={departmentsQuery.data?.data ?? []}
            />
          )}
        </>
      )}
    </>
  );
}

function PatientLookup({ missingMessage, onSelect }: { missingMessage: string; onSelect: (id: string) => void }) {
  const { t } = useI18n();
  const patientsQuery = usePatients({ page: 1, pageSize: 200 });
  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="space-y-3 p-5">
          <p className="text-sm font-medium">{t("pages.reception.findPatient")}</p>
          <PatientSearchCombobox
            patients={patientsQuery.data?.data ?? []}
            autoFocus
            onSelect={(p) => onSelect(String(p.id))}
            placeholder={t("patientSearch.placeholder")}
          />
          <p className="text-[11px] text-muted-foreground">
            {t("pages.reception.recentPatientsHint")}
          </p>
        </CardContent>
      </Card>

      <CheckInPatientMissing message={missingMessage} />
    </div>
  );
}
