"use client";

import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  CalendarClock,
  CalendarPlus,
  ClipboardList,
  FilePlus2,
  FlaskConical,
  NotebookPen,
  Pill,
  Receipt,
  ScanLine,
  ShieldAlert,
  Stethoscope,
  Wallet,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";

import { AppointmentStatusBadge } from "@/components/appointments/appointment-status-badge";
import { InvoiceStatusBadge } from "@/components/billing/billing-status-badge";
import { ClinicalChartPanel } from "@/components/clinical/clinical-chart-panel";
import {
  ImagingOrderStatusBadge,
  ImagingPriorityBadge,
  ModalityChip,
  ReportStatusBadge,
} from "@/components/imaging/imaging-badges";
import {
  LabOrderStatusBadge,
  LabPriorityBadge,
  ResultFlagChip,
} from "@/components/laboratory/lab-badges";
import { ActivityEventFeed } from "@/components/notifications/activity-event-feed";
import { PatientBanner } from "@/components/patients/patient-banner";
import {
  ControlledSubstanceBadge,
  HighAlertMedicationBadge,
  MedicationOrderStatusBadge,
  MedicationPriorityBadge,
} from "@/components/pharmacy/pharmacy-badges";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { DataTable, type Column } from "@/components/shared/data-table";
import { VisitStatusBadge } from "@/components/visits/visit-status-badge";
import { VitalsStrip } from "@/components/visits/vitals-strip";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  AuthorizationStatusBadge,
  ClaimStatusBadge,
  EligibilityStatusBadge,
  PolicyStatusBadge,
} from "@/components/insurance/claim-status-badge";
import { routes } from "@/config/routes";
import { useI18n, type TranslationKey } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { ROLES, type Role } from "@/lib/constants/roles";
import { useAppointments } from "@/lib/hooks/use-appointments";
import { useBillingInvoices } from "@/lib/hooks/use-billing";
import {
  useInsuranceAuthorizations,
  useInsuranceClaims,
  useInsurancePolicies,
} from "@/lib/hooks/use-insurance";
import { usePatientImagingHistory } from "@/lib/hooks/use-imaging";
import { usePatientLabHistory } from "@/lib/hooks/use-laboratory";
import { usePatientMedicationHistory } from "@/lib/hooks/use-pharmacy";
import { useVisits } from "@/lib/hooks/use-visits";
import { cn } from "@/lib/utils/cn";
import {
  formatCurrency,
  formatDate,
  formatDateTime,
  formatPhone,
  formatRelative,
} from "@/lib/utils/format";
import { type Appointment } from "@/types/appointment";
import { type BillingInvoice } from "@/types/billing";
import { type ImagingOrder } from "@/types/imaging";
import { type Claim, type InsuranceAuthorization } from "@/types/insurance";
import { type LabOrder, type ResultFlag } from "@/types/laboratory";
import { type Patient } from "@/types/patient";
import { type MedicationOrder } from "@/types/pharmacy";
import { type Visit } from "@/types/visit";

type ChartTab =
  | "summary"
  | "visits"
  | "clinical"
  | "orders"
  | "labs"
  | "imaging"
  | "medications"
  | "billing"
  | "activity";

interface ChartTabDef {
  id: ChartTab;
  labelKey: TranslationKey;
  icon: React.ElementType;
}

interface OutpatientChartWorkspaceProps {
  patient: Patient;
  role?: Role | null;
  requestedTab?: string | null;
  activeVisitId?: string | null;
  returnTo?: string | null;
  canManageAppointments: boolean;
  canManageClinical: boolean;
  canSignClinical: boolean;
}

const ACTIVE_VISIT_STATUSES = new Set<Visit["status"]>([
  "checked_in",
  "triaged",
  "with_provider",
  "ready_for_discharge",
]);

const APPOINTMENT_TYPE_KEYS: Record<Appointment["type"], TranslationKey> = {
  consultation: "appointment.type.consultation",
  follow_up: "appointment.type.follow_up",
  procedure: "appointment.type.procedure",
  lab: "appointment.type.lab",
  imaging: "appointment.type.imaging",
  telehealth: "appointment.type.telehealth",
};

const DEPARTMENT_NAME_KEYS: Record<string, TranslationKey> = {
  administration: "careSetting.administration",
  billing: "careSetting.billing",
  cardiology: "careSetting.cardiology",
  dentistry: "careSetting.dentistry",
  emergency: "careSetting.emergency",
  "emergency department": "careSetting.emergency",
  icu: "careSetting.icu",
  "intensive care": "careSetting.icu",
  laboratory: "careSetting.laboratory",
  pharmacy: "careSetting.pharmacy",
  radiology: "careSetting.radiology",
  traumatology: "careSetting.traumatology",
};

