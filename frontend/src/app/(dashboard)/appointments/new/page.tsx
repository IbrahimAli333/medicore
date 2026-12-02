"use client";

import { useSearchParams } from "next/navigation";

import { BookingForm } from "@/components/appointments/booking-form";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Skeleton } from "@/components/ui/skeleton";
import { careSettingAllowedByOperatingProfile } from "@/config/operating-profile";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { useAppointmentProviders } from "@/lib/hooks/use-appointments";
import { useDepartments } from "@/lib/hooks/use-departments";
import { usePatients } from "@/lib/hooks/use-patients";
import { useAuthStore } from "@/store/auth-store";

export default function NewAppointmentPage() {
  const { t } = useI18n();
  const searchParams = useSearchParams();
  const patientId = searchParams.get("patientId") ?? undefined;
  const userRole = useAuthStore((s) => s.user?.role);

  const departmentsQuery = useDepartments({ page: 1, pageSize: 200, status: "active" });
  const doctorsQuery = useAppointmentProviders({ page: 1, pageSize: 200 });
  const patientsQuery = usePatients({ page: 1, pageSize: 200 });

  const isLoading = departmentsQuery.isLoading || doctorsQuery.isLoading || patientsQuery.isLoading;
  const error = departmentsQuery.error ?? doctorsQuery.error ?? patientsQuery.error;
  const departments =
    departmentsQuery.data?.data.filter((department) =>
      careSettingAllowedByOperatingProfile(userRole, department.careSetting),
    ) ?? [];
  const departmentIds = new Set(departments.map((department) => department.id));
  const doctors =
    doctorsQuery.data?.data.filter((doctor) => !doctor.departmentId || departmentIds.has(doctor.departmentId)) ?? [];

  return (
    <>
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("pages.appointments.title"), href: routes.appointments.list },
          { label: t("pages.appointments.breadcrumbNew") },
        ]}
      />
      <PageHeader
        title={t("pages.appointments.bookTitle")}
        description={t("pages.appointments.bookDescription")}
      />
      {error ? (
        <ErrorState description={getApiErrorMessage(error)} onRetry={() => {
          departmentsQuery.refetch();
          doctorsQuery.refetch();
          patientsQuery.refetch();
        }} />
      ) : isLoading ? (
        <div className="space-y-4">
          <Skeleton className="h-40" />
          <Skeleton className="h-40" />
          <Skeleton className="h-60" />
        </div>
      ) : (
        <BookingForm
          departments={departments}
          doctors={doctors}
          patients={patientsQuery.data?.data ?? []}
          defaultPatientId={patientId}
        />
      )}
    </>
  );
}
