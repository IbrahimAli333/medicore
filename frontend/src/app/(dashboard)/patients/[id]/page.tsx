"use client";

import { FilePlus2, Pencil, Phone } from "lucide-react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";

import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { OutpatientChartWorkspace } from "@/components/patients/outpatient-chart-workspace";
import {
  PatientForm,
  patientFormToPayload,
  patientToFormValues,
  type PatientFormValues,
} from "@/components/patients/patient-form";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetBody,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { routes } from "@/config/routes";
import { useI18n, type TranslationKey } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { usePatient, useUpdatePatient } from "@/lib/hooks/use-patients";
import { formatDate } from "@/lib/utils/format";
import { useAuthStore } from "@/store/auth-store";

export default function PatientDetailPage() {
  const { t, locale } = useI18n();
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const searchParams = useSearchParams();
  const [editing, setEditing] = useState(false);
  const userRole = useAuthStore((s) => s.user?.role);
  const canManagePatients = hasCapability(userRole, "PATIENTS_MANAGE");
  const canManageAppointments = hasCapability(userRole, "APPOINTMENTS_MANAGE");
  const canManageClinical = hasCapability(userRole, "CLINICAL_MANAGE");
  const canSignClinical = hasCapability(userRole, "CLINICAL_SIGN");
  const patientQuery = usePatient(params.id);
  const updatePatient = useUpdatePatient();
  const patient = patientQuery.data;

  async function submitEdit(values: PatientFormValues) {
    if (!patient) return;
    await updatePatient.mutateAsync({
      id: patient.id,
      payload: patientFormToPayload(values),
    });
    setEditing(false);
  }

  if (patientQuery.isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-24" />
        <Skeleton className="h-80" />
      </div>
    );
  }

  if (patientQuery.isError || !patient) {
    return <ErrorState description={getApiErrorMessage(patientQuery.error)} onRetry={() => patientQuery.refetch()} />;
  }

  return (
    <>
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("pages.patients.title"), href: routes.patients.list },
          { label: `${patient.firstName} ${patient.lastName}` },
        ]}
      />

      <PageHeader
        title={`${patient.firstName} ${patient.lastName}`}
        description={`${t("patientChart.fields.mrn")} ${patient.mrn} · ${t("patientChart.fields.dob")} ${formatDate(patient.dateOfBirth, "d MMM yyyy", locale)} · ${sexLabel(patient.sex, t)}`}
        actions={
          <>
            {patient.phone ? (
              <Button variant="outline" asChild>
                <a href={`tel:${patient.phone}`}>
                  <Phone className="h-4 w-4" /> {t("patientChart.actions.call")}
                </a>
              </Button>
            ) : null}
            {canManageAppointments ? (
              <Button variant="outline" onClick={() => router.push(`${routes.appointments.new}?patientId=${patient.id}&patient=${encodeURIComponent(`${patient.firstName} ${patient.lastName}`)}`)}>
                <FilePlus2 className="h-4 w-4" /> {t("pages.appointments.new")}
              </Button>
            ) : null}
            {canManagePatients ? (
              <Button onClick={() => setEditing(true)}>
                <Pencil className="h-4 w-4" /> {t("common.edit")}
              </Button>
            ) : null}
          </>
        }
      />

      <OutpatientChartWorkspace
        patient={patient}
        role={userRole}
        requestedTab={searchParams.get("tab")}
        activeVisitId={searchParams.get("visitId")}
        returnTo={searchParams.get("returnTo")}
        canManageAppointments={canManageAppointments}
        canManageClinical={canManageClinical}
        canSignClinical={canSignClinical}
      />

      <Sheet open={editing} onOpenChange={setEditing}>
        <SheetContent className="w-screen max-w-full overflow-hidden sm:max-w-3xl md:max-w-3xl">
          <SheetHeader className="px-4 sm:px-6">
            <SheetTitle>{t("patientChart.edit.title")}</SheetTitle>
            <SheetDescription>{t("patientChart.edit.description")}</SheetDescription>
          </SheetHeader>
          <SheetBody className="px-4 py-4 sm:px-6 sm:py-5">
            <PatientForm
              mode="edit"
              defaultValues={patientToFormValues(patient)}
              isPending={updatePatient.isPending}
              onSubmitted={submitEdit}
            />
          </SheetBody>
        </SheetContent>
      </Sheet>
    </>
  );
}

function sexLabel(sex: string | null | undefined, t: (key: TranslationKey) => string): string {
  if (sex === "female") return t("common.female");
  if (sex === "male") return t("common.male");
  if (sex === "other") return t("common.other");
  return t("common.unknown");
}