export function OutpatientChartWorkspace({
  patient,
  role,
  requestedTab,
  activeVisitId,
  returnTo,
  canManageAppointments,
  canManageClinical,
  canSignClinical,
}: OutpatientChartWorkspaceProps) {
  const { t } = useI18n();
  const returnHref = safeReturnHref(returnTo, defaultReturnHref(role));
  const canViewVisits = hasCapability(role, "VISITS_VIEW");
  const canViewAppointments = hasCapability(role, "APPOINTMENTS_VIEW");
  const canViewLabs = hasCapability(role, "LABORATORY_VIEW");
  const canViewImaging = hasCapability(role, "RADIOLOGY_VIEW");
  const canViewPharmacy = hasCapability(role, "PHARMACY_VIEW");
  const canViewInsurance = hasCapability(role, "INSURANCE_VIEW");
  const canViewBilling = hasCapability(role, "BILLING_VIEW");
  const canViewActivity = hasCapability(role, "NOTIFICATIONS_VIEW");
  const canSeeClinicalWorkflow =
    role === ROLES.ADMIN || role === ROLES.DOCTOR || role === ROLES.NURSE;

  const tabs = React.useMemo<ChartTabDef[]>(() => {
    const next: ChartTabDef[] = [
      { id: "summary", labelKey: "patientChart.tabs.summary", icon: Stethoscope },
    ];
    if (canViewVisits || canViewAppointments) {
      next.push({ id: "visits", labelKey: "patientChart.tabs.visits", icon: ClipboardList });
    }
    if (canSeeClinicalWorkflow) {
      next.push({ id: "clinical", labelKey: "patientChart.tabs.clinicalNotes", icon: NotebookPen });
      next.push({ id: "orders", labelKey: "patientChart.tabs.orders", icon: FilePlus2 });
    }
    if (canViewLabs) {
      next.push({ id: "labs", labelKey: "patientChart.tabs.labs", icon: FlaskConical });
    }
    if (canViewImaging) {
      next.push({ id: "imaging", labelKey: "patientChart.tabs.imaging", icon: ScanLine });
    }
    if (canViewPharmacy) {
      next.push({ id: "medications", labelKey: "patientChart.tabs.medications", icon: Pill });
    }
    if (canViewInsurance || canViewBilling) {
      next.push({ id: "billing", labelKey: "patientChart.tabs.billing", icon: Wallet });
    }
    if (canViewActivity) {
      next.push({ id: "activity", labelKey: "patientChart.tabs.activity", icon: Activity });
    }
    return next;
  }, [
    canSeeClinicalWorkflow,
    canViewActivity,
    canViewAppointments,
    canViewBilling,
    canViewImaging,
    canViewInsurance,
    canViewLabs,
    canViewPharmacy,
    canViewVisits,
  ]);

  const requested = normalizeTab(requestedTab);
  const defaultTab = tabs.some((tab) => tab.id === requested) ? requested! : tabs[0]?.id ?? "summary";
  const [activeTab, setActiveTab] = React.useState<ChartTab>(defaultTab);
  const visibleTabIds = React.useMemo(() => new Set(tabs.map((tab) => tab.id)), [tabs]);

  React.useEffect(() => {
    setActiveTab((current) => {
      if (requested && visibleTabIds.has(requested)) return requested;
      return visibleTabIds.has(current) ? current : defaultTab;
    });
  }, [defaultTab, requested, visibleTabIds]);

  const showTab = React.useCallback((tab: ChartTab) => {
    if (visibleTabIds.has(tab)) setActiveTab(tab);
  }, [visibleTabIds]);

  return (
    <div className="space-y-4">
      <PatientBanner
        patient={patient}
        hideOpenChart
        sticky
        actions={
          <Button asChild size="sm" variant="outline">
            <Link href={returnHref}>
              <ArrowLeft className="h-3.5 w-3.5" />
              {t("patientChart.actions.returnToQueue")}
            </Link>
          </Button>
        }
      />

      <QuickActions
        patient={patient}
        canManageAppointments={canManageAppointments}
        canSeeClinicalWorkflow={canSeeClinicalWorkflow}
        canViewLabs={canViewLabs}
        canViewImaging={canViewImaging}
        canViewBilling={canViewBilling || canViewInsurance}
        returnHref={returnHref}
        onShowTab={showTab}
      />

      <Tabs value={activeTab} onValueChange={(value) => setActiveTab(value as ChartTab)}>
        <TabsList className="h-auto flex-wrap justify-start">
          {tabs.map((tab) => {
            const Icon = tab.icon;
            return (
              <TabsTrigger key={tab.id} value={tab.id}>
                <Icon className="mr-1 h-3.5 w-3.5" />
                {t(tab.labelKey)}
              </TabsTrigger>
            );
          })}
        </TabsList>

        <TabsContent value="summary" className="space-y-4">
          <PatientSummarySection
            patient={patient}
            canViewVisits={canViewVisits}
            canViewAppointments={canViewAppointments}
            activeVisitId={activeVisitId}
            returnHref={returnHref}
            onShowTab={showTab}
          />
        </TabsContent>

        {(canViewVisits || canViewAppointments) ? (
          <TabsContent value="visits" className="space-y-4">
            <PatientVisitsSection
              patientId={patient.id}
              canViewVisits={canViewVisits}
              canViewAppointments={canViewAppointments}
              activeVisitId={activeVisitId}
            />
          </TabsContent>
        ) : null}

        {canSeeClinicalWorkflow ? (
          <TabsContent value="clinical">
            <ClinicalChartPanel
              patientId={patient.id}
              patients={[patient]}
              canManage={canManageClinical}
              canSign={canSignClinical}
              compact
              initialTab="notes"
              defaultVisitId={activeVisitId ?? undefined}
            />
          </TabsContent>
        ) : null}

        {canSeeClinicalWorkflow ? (
          <TabsContent value="orders" className="space-y-4">
            <ClinicalOrdersSection
              patient={patient}
              activeVisitId={activeVisitId}
              canManageClinical={canManageClinical}
              canSignClinical={canSignClinical}
            />
          </TabsContent>
        ) : null}

        {canViewLabs ? (
          <TabsContent value="labs">
            <PatientLabsSection patientId={patient.id} />
          </TabsContent>
        ) : null}

        {canViewImaging ? (
          <TabsContent value="imaging">
            <PatientImagingSection patientId={patient.id} />
          </TabsContent>
        ) : null}

        {canViewPharmacy ? (
          <TabsContent value="medications">
            <PatientMedicationsSection patientId={patient.id} />
          </TabsContent>
        ) : null}

        {(canViewInsurance || canViewBilling) ? (
          <TabsContent value="billing" className="space-y-4">
            <PatientBillingInsuranceSection
              patientId={patient.id}
              canViewBilling={canViewBilling}
              canViewInsurance={canViewInsurance}
            />
          </TabsContent>
        ) : null}

        {canViewActivity ? (
          <TabsContent value="activity">
            <ActivityEventFeed
              patientId={patient.id}
              params={{ pageSize: 20 }}
              title={t("patientChart.timeline.title")}
            />
          </TabsContent>
        ) : null}
      </Tabs>
    </div>
  );
}

