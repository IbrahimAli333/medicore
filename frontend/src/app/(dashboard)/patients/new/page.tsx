"use client";

import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { PatientRegistrationFlow } from "@/components/patients/patient-registration-flow";
import { PageHeader } from "@/components/shared/page-header";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";

export default function NewPatientPage() {
  const { t } = useI18n();
  return (
    <>
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("pages.patients.title"), href: routes.patients.list },
          { label: t("pages.patients.registerBreadcrumb") },
        ]}
      />
      <PageHeader
        title={t("pages.patients.registerTitle")}
        description={t("pages.patients.registerDescription")}
      />
      <PatientRegistrationFlow />
    </>
  );
}