function QuickActions({
  patient,
  canManageAppointments,
  canSeeClinicalWorkflow,
  canViewLabs,
  canViewImaging,
  canViewBilling,
  returnHref,
  onShowTab,
}: {
  patient: Patient;
  canManageAppointments: boolean;
  canSeeClinicalWorkflow: boolean;
  canViewLabs: boolean;
  canViewImaging: boolean;
  canViewBilling: boolean;
  returnHref: string;
  onShowTab: (tab: ChartTab) => void;
}) {
  const { t } = useI18n();
  return (
    <div className="flex flex-wrap items-center gap-2 rounded-lg border border-border bg-surface px-3 py-2">
      {canSeeClinicalWorkflow ? (
        <>
          <Button size="sm" variant="outline" onClick={() => onShowTab("clinical")}>
            <NotebookPen className="h-4 w-4" />
            {t("patientChart.actions.addNote")}
          </Button>
          <Button size="sm" variant="outline" onClick={() => onShowTab("orders")}>
            <FilePlus2 className="h-4 w-4" />
            {t("patientChart.actions.createOrder")}
          </Button>
        </>
      ) : null}
      {canViewLabs ? (
        <Button size="sm" variant="outline" onClick={() => onShowTab("labs")}>
          <FlaskConical className="h-4 w-4" />
          {t("patientChart.actions.viewLabs")}
        </Button>
      ) : null}
      {canViewImaging ? (
        <Button size="sm" variant="outline" onClick={() => onShowTab("imaging")}>
          <ScanLine className="h-4 w-4" />
          {t("patientChart.actions.viewImaging")}
        </Button>
      ) : null}
      {canViewBilling ? (
        <Button size="sm" variant="outline" onClick={() => onShowTab("billing")}>
          <Receipt className="h-4 w-4" />
          {t("patientChart.actions.openBilling")}
        </Button>
      ) : null}
      {canManageAppointments ? (
        <Button asChild size="sm" variant="outline">
          <Link href={`${routes.appointments.new}?patientId=${patient.id}&patient=${encodeURIComponent(`${patient.firstName} ${patient.lastName}`)}`}>
            <CalendarPlus className="h-4 w-4" />
            {t("patientChart.actions.scheduleFollowUp")}
          </Link>
        </Button>
      ) : null}
      <Button asChild size="sm" variant="ghost" className="ml-auto">
        <Link href={returnHref}>
          <ArrowLeft className="h-4 w-4" />
          {t("patientChart.actions.returnToQueue")}
        </Link>
      </Button>
    </div>
  );
}

function PatientSummarySection({
  patient,
  canViewVisits,
  canViewAppointments,
  activeVisitId,
  returnHref,
  onShowTab,
}: {
  patient: Patient;
  canViewVisits: boolean;
  canViewAppointments: boolean;
  activeVisitId?: string | null;
  returnHref: string;
  onShowTab: (tab: ChartTab) => void;
}) {
  const { t, locale } = useI18n();
  const allergies = patient.allergies ?? [];

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1.4fr)_minmax(360px,0.8fr)]">
      <div className="space-y-4">
        {(canViewVisits || canViewAppointments) ? (
          <OutpatientVisitContext
            patient={patient}
            activeVisitId={activeVisitId}
            returnHref={returnHref}
            canViewVisits={canViewVisits}
            canViewAppointments={canViewAppointments}
            onShowTab={onShowTab}
          />
        ) : null}

        <Card>
          <CardHeader className="pb-3">
            <CardTitle>{t("patientChart.summary.identity")}</CardTitle>
            <CardDescription>{t("patientChart.summary.identityDesc")}</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-3 text-sm md:grid-cols-2">
            <InfoRow label={t("patientChart.fields.mrn")} value={patient.mrn} />
            <InfoRow label={t("patientChart.fields.dob")} value={formatDate(patient.dateOfBirth, "d MMM yyyy", locale)} />
            <InfoRow label={t("common.sex")} value={sexLabel(patient.sex, t)} />
            <InfoRow label={t("patientChart.fields.registered")} value={formatDate(patient.registeredAt, "d MMM yyyy", locale)} />
            <InfoRow label={t("patientChart.fields.email")} value={patient.email ?? "—"} />
            <InfoRow label={t("patientChart.fields.phone")} value={formatPhone(patient.phone)} />
            <InfoRow
              label={t("patientChart.fields.address")}
              value={patient.address ? [patient.address.line1, patient.address.city, patient.address.state, patient.address.postalCode].filter(Boolean).join(", ") : "—"}
              className="md:col-span-2"
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle>{t("patientForm.intakeInformation")}</CardTitle>
            <CardDescription>{t("patientForm.intakeInformationDesc")}</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-3 text-sm md:grid-cols-2">
            <InfoRow label={t("patientForm.identityNumber")} value={valueOrDash(patient.identityNumber)} />
            <InfoRow label={t("patientForm.organization")} value={valueOrDash(patient.organization)} />
            <InfoRow label={t("patientForm.socialGuaranteeNumber")} value={valueOrDash(patient.socialGuaranteeNumber)} />
            <InfoRow label={t("patientForm.archiveNumber")} value={valueOrDash(patient.archiveNumber)} />
            <InfoRow label={t("patientForm.fileNumber")} value={valueOrDash(patient.fileNumber)} />
            <InfoRow label={t("patientForm.bloodGroup")} value={valueOrDash(patient.bloodGroup)} />
            <InfoRow label={t("patientForm.workplace")} value={valueOrDash(patient.workplace)} />
            <InfoRow label={t("patientForm.preferredLanguage")} value={valueOrDash(patient.preferredLanguage)} />
            <InfoRow
              label={t("patientForm.priorityReason")}
              value={valueOrDash(patient.priorityReason)}
              className="md:col-span-2"
            />
          </CardContent>
        </Card>
      </div>

      <div className="space-y-4">
        <Card className={cn(allergies.length > 0 && "border-destructive/50")}>
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2">
              {allergies.length > 0 ? (
                <AlertTriangle className="h-4 w-4 text-destructive" />
              ) : (
                <ShieldAlert className="h-4 w-4 text-muted-foreground" />
              )}
              {t("patientChart.summary.alerts")}
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {allergies.length > 0 ? (
              <div className="flex flex-wrap gap-2">
                {allergies.map((allergy) => (
                  <Badge key={allergy} variant="destructive">
                    <AlertTriangle className="mr-1 h-3 w-3" />
                    {allergy}
                  </Badge>
                ))}
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">{t("patientChart.summary.nkda")}</p>
            )}
            <InfoRow label={t("common.insurance")} value={patient.primaryInsurance ?? t("common.selfPay")} />
            <InfoRow label={t("patientChart.fields.policy")} value={patient.insurancePolicyNumber ?? "—"} />
            <InfoRow
              label={t("patientChart.fields.emergencyContact")}
              value={patient.emergencyContact ? `${patient.emergencyContact.name} · ${patient.emergencyContact.phone}` : "—"}
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle>{t("patientChart.summary.notes")}</CardTitle>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            {patient.notes || t("patientChart.empty.noPatientNotes")}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

function OutpatientVisitContext({
  patient,
  activeVisitId,
  returnHref,
  canViewVisits,
  canViewAppointments,
  onShowTab,
}: {
  patient: Patient;
  activeVisitId?: string | null;
  returnHref: string;
  canViewVisits: boolean;
  canViewAppointments: boolean;
  onShowTab: (tab: ChartTab) => void;
}) {
  const { t, locale } = useI18n();
  const visitsQuery = useVisits(
    { page: 1, pageSize: 50, patientId: patient.id },
    { enabled: canViewVisits },
  );
  const appointmentsQuery = useAppointments(
    { page: 1, pageSize: 20, patientId: patient.id },
    { enabled: canViewAppointments },
  );
  const visits = canViewVisits ? visitsQuery.data?.data ?? [] : [];
  const appointments = canViewAppointments ? appointmentsQuery.data?.data ?? [] : [];
  const selectedVisit = selectCurrentVisit(visits, activeVisitId);
  const selectedAppointment = selectedVisit?.appointmentId
    ? appointments.find((appointment) => appointment.id === selectedVisit.appointmentId)
    : appointments.find((appointment) => appointment.status === "scheduled" || appointment.status === "confirmed");

  if ((canViewVisits && visitsQuery.isError) || (canViewAppointments && appointmentsQuery.isError)) {
    return (
      <ErrorState
        title={t("patientChart.errors.contextTitle")}
        description={getApiErrorMessage(visitsQuery.error ?? appointmentsQuery.error)}
        onRetry={() => {
          if (canViewVisits) visitsQuery.refetch();
          if (canViewAppointments) appointmentsQuery.refetch();
        }}
      />
    );
  }

  if ((canViewVisits && visitsQuery.isLoading) || (canViewAppointments && appointmentsQuery.isLoading)) {
    return (
      <Card>
        <CardContent className="h-40 animate-pulse bg-muted/30" />
      </Card>
    );
  }

  return (
    <Card className={cn(selectedVisit && "border-primary/40")}>
      <CardHeader className="flex flex-col gap-3 pb-3 lg:flex-row lg:items-start lg:justify-between">
        <div>
          <CardTitle className="flex items-center gap-2">
            <Stethoscope className="h-4 w-4 text-primary" />
            {t("patientChart.context.title")}
          </CardTitle>
          <CardDescription>{t("patientChart.context.description")}</CardDescription>
        </div>
        <div className="flex flex-wrap gap-2">
          {selectedVisit ? <VisitStatusBadge status={selectedVisit.status} /> : null}
          {selectedAppointment ? <AppointmentStatusBadge status={selectedAppointment.status} /> : null}
        </div>
      </CardHeader>
      <CardContent>
        {!selectedVisit && !selectedAppointment ? (
          <EmptyState
            icon={CalendarClock}
            title={t("patientChart.empty.noActiveVisit")}
            description={t("patientChart.empty.noActiveVisitDesc")}
            className="py-8"
          />
        ) : (
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(320px,0.8fr)]">
            <div className="grid gap-2 text-sm md:grid-cols-2">
              <InfoRow label={t("patientChart.fields.activeVisit")} value={selectedVisit?.encounterNumber ?? "—"} />
              <InfoRow label={t("patientChart.fields.reason")} value={selectedVisit?.chiefComplaint ?? selectedAppointment?.reason ?? "—"} />
              <InfoRow label={t("patientChart.fields.provider")} value={selectedVisit?.doctorName ?? selectedAppointment?.doctorName ?? "—"} />
              <InfoRow label={t("patientChart.fields.department")} value={departmentLabel(selectedVisit?.departmentName ?? selectedAppointment?.departmentName, t)} />
              <InfoRow label={t("patientChart.fields.arrived")} value={selectedVisit?.arrivedAt ? formatRelative(selectedVisit.arrivedAt, locale) : "—"} />
              <InfoRow label={t("patientChart.fields.appointment")} value={selectedAppointment ? `${formatDateTime(selectedAppointment.startAt, "d MMM · p", locale)} · ${appointmentTypeLabel(selectedAppointment.type, t)}` : "—"} />
            </div>
            <div className="rounded-md border border-border bg-surface p-3">
              <p className="mb-2 text-xs font-semibold uppercase tracking-widest text-muted-foreground">
                {t("patientChart.context.recentVitals")}
              </p>
              <VitalsStrip vitals={selectedVisit?.latestVitals} />
            </div>
            <div className="flex flex-wrap gap-2 lg:col-span-2">
              {selectedVisit ? (
                <Button asChild size="sm">
                  <Link href={routes.visits.detail(selectedVisit.id)}>
                    <ClipboardList className="h-4 w-4" />
                    {t("patientChart.actions.openVisit")}
                  </Link>
                </Button>
              ) : null}
              <Button size="sm" variant="outline" onClick={() => onShowTab("clinical")}>
                <NotebookPen className="h-4 w-4" />
                {t("patientChart.actions.addNote")}
              </Button>
              <Button size="sm" variant="outline" onClick={() => onShowTab("orders")}>
                <FilePlus2 className="h-4 w-4" />
                {t("patientChart.actions.createOrder")}
              </Button>
              <Button asChild size="sm" variant="ghost">
                <Link href={returnHref}>
                  <ArrowLeft className="h-4 w-4" />
                  {t("patientChart.actions.returnToQueue")}
                </Link>
              </Button>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function PatientVisitsSection({
  patientId,
  canViewVisits,
  canViewAppointments,
  activeVisitId,
}: {
  patientId: string;
  canViewVisits: boolean;
  canViewAppointments: boolean;
  activeVisitId?: string | null;
}) {
  return (
    <div className="space-y-4">
      {canViewVisits ? <VisitHistoryTable patientId={patientId} activeVisitId={activeVisitId} /> : null}
      {canViewAppointments ? <AppointmentHistoryTable patientId={patientId} /> : null}
    </div>
  );
}

function VisitHistoryTable({ patientId, activeVisitId }: { patientId: string; activeVisitId?: string | null }) {
  const { t, locale } = useI18n();
  const router = useRouter();
  const visitsQuery = useVisits({ page: 1, pageSize: 50, patientId });
  const rows = [...(visitsQuery.data?.data ?? [])].sort((a, b) =>
    (b.arrivedAt ?? "").localeCompare(a.arrivedAt ?? ""),
  );
  const columns = React.useMemo<Column<Visit>[]>(() => [
    {
      key: "visit",
      header: t("patientChart.fields.visit"),
      cell: (visit) => (
        <div className="flex flex-col">
          <span className="font-mono text-xs text-muted-foreground">{visit.encounterNumber}</span>
          <span className="line-clamp-1 text-sm">{visit.chiefComplaint ?? "—"}</span>
        </div>
      ),
    },
    { key: "status", header: t("common.status"), cell: (visit) => <VisitStatusBadge status={visit.status} /> },
    { key: "provider", header: t("patientChart.fields.provider"), cell: (visit) => visit.doctorName ?? "—" },
    { key: "department", header: t("common.department"), cell: (visit) => departmentLabel(visit.departmentName, t) },
    {
      key: "arrived",
      header: t("patientChart.fields.arrived"),
      cell: (visit) => visit.arrivedAt ? formatDateTime(visit.arrivedAt, "d MMM · p", locale) : "—",
      responsive: "md",
    },
  ], [locale, t]);

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle>{t("patientChart.visits.title")}</CardTitle>
        <CardDescription>{t("patientChart.visits.description")}</CardDescription>
      </CardHeader>
      <CardContent>
        <DataTable
          columns={columns}
          rows={rows}
          rowKey={(visit) => visit.id}
          onRowClick={(visit) => router.push(routes.visits.detail(visit.id))}
          isLoading={visitsQuery.isLoading}
          error={visitsQuery.isError ? { message: getApiErrorMessage(visitsQuery.error), onRetry: () => visitsQuery.refetch() } : null}
          emptyTitle={t("patientChart.empty.noVisits")}
          emptyDescription={t("patientChart.empty.noVisitsDesc")}
          density="compact"
          footerLeft={activeVisitId ? <span className="text-xs text-muted-foreground">{t("patientChart.context.currentVisitHighlighted")}</span> : null}
        />
      </CardContent>
    </Card>
  );
}

function AppointmentHistoryTable({ patientId }: { patientId: string }) {
  const { t, locale } = useI18n();
  const router = useRouter();
  const appointmentsQuery = useAppointments({ page: 1, pageSize: 50, patientId });
  const rows = [...(appointmentsQuery.data?.data ?? [])].sort((a, b) => b.startAt.localeCompare(a.startAt));
  const columns = React.useMemo<Column<Appointment>[]>(() => [
    {
      key: "time",
      header: t("pages.reception.time"),
      cell: (appointment) => (
        <span className="font-mono text-sm">{formatDateTime(appointment.startAt, "d MMM · p", locale)}</span>
      ),
    },
    { key: "status", header: t("common.status"), cell: (appointment) => <AppointmentStatusBadge status={appointment.status} /> },
    { key: "department", header: t("common.department"), cell: (appointment) => departmentLabel(appointment.departmentName, t) },
    { key: "provider", header: t("patientChart.fields.provider"), cell: (appointment) => appointment.doctorName },
    { key: "reason", header: t("patientChart.fields.reason"), cell: (appointment) => appointment.reason ?? "—", responsive: "md" },
  ], [locale, t]);

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle>{t("patientChart.visits.appointments")}</CardTitle>
      </CardHeader>
      <CardContent>
        <DataTable
          columns={columns}
          rows={rows}
          rowKey={(appointment) => appointment.id}
          onRowClick={(appointment) => router.push(routes.appointments.detail(appointment.id))}
          isLoading={appointmentsQuery.isLoading}
          error={appointmentsQuery.isError ? { message: getApiErrorMessage(appointmentsQuery.error), onRetry: () => appointmentsQuery.refetch() } : null}
          emptyTitle={t("patientChart.empty.noAppointments")}
          emptyDescription={t("patientChart.empty.noAppointmentsDesc")}
          density="compact"
        />
      </CardContent>
    </Card>
  );
}

function ClinicalOrdersSection({
  patient,
  activeVisitId,
  canManageClinical,
  canSignClinical,
}: {
  patient: Patient;
  activeVisitId?: string | null;
  canManageClinical: boolean;
  canSignClinical: boolean;
}) {
  return (
    <ClinicalChartPanel
      patientId={patient.id}
      patients={[patient]}
      canManage={canManageClinical}
      canSign={canSignClinical}
      compact
      initialTab="orders"
      defaultVisitId={activeVisitId ?? undefined}
    />
  );
}

function PatientLabsSection({ patientId }: { patientId: string }) {
  const { t, locale } = useI18n();
  const router = useRouter();
  const historyQuery = usePatientLabHistory(patientId);
  const rows = [...(historyQuery.data ?? [])].sort((a, b) => b.requestedAt.localeCompare(a.requestedAt));
  const columns = React.useMemo<Column<LabOrder>[]>(() => [
    {
      key: "order",
      header: t("patientChart.fields.order"),
      cell: (order) => (
        <div className="flex flex-col">
          <span className="font-mono text-xs text-muted-foreground">{order.orderNumber}</span>
          <span className="font-medium">{order.panelName}</span>
        </div>
      ),
    },
    { key: "priority", header: t("common.priority"), cell: (order) => <LabPriorityBadge priority={order.priority} /> },
    { key: "status", header: t("common.status"), cell: (order) => <LabOrderStatusBadge status={order.status} /> },
    { key: "flag", header: t("patientChart.fields.flag"), cell: (order) => {
      const worst = pickWorstLabFlag(order);
      return worst ? <ResultFlagChip flag={worst} compact /> : "—";
    } },
    {
      key: "requested",
      header: t("patientChart.fields.requested"),
      cell: (order) => formatDateTime(order.requestedAt, "d MMM · p", locale),
      responsive: "md",
    },
  ], [locale, t]);

  return (
    <Card>
      <CardHeader className="flex flex-col gap-2 pb-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <CardTitle>{t("patientChart.labs.title")}</CardTitle>
          <CardDescription>{t("patientChart.labs.description")}</CardDescription>
        </div>
        <Button asChild size="sm" variant="outline">
          <Link href={`${routes.laboratory.orders}?patientId=${patientId}`}>
            {t("common.viewAll")}
          </Link>
        </Button>
      </CardHeader>
      <CardContent>
        <DataTable
          columns={columns}
          rows={rows}
          rowKey={(order) => order.id}
          onRowClick={(order) => router.push(routes.laboratory.orderDetail(order.id))}
          isLoading={historyQuery.isLoading}
          error={historyQuery.isError ? { message: getApiErrorMessage(historyQuery.error), onRetry: () => historyQuery.refetch() } : null}
          emptyTitle={t("patientChart.empty.noLabs")}
          emptyDescription={t("patientChart.empty.noLabsDesc")}
          density="compact"
        />
      </CardContent>
    </Card>
  );
}

function PatientImagingSection({ patientId }: { patientId: string }) {
  const { t, locale } = useI18n();
  const router = useRouter();
  const historyQuery = usePatientImagingHistory(patientId);
  const rows = [...(historyQuery.data ?? [])].sort((a, b) => b.orderedAt.localeCompare(a.orderedAt));
  const columns = React.useMemo<Column<ImagingOrder>[]>(() => [
    {
      key: "order",
      header: t("patientChart.fields.order"),
      cell: (order) => (
        <div className="flex flex-col">
          <span className="font-mono text-xs text-muted-foreground">{order.orderNumber}</span>
          <span className="font-medium">{order.studyDescription}</span>
        </div>
      ),
    },
    { key: "modality", header: t("patientChart.fields.modality"), cell: (order) => <ModalityChip modality={order.modalityCode} /> },
    { key: "priority", header: t("common.priority"), cell: (order) => <ImagingPriorityBadge priority={order.priority} /> },
    { key: "status", header: t("common.status"), cell: (order) => <ImagingOrderStatusBadge status={order.status} /> },
    { key: "report", header: t("patientChart.fields.report"), cell: (order) => <ReportStatusBadge status={order.report?.status} />, responsive: "md" },
    {
      key: "ordered",
      header: t("patientChart.fields.ordered"),
      cell: (order) => formatDateTime(order.orderedAt, "d MMM · p", locale),
      responsive: "md",
    },
  ], [locale, t]);

  return (
    <Card>
      <CardHeader className="flex flex-col gap-2 pb-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <CardTitle>{t("patientChart.imaging.title")}</CardTitle>
          <CardDescription>{t("patientChart.imaging.description")}</CardDescription>
        </div>
        <Button asChild size="sm" variant="outline">
          <Link href={`${routes.imaging.orders}?patientId=${patientId}`}>
            {t("common.viewAll")}
          </Link>
        </Button>
      </CardHeader>
      <CardContent>
        <DataTable
          columns={columns}
          rows={rows}
          rowKey={(order) => order.id}
          onRowClick={(order) => router.push(routes.imaging.orderDetail(order.id))}
          isLoading={historyQuery.isLoading}
          error={historyQuery.isError ? { message: getApiErrorMessage(historyQuery.error), onRetry: () => historyQuery.refetch() } : null}
          emptyTitle={t("patientChart.empty.noImaging")}
          emptyDescription={t("patientChart.empty.noImagingDesc")}
          density="compact"
        />
      </CardContent>
    </Card>
  );
}

function PatientMedicationsSection({ patientId }: { patientId: string }) {
  const { t, locale } = useI18n();
  const router = useRouter();
  const historyQuery = usePatientMedicationHistory(patientId);
  const rows = [...(historyQuery.data ?? [])].sort((a, b) => b.orderedAt.localeCompare(a.orderedAt));
  const columns = React.useMemo<Column<MedicationOrder>[]>(() => [
    {
      key: "medication",
      header: t("patientChart.fields.medication"),
      cell: (order) => (
        <div className="flex flex-col">
          <span className="font-mono text-xs text-muted-foreground">{order.orderNumber}</span>
          <span className="font-medium">{order.medicationName}</span>
          <span className="text-xs text-muted-foreground">{order.dose}{order.doseUnit ? ` ${order.doseUnit}` : ""} · {order.frequency}</span>
        </div>
      ),
    },
    { key: "priority", header: t("common.priority"), cell: (order) => <MedicationPriorityBadge priority={order.priority} /> },
    { key: "status", header: t("common.status"), cell: (order) => <MedicationOrderStatusBadge status={order.status} /> },
    {
      key: "safety",
      header: t("patientChart.fields.safety"),
      cell: (order) => (
        <div className="flex flex-wrap gap-1">
          {order.controlledSubstance ? <ControlledSubstanceBadge schedule={order.controlledSchedule} /> : null}
          {order.highAlert ? <HighAlertMedicationBadge /> : null}
          {order.hasWarnings ? <Badge variant="warning"><AlertTriangle className="mr-1 h-3 w-3" />{t("patientChart.fields.warning")}</Badge> : null}
          {!order.controlledSubstance && !order.highAlert && !order.hasWarnings ? "—" : null}
        </div>
      ),
      responsive: "md",
    },
    {
      key: "ordered",
      header: t("patientChart.fields.ordered"),
      cell: (order) => formatDateTime(order.orderedAt, "d MMM · p", locale),
      responsive: "md",
    },
  ], [locale, t]);

  return (
    <Card>
      <CardHeader className="flex flex-col gap-2 pb-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <CardTitle>{t("patientChart.medications.title")}</CardTitle>
          <CardDescription>{t("patientChart.medications.description")}</CardDescription>
        </div>
        <Button asChild size="sm" variant="outline">
          <Link href={`${routes.pharmacy.orders}?patientId=${patientId}`}>
            {t("common.viewAll")}
          </Link>
        </Button>
      </CardHeader>
      <CardContent>
        <DataTable
          columns={columns}
          rows={rows}
          rowKey={(order) => order.id}
          onRowClick={(order) => router.push(routes.pharmacy.orderDetail(order.id))}
          isLoading={historyQuery.isLoading}
          error={historyQuery.isError ? { message: getApiErrorMessage(historyQuery.error), onRetry: () => historyQuery.refetch() } : null}
          emptyTitle={t("patientChart.empty.noMedications")}
          emptyDescription={t("patientChart.empty.noMedicationsDesc")}
          density="compact"
        />
      </CardContent>
    </Card>
  );
}

function PatientBillingInsuranceSection({
  patientId,
  canViewBilling,
  canViewInsurance,
}: {
  patientId: string;
  canViewBilling: boolean;
  canViewInsurance: boolean;
}) {
  return (
    <div className="space-y-4">
      {canViewInsurance ? <InsuranceSnapshot patientId={patientId} /> : null}
      {canViewBilling ? <BillingSnapshot patientId={patientId} /> : null}
    </div>
  );
}

function InsuranceSnapshot({ patientId }: { patientId: string }) {
  const { t } = useI18n();
  const policiesQuery = useInsurancePolicies({ page: 1, pageSize: 25, patientId });
  const claimsQuery = useInsuranceClaims({ page: 1, pageSize: 25, patientId });
  const authQuery = useInsuranceAuthorizations({ page: 1, pageSize: 25, patientId });
  const policies = policiesQuery.data?.data ?? [];
  const claims = claimsQuery.data?.data ?? [];
  const authorizations = authQuery.data?.data ?? [];

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
      <Card>
        <CardHeader className="flex flex-col gap-2 pb-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <CardTitle>{t("patientChart.billing.insuranceTitle")}</CardTitle>
            <CardDescription>{t("patientChart.billing.insuranceDesc")}</CardDescription>
          </div>
          <Button asChild size="sm" variant="outline">
            <Link href={`${routes.insurance.policies}?patientId=${patientId}`}>{t("common.viewAll")}</Link>
          </Button>
        </CardHeader>
        <CardContent>
          {policiesQuery.isLoading ? (
            <LoadingRows />
          ) : policiesQuery.isError ? (
            <ErrorState description={getApiErrorMessage(policiesQuery.error)} onRetry={() => policiesQuery.refetch()} />
          ) : policies.length === 0 ? (
            <EmptyState title={t("patientChart.empty.noPolicies")} description={t("patientChart.empty.noPoliciesDesc")} />
          ) : (
            <div className="divide-y divide-border rounded-lg border border-border">
              {policies.map((policy) => (
                <div key={policy.id} className="flex flex-col gap-2 px-3 py-2 text-sm">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <Link href={routes.insurance.policyDetail(policy.id)} className="font-medium hover:underline">
                      {policy.providerName} · {policy.planName}
                    </Link>
                    <div className="flex flex-wrap gap-1.5">
                      <PolicyStatusBadge status={policy.status} />
                      <EligibilityStatusBadge status={policy.eligibilityStatus} />
                    </div>
                  </div>
                  <p className="font-mono text-xs text-muted-foreground">{policy.policyNumber}</p>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex flex-col gap-2 pb-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <CardTitle>{t("patientChart.billing.claimsTitle")}</CardTitle>
            <CardDescription>{t("patientChart.billing.claimsDesc")}</CardDescription>
          </div>
          <Button asChild size="sm" variant="outline">
            <Link href={`${routes.insurance.claims}?patientId=${patientId}`}>{t("common.viewAll")}</Link>
          </Button>
        </CardHeader>
        <CardContent>
          {claimsQuery.isLoading || authQuery.isLoading ? (
            <LoadingRows />
          ) : claimsQuery.isError || authQuery.isError ? (
            <ErrorState
              description={getApiErrorMessage(claimsQuery.error ?? authQuery.error)}
              onRetry={() => {
                claimsQuery.refetch();
                authQuery.refetch();
              }}
            />
          ) : claims.length === 0 && authorizations.length === 0 ? (
            <EmptyState title={t("patientChart.empty.noClaims")} description={t("patientChart.empty.noClaimsDesc")} />
          ) : (
            <div className="space-y-3">
              {claims.map((claim) => <ClaimRow key={claim.id} claim={claim} />)}
              {authorizations.map((authorization) => <AuthorizationRow key={authorization.id} authorization={authorization} />)}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

function BillingSnapshot({ patientId }: { patientId: string }) {
  const { t, locale } = useI18n();
  const router = useRouter();
  const invoicesQuery = useBillingInvoices({ page: 1, pageSize: 25, patientId });
  const rows = invoicesQuery.data?.data ?? [];
  const columns = React.useMemo<Column<BillingInvoice>[]>(() => [
    {
      key: "invoice",
      header: t("common.invoices"),
      cell: (invoice) => (
        <div className="flex flex-col">
          <span className="font-mono text-xs text-muted-foreground">{invoice.invoiceNumber}</span>
          <span className="font-medium">{formatCurrency(invoice.balanceAmount)}</span>
        </div>
      ),
    },
    { key: "status", header: t("common.status"), cell: (invoice) => <InvoiceStatusBadge status={invoice.status} /> },
    { key: "claim", header: t("common.claims"), cell: (invoice) => invoice.claimNumber ?? "—" },
    { key: "patientResponsibility", header: t("patientChart.billing.patientBalance"), cell: (invoice) => formatCurrency(invoice.patientResponsibilityAmount), responsive: "md" },
    { key: "issued", header: t("patientChart.fields.issued"), cell: (invoice) => formatDate(invoice.issueDate, "d MMM yyyy", locale), responsive: "md" },
  ], [locale, t]);

  return (
    <Card>
      <CardHeader className="flex flex-col gap-2 pb-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <CardTitle>{t("patientChart.billing.invoicesTitle")}</CardTitle>
          <CardDescription>{t("patientChart.billing.invoicesDesc")}</CardDescription>
        </div>
        <Button asChild size="sm" variant="outline">
          <Link href={`${routes.billing.invoices}?patientId=${patientId}`}>{t("common.viewAll")}</Link>
        </Button>
      </CardHeader>
      <CardContent>
        <DataTable
          columns={columns}
          rows={rows}
          rowKey={(invoice) => invoice.id}
          onRowClick={(invoice) => router.push(routes.billing.invoiceDetail(invoice.id))}
          isLoading={invoicesQuery.isLoading}
          error={invoicesQuery.isError ? { message: getApiErrorMessage(invoicesQuery.error), onRetry: () => invoicesQuery.refetch() } : null}
          emptyTitle={t("patientChart.empty.noInvoices")}
          emptyDescription={t("patientChart.empty.noInvoicesDesc")}
          density="compact"
        />
      </CardContent>
    </Card>
  );
}

function ClaimRow({ claim }: { claim: Claim }) {
  const { locale } = useI18n();
  return (
    <Link href={routes.insurance.claimDetail(claim.id)} className="block rounded-md border border-border bg-surface px-3 py-2 text-sm hover:bg-accent/40">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-mono text-xs text-muted-foreground">{claim.claimNumber}</span>
        <ClaimStatusBadge status={claim.status} />
      </div>
      <div className="mt-1 flex flex-wrap gap-3 text-xs text-muted-foreground">
        <span>{formatCurrency(claim.billedAmount)}</span>
        <span>{claim.serviceDate ? formatDate(claim.serviceDate, "d MMM yyyy", locale) : "—"}</span>
      </div>
    </Link>
  );
}

function AuthorizationRow({ authorization }: { authorization: InsuranceAuthorization }) {
  const { t } = useI18n();
  return (
    <div className="rounded-md border border-border bg-surface px-3 py-2 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-medium">{authorization.serviceType}</span>
        <AuthorizationStatusBadge status={authorization.status} />
      </div>
      <p className="mt-1 text-xs text-muted-foreground">
        {t("patientChart.billing.authorization")} · {authorization.authorizationNumber ?? "—"}
      </p>
    </div>
  );
}

function InfoRow({ label, value, className }: { label: string; value: string; className?: string }) {
  return (
    <div className={cn("flex items-start justify-between gap-3 border-b border-border/50 py-1.5 last:border-b-0", className)}>
      <span className="shrink-0 text-[10px] font-semibold uppercase tracking-widest text-muted-foreground">
        {label}
      </span>
      <span className="min-w-0 text-right text-sm">{value}</span>
    </div>
  );
}

function LoadingRows() {
  return (
    <div className="space-y-2">
      {Array.from({ length: 3 }).map((_, index) => (
        <div key={index} className="h-12 animate-pulse rounded-md bg-muted/30" />
      ))}
    </div>
  );
}

function selectCurrentVisit(visits: Visit[], activeVisitId?: string | null): Visit | undefined {
  const explicit = activeVisitId ? visits.find((visit) => visit.id === activeVisitId) : undefined;
  if (explicit) return explicit;
  return [...visits]
    .filter((visit) => ACTIVE_VISIT_STATUSES.has(visit.status))
    .sort((a, b) => (b.arrivedAt ?? "").localeCompare(a.arrivedAt ?? ""))[0];
}

function pickWorstLabFlag(order: LabOrder): ResultFlag | null {
  const flags = order.results.map((result) => result.flag);
  if (flags.length === 0) return null;
  const priority: ResultFlag[] = ["critical_high", "critical_low", "abnormal", "high", "low", "normal", "pending"];
  return priority.find((flag) => flags.includes(flag)) ?? flags[0] ?? null;
}

function normalizeTab(value?: string | null): ChartTab | null {
  if (
    value === "summary" ||
    value === "visits" ||
    value === "clinical" ||
    value === "orders" ||
    value === "labs" ||
    value === "imaging" ||
    value === "medications" ||
    value === "billing" ||
    value === "activity"
  ) {
    return value;
  }
  if (value === "encounters") return "visits";
  if (value === "documents") return "activity";
  return null;
}

function safeReturnHref(value: string | null | undefined, fallback: string): string {
  if (!value) return fallback;
  if (!value.startsWith("/") || value.startsWith("//")) return fallback;
  return value;
}

function defaultReturnHref(role: Role | null | undefined): string {
  switch (role) {
    case ROLES.RECEPTIONIST:
      return routes.reception;
    case ROLES.DOCTOR:
    case ROLES.NURSE:
      return routes.visits.list;
    case ROLES.LAB_TECHNICIAN:
      return routes.laboratory.list;
    case ROLES.RADIOLOGY_TECHNICIAN:
    case ROLES.RADIOLOGIST:
      return routes.imaging.list;
    case ROLES.PHARMACIST:
      return routes.pharmacy.list;
    case ROLES.FINANCE_STAFF:
    case ROLES.BILLING_OFFICER:
    case ROLES.INSURANCE_OFFICER:
      return routes.billing.list;
    default:
      return routes.dashboard;
  }
}

function appointmentTypeLabel(type: Appointment["type"], t: ReturnType<typeof useI18n>["t"]): string {
  return t(APPOINTMENT_TYPE_KEYS[type]);
}

function departmentLabel(name: string | null | undefined, t: ReturnType<typeof useI18n>["t"]): string {
  if (!name) return "—";
  const key = DEPARTMENT_NAME_KEYS[name.trim().toLowerCase()];
  return key ? t(key) : name;
}

function sexLabel(sex: Patient["sex"], t: (key: TranslationKey) => string): string {
  if (sex === "female") return t("common.female");
  if (sex === "male") return t("common.male");
  if (sex === "other") return t("common.other");
  return t("common.unknown");
}

function valueOrDash(value: string | null | undefined): string {
  const trimmed = value?.trim();
  return trimmed ? trimmed : "—";
}
