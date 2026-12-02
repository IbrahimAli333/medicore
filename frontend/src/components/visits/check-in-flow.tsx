"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ShieldAlert,
  ShieldCheck,
  Stethoscope,
  UserPlus,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";
import { Controller, useForm } from "react-hook-form";
import { z } from "zod";

import { DepartmentSelect } from "@/components/appointments/department-select";
import { DoctorSelect } from "@/components/appointments/doctor-select";
import {
  MultiStepForm,
  MultiStepHeader,
  Step,
  useMultiStep,
} from "@/components/shared/multi-step-form";
import { type StepDef } from "@/components/shared/stepper";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { routes } from "@/config/routes";
import { useI18n, type TranslationKey } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { useAppointmentProviders } from "@/lib/hooks/use-appointments";
import { useCreateVisit } from "@/lib/hooks/use-visits";
import { useKeyboardShortcut } from "@/lib/hooks/use-keyboard-shortcut";
import { formatDate } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { type Appointment, type AppointmentProvider, type AppointmentType } from "@/types/appointment";
import { type Department } from "@/types/department";
import { type Patient } from "@/types/patient";

/**
 * Multi-step patient check-in:
 *   1. Identity        — confirm DOB matches the chart.
 *   2. Insurance       — confirm coverage on file is still active.
 *   3. Intake          — chief complaint + optional vitals.
 *   4. Send to provider — route to triage / waiting queue.
 *
 * On submit, returns control to the parent with a CheckInResult so the page
 * can route the receptionist to the waiting queue or visit detail.
 */

const checkInSchema = z
  .object({
    dobConfirm: z.string().min(1, "validation.required"),
    identityVerified: z.boolean().refine((v) => v === true, {
      message: "validation.identityConfirm",
    }),

    insuranceStatus: z.enum(["active", "expired", "uninsured", "verify_later"]),
    insuranceNotes: z.string().max(200).optional().or(z.literal("")),

    chiefComplaint: z.string().min(2, "validation.triageRequired").max(500),
    acuity: z.enum(["1", "2", "3", "4", "5"]).default("4"),
    /** Required for walk-ins (no appointment); pre-filled from appointment otherwise. */
    departmentId: z.string().min(1, "validation.departmentRequired"),
    doctorId: z.string().optional().or(z.literal("")),
    serviceType: z.enum([
      "consultation",
      "follow_up",
      "procedure",
      "lab",
      "imaging",
      "telehealth",
    ]).default("consultation"),
    temperatureC: z.string().optional().or(z.literal("")),
    heartRate: z.string().optional().or(z.literal("")),
    systolic: z.string().optional().or(z.literal("")),
    diastolic: z.string().optional().or(z.literal("")),
    spo2: z.string().optional().or(z.literal("")),
    painScore: z.string().optional().or(z.literal("")),

    destination: z.enum(["waiting", "triage", "provider"]).default("waiting"),
    sendSmsConfirmation: z.boolean().default(true),
  })
  // Reject mismatched DOB up-front — receptionist must look up the right patient.
  .superRefine(() => {
    /* dob match is checked at runtime in onSubmit, where we have the patient */
  });

export type CheckInValues = z.infer<typeof checkInSchema>;

const FIELDS_BY_STEP: Array<readonly (keyof CheckInValues)[]> = [
  ["dobConfirm", "identityVerified"],
  ["insuranceStatus"],
  ["chiefComplaint", "acuity", "departmentId", "serviceType"],
  ["destination"],
];

const SERVICE_TYPES: AppointmentType[] = [
  "consultation",
  "follow_up",
  "procedure",
  "lab",
  "imaging",
  "telehealth",
];

const SERVICE_TYPE_LABEL_KEY: Record<AppointmentType, TranslationKey> = {
  consultation: "appointment.type.consultation",
  follow_up: "appointment.type.follow_up",
  procedure: "appointment.type.procedure",
  lab: "appointment.type.lab",
  imaging: "appointment.type.imaging",
  telehealth: "appointment.type.telehealth",
};

function fieldError(message: string | undefined, t: (key: TranslationKey) => string) {
  return message ? t(message as TranslationKey) : undefined;
}

interface CheckInFlowProps {
  patient: Patient;
  appointment?: Appointment;
  /** Required for walk-in check-in (no appointment). Receptionist picks the
   *  receiving department during intake. */
  departments?: Department[];
}

export function CheckInFlow({ patient, appointment, departments = [] }: CheckInFlowProps) {
  const { t } = useI18n();
  const router = useRouter();
  const createVisit = useCreateVisit();
  const [submitting, setSubmitting] = React.useState(false);

  const form = useForm<CheckInValues>({
    resolver: zodResolver(checkInSchema),
    mode: "onBlur",
    defaultValues: {
      dobConfirm: "",
      identityVerified: false,
      insuranceStatus: patient.primaryInsurance ? "active" : "uninsured",
      insuranceNotes: "",
      chiefComplaint: appointment?.reason ?? "",
      acuity: "4",
      departmentId: appointment?.departmentId ?? "",
      doctorId: appointment?.doctorId ?? "",
      serviceType: appointment?.type ?? "consultation",
      destination: "waiting",
      sendSmsConfirmation: Boolean(patient.phone),
    },
  });
  const selectedDepartmentId = form.watch("departmentId");
  const providersQuery = useAppointmentProviders(
    {
      page: 1,
      pageSize: 100,
      departmentId: selectedDepartmentId || undefined,
    },
    { enabled: !appointment && Boolean(selectedDepartmentId) },
  );
  const doctors = providersQuery.data?.data ?? [];
  const steps = React.useMemo<StepDef[]>(
    () => [
      { id: "identity", label: t("checkIn.step.identity"), description: t("checkIn.step.identityDesc") },
      { id: "coverage", label: t("checkIn.step.coverage"), description: t("checkIn.step.coverageDesc") },
      { id: "intake", label: t("checkIn.step.intake"), description: t("checkIn.step.intakeDesc") },
      { id: "confirm", label: t("checkIn.step.confirm"), description: t("checkIn.step.confirmDesc") },
    ],
    [t],
  );

  async function onComplete(values: CheckInValues) {
    // Hard runtime check against the patient's actual DOB.
    if (values.dobConfirm !== patient.dateOfBirth) {
      form.setError("dobConfirm", {
        message: "validation.dobMismatch",
      });
      return;
    }
    // Walk-ins need a department picked during intake.
    const departmentId = appointment?.departmentId ?? values.departmentId;
    if (!departmentId) {
      form.setError("departmentId", {
        message: "validation.departmentRequired",
      });
      return;
    }
    const doctorId =
      appointment?.doctorId ||
      values.doctorId ||
      resolveDepartmentHeadProvider(departments, doctors, departmentId)?.id;
    if (!doctorId) {
      form.setError("doctorId", {
        message: "validation.clinicianRequired",
      });
      return;
    }
    const serviceType = appointment?.type ?? values.serviceType;
    setSubmitting(true);
    try {
      const visit = await createVisit.mutateAsync({
        patientId: patient.id,
        appointmentId: appointment?.id,
        doctorId,
        departmentId,
        type: serviceType === "telehealth" ? "telehealth" : "outpatient",
        serviceType,
        reason: values.chiefComplaint,
        acuity: Number(values.acuity) as 1 | 2 | 3 | 4 | 5,
        latestVitals: {
          temperatureC: optionalNumber(values.temperatureC),
          heartRate: optionalNumber(values.heartRate),
          systolic: optionalNumber(values.systolic),
          diastolic: optionalNumber(values.diastolic),
          spo2: optionalNumber(values.spo2),
          painScore: optionalNumber(values.painScore),
        },
        status:
          values.destination === "triage"
            ? "triaged"
            : values.destination === "provider"
              ? "with_provider"
              : "checked_in",
        admittedAt: new Date().toISOString(),
        notes: values.insuranceNotes || undefined,
      });
      toastSaved(
        appointment
          ? `${t("pages.reception.checkedIn")}: ${appointment.doctorName}`
          : `${t("pages.reception.walkIn")} ${t("pages.reception.checkedIn")}: ${patient.firstName} ${patient.lastName}`,
      );
      // Route to the operational view the receptionist now cares about.
      router.push(routes.visits.detail(visit.id));
    } catch (err) {
      toastError(
        t("checkIn.error"),
        getApiErrorMessage(err),
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <MultiStepForm
      form={form as never}
      steps={steps}
      fieldsByStep={FIELDS_BY_STEP as never}
      onComplete={onComplete as never}
    >
      <MultiStepHeader />

      <Step index={0}>
        <IdentitySection patient={patient} />
      </Step>
      <Step index={1}>
        <InsuranceSection patient={patient} />
      </Step>
      <Step index={2}>
        <IntakeSection
          isWalkIn={!appointment}
          departments={departments}
          doctors={doctors}
          doctorsLoading={providersQuery.isLoading}
        />
      </Step>
      <Step index={3}>
        <ConfirmSection
          patient={patient}
          appointment={appointment}
          departments={departments}
          doctors={doctors}
        />
      </Step>

      <FlowFooter submitting={submitting} appointment={appointment} />
    </MultiStepForm>
  );
}

function FlowFooter({
  submitting,
  appointment,
}: {
  submitting: boolean;
  appointment?: Appointment;
}) {
  const { t } = useI18n();
  const { next, prev, isFirst, isLast } = useMultiStep<CheckInValues>();
  const router = useRouter();

  useKeyboardShortcut("mod+enter", async (e) => {
    e.preventDefault();
    await next();
  });

  return (
    <div className="sticky bottom-0 -mx-4 mt-6 flex items-center justify-between gap-2 border-t border-border bg-background/95 px-4 py-3 backdrop-blur sm:-mx-6">
      <Button
        type="button"
        variant="ghost"
        onClick={() => {
          if (isFirst) {
            if (appointment) {
              router.push(routes.appointments.detail(appointment.id));
            } else {
              router.back();
            }
          } else {
            prev();
          }
        }}
        disabled={submitting}
      >
        <ArrowLeft className="h-4 w-4" />
        {isFirst ? t("common.cancel") : t("common.back")}
      </Button>
      <span className="hidden text-[11px] text-muted-foreground sm:inline">
        <kbd className="rounded border border-border bg-muted px-1 font-mono">⌘</kbd>
        +
        <kbd className="rounded border border-border bg-muted px-1 font-mono">Enter</kbd>{" "}
        {t("patientRegistration.toContinue")}
      </span>
      <Button type="button" onClick={() => next()} loading={submitting}>
        {isLast ? (
          <>
            <CheckCircle2 className="h-4 w-4" /> {t("checkIn.complete")}
          </>
        ) : (
          <>
            {t("patientRegistration.continue")} <ArrowRight className="h-4 w-4" />
          </>
        )}
      </Button>
    </div>
  );
}

/* ── sections ────────────────────────────────────────────────────── */

function IdentitySection({ patient }: { patient: Patient }) {
  const { t } = useI18n();
  const { form } = useMultiStep<CheckInValues>();
  const { register, control, formState: { errors }, watch } = form;
  const dob = watch("dobConfirm");
  const matches = dob === patient.dateOfBirth;

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("checkIn.identityTitle")}</CardTitle>
        <CardDescription>
          {t("checkIn.identityDesc")}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <FormField
          label={t("checkIn.dobPerPatient")}
          htmlFor="dobConfirm"
          required
          error={fieldError(errors.dobConfirm?.message, t)}
          description={t("checkIn.dobShouldMatch")}
        >
          <Input
            id="dobConfirm"
            type="date"
            autoFocus
            {...register("dobConfirm")}
          />
        </FormField>

        {dob ? (
          <div
            className={
              matches
                ? "flex items-center gap-2 rounded-md border border-success/40 bg-success/10 px-3 py-2 text-xs text-success"
                : "flex items-center gap-2 rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-xs text-destructive"
            }
          >
            {matches ? (
              <>
                <ShieldCheck className="h-4 w-4" />
                {t("checkIn.matchesChart")} ({formatDate(patient.dateOfBirth, "d MMM yyyy")})
              </>
            ) : (
              <>
                <ShieldAlert className="h-4 w-4" />
                {t("checkIn.doesNotMatch")} ({formatDate(patient.dateOfBirth, "d MMM yyyy")}).
                {t("checkIn.confirmRightPatient")}
              </>
            )}
          </div>
        ) : null}

        <Controller
          control={control}
          name="identityVerified"
          render={({ field }) => (
            <label className="flex items-start gap-3 rounded-md border border-border bg-surface-elevated p-3 text-sm">
              <input
                type="checkbox"
                className="mt-0.5 h-4 w-4 accent-[hsl(var(--primary))]"
                checked={field.value}
                onChange={(e) => field.onChange(e.target.checked)}
                disabled={!matches}
              />
              <span>
                {t("checkIn.identityCheckbox")}
              </span>
            </label>
          )}
        />
        {errors.identityVerified ? (
          <p className="text-xs text-destructive">
            {fieldError(errors.identityVerified.message, t)}
          </p>
        ) : null}
      </CardContent>
    </Card>
  );
}

function InsuranceSection({ patient }: { patient: Patient }) {
  const { t } = useI18n();
  const { form } = useMultiStep<CheckInValues>();
  const { register, control, formState: { errors } } = form;
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("checkIn.insuranceTitle")}</CardTitle>
        <CardDescription>
          {t("checkIn.insuranceDesc")}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="rounded-md border border-border bg-surface-elevated p-3 text-sm">
          <p className="text-[10px] uppercase tracking-widest text-muted-foreground">
            {t("checkIn.onFile")}
          </p>
          <p className="mt-1 font-medium">
            {patient.primaryInsurance ?? (
              <span className="italic text-muted-foreground">{t("checkIn.noneSelfPay")}</span>
            )}
          </p>
        </div>

        <FormField
          label={t("checkIn.coverageStatus")}
          htmlFor="insuranceStatus"
          required
          error={fieldError(errors.insuranceStatus?.message, t)}
        >
          <Controller
            control={control}
            name="insuranceStatus"
            render={({ field }) => (
              <Select value={field.value} onValueChange={field.onChange}>
                <SelectTrigger id="insuranceStatus">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="active">{t("checkIn.coverage.active")}</SelectItem>
                  <SelectItem value="expired">{t("checkIn.coverage.expired")}</SelectItem>
                  <SelectItem value="uninsured">{t("checkIn.coverage.uninsured")}</SelectItem>
                  <SelectItem value="verify_later">{t("checkIn.coverage.verify_later")}</SelectItem>
                </SelectContent>
              </Select>
            )}
          />
        </FormField>

        <FormField
          label={t("checkIn.billingNotes")}
          htmlFor="insuranceNotes"
          description={t("checkIn.billingNotesDesc")}
        >
          <Textarea id="insuranceNotes" rows={2} {...register("insuranceNotes")} />
        </FormField>
      </CardContent>
    </Card>
  );
}

function IntakeSection({
  isWalkIn,
  departments,
  doctors,
  doctorsLoading,
}: {
  isWalkIn: boolean;
  departments: Department[];
  doctors: AppointmentProvider[];
  doctorsLoading: boolean;
}) {
  const { t } = useI18n();
  const { form } = useMultiStep<CheckInValues>();
  const { register, control, formState: { errors }, setValue, watch } = form;
  const departmentId = watch("departmentId");
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("checkIn.intakeTitle")}</CardTitle>
        <CardDescription>
          {isWalkIn ? t("checkIn.intakeWalkInDesc") : t("checkIn.intakeScheduledDesc")}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {isWalkIn ? (
          <FormField
            label={t("checkIn.receivingDepartment")}
            htmlFor="departmentId"
            required
            error={fieldError(errors.departmentId?.message, t)}
            description={t("checkIn.receivingDepartmentDesc")}
          >
            <Controller
              control={control}
              name="departmentId"
              render={({ field }) => (
                <DepartmentSelect
                  id="departmentId"
                  value={field.value}
                  onChange={(value) => {
                    field.onChange(value);
                    setValue("doctorId", "", { shouldValidate: true });
                  }}
                  departments={departments}
                />
              )}
            />
          </FormField>
        ) : null}

        {isWalkIn ? (
          <FormField
            label={t("checkIn.clinician")}
            htmlFor="doctorId"
            error={fieldError(errors.doctorId?.message, t)}
            description={
              departmentId
                ? doctorsLoading
                  ? t("checkIn.loadingClinicians")
                  : t("checkIn.clinicianDesc")
                : t("checkIn.clinicianPickDepartmentFirst")
            }
          >
            <Controller
              control={control}
              name="doctorId"
              render={({ field }) => (
                <DoctorSelect
                  id="doctorId"
                  value={field.value}
                  onChange={field.onChange}
                  doctors={doctors}
                  departmentId={departmentId || undefined}
                  emptyLabel={
                    departmentId
                      ? doctorsLoading
                        ? t("checkIn.loadingClinicians")
                        : undefined
                      : t("checkIn.clinicianPickDepartmentFirst")
                  }
                />
              )}
            />
          </FormField>
        ) : null}

        {isWalkIn ? (
          <FormField
            label={t("checkIn.serviceType")}
            htmlFor="serviceType"
            required
            description={t("checkIn.serviceTypeDesc")}
          >
            <Controller
              control={control}
              name="serviceType"
              render={({ field }) => (
                <Select value={field.value} onValueChange={field.onChange}>
                  <SelectTrigger id="serviceType">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {SERVICE_TYPES.map((type) => (
                      <SelectItem key={type} value={type}>
                        {t(SERVICE_TYPE_LABEL_KEY[type])}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              )}
            />
          </FormField>
        ) : null}

        <FormField
          label={t("pages.visits.chiefComplaint")}
          htmlFor="chiefComplaint"
          required
          error={fieldError(errors.chiefComplaint?.message, t)}
        >
          <Input
            id="chiefComplaint"
            autoFocus={!isWalkIn}
            placeholder={t("checkIn.chiefComplaintPlaceholder")}
            {...register("chiefComplaint")}
          />
        </FormField>

        <FormField label={t("checkIn.acuity")} htmlFor="acuity" required>
          <Controller
            control={control}
            name="acuity"
            render={({ field }) => (
              <Select value={field.value} onValueChange={field.onChange}>
                <SelectTrigger id="acuity">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="1">ESI 1 · {t("visits.acuity.1")}</SelectItem>
                  <SelectItem value="2">ESI 2 · {t("visits.acuity.2")}</SelectItem>
                  <SelectItem value="3">ESI 3 · {t("visits.acuity.3")}</SelectItem>
                  <SelectItem value="4">ESI 4 · {t("visits.acuity.4")}</SelectItem>
                  <SelectItem value="5">ESI 5 · {t("visits.acuity.5")}</SelectItem>
                </SelectContent>
              </Select>
            )}
          />
        </FormField>

        <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
          <FormField label={t("checkIn.tempC")} htmlFor="temperatureC">
            <Input id="temperatureC" type="number" step="0.1" placeholder="37.0" {...register("temperatureC")} />
          </FormField>
          <FormField label={t("checkIn.hrBpm")} htmlFor="heartRate">
            <Input id="heartRate" type="number" placeholder="78" {...register("heartRate")} />
          </FormField>
          <FormField label={`${t("vitals.spo2")} (%)`} htmlFor="spo2">
            <Input id="spo2" type="number" placeholder="98" {...register("spo2")} />
          </FormField>
          <FormField label={t("checkIn.bpSystolic")} htmlFor="systolic">
            <Input id="systolic" type="number" placeholder="120" {...register("systolic")} />
          </FormField>
          <FormField label={t("checkIn.bpDiastolic")} htmlFor="diastolic">
            <Input id="diastolic" type="number" placeholder="80" {...register("diastolic")} />
          </FormField>
          <FormField label={t("checkIn.painScore")} htmlFor="painScore">
            <Input id="painScore" type="number" min="0" max="10" placeholder="0" {...register("painScore")} />
          </FormField>
        </div>
      </CardContent>
    </Card>
  );
}

function optionalNumber(value?: string): number | undefined {
  if (!value) return undefined;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : undefined;
}

function normalizedProviderName(value: string | undefined): string {
  return (value ?? "")
    .replace(/^dr\.?\s+/i, "")
    .trim()
    .replace(/\s+/g, " ")
    .toLowerCase();
}

function providerDisplayName(provider: AppointmentProvider): string {
  return provider.fullName || `${provider.firstName} ${provider.lastName}`.trim();
}

function resolveDepartmentHeadProvider(
  departments: Department[],
  doctors: AppointmentProvider[],
  departmentId: string,
): AppointmentProvider | undefined {
  const department = departments.find((item) => item.id === departmentId);
  if (!department?.headStaffId && !department?.headStaffName) return undefined;
  const headName = normalizedProviderName(department.headStaffName);
  return doctors.find((doctor) => {
    if (doctor.status !== "active" || doctor.role !== "doctor") return false;
    if (doctor.departmentId && doctor.departmentId !== departmentId) return false;
    if (department.headStaffId && doctor.id === department.headStaffId) return true;
    return Boolean(headName) && normalizedProviderName(providerDisplayName(doctor)) === headName;
  });
}

function ConfirmSection({
  patient,
  appointment,
  departments,
  doctors,
}: {
  patient: Patient;
  appointment?: Appointment;
  departments: Department[];
  doctors: AppointmentProvider[];
}) {
  const { t } = useI18n();
  const { form } = useMultiStep<CheckInValues>();
  const { control, register, watch, formState: { errors } } = form;
  const dest = watch("destination");
  const chief = watch("chiefComplaint");
  const ins = watch("insuranceStatus");
  const departmentId = appointment?.departmentId ?? watch("departmentId");
  const doctorId = appointment?.doctorId ?? watch("doctorId");
  const serviceType = appointment?.type ?? watch("serviceType");
  const departmentName = appointment?.departmentName ?? departments.find((department) => department.id === departmentId)?.name;
  const fallbackDoctor = resolveDepartmentHeadProvider(departments, doctors, departmentId);
  const doctorName = appointment?.doctorName ?? doctors.find((doctor) => doctor.id === doctorId)?.fullName ?? fallbackDoctor?.fullName;

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("checkIn.whereNext")}</CardTitle>
        <CardDescription>
          {t("checkIn.whereNextDesc")}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <FormField label={t("checkIn.destination")} htmlFor="destination" required>
          <Controller
            control={control}
            name="destination"
            render={({ field }) => (
              <Select value={field.value} onValueChange={field.onChange}>
                <SelectTrigger id="destination">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="waiting">{t("checkIn.destination.waiting")}</SelectItem>
                  <SelectItem value="triage">{t("checkIn.destination.triage")}</SelectItem>
                  <SelectItem value="provider">{t("checkIn.destination.provider")}</SelectItem>
                </SelectContent>
              </Select>
            )}
          />
        </FormField>

        <div className="grid grid-cols-1 gap-2 rounded-md border border-border bg-surface-elevated p-3 text-sm md:grid-cols-2">
          <Row label={t("common.patient")} value={`${patient.firstName} ${patient.lastName}`} />
          <Row label={t("common.mrn")} value={patient.mrn} mono />
          <Row label={t("pages.visits.chiefComplaint")} value={chief || "—"} />
          <Row
            label={t("common.insurance")}
            value={coverageLabel(ins, t)}
            warn={ins !== "active" && ins !== "verify_later"}
          />
          <Row
            label={t("checkIn.appointment")}
            value={appointment ? t("pages.reception.hasAppointment") : t("pages.reception.walkIn")}
          />
          <Row label={t("common.department")} value={departmentName ?? "—"} />
          <Row label={t("checkIn.clinician")} value={doctorName ?? "—"} />
          <Row label={t("checkIn.serviceType")} value={t(SERVICE_TYPE_LABEL_KEY[serviceType])} />
          <Row label={t("checkIn.destination")} value={destLabel(dest, t)} />
        </div>

        {errors.doctorId ? (
          <div className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-xs text-destructive">
            {fieldError(errors.doctorId.message, t)}
          </div>
        ) : null}

        <label className="flex items-start gap-3 rounded-md border border-border bg-surface-elevated p-3 text-sm">
          <input
            type="checkbox"
            className="mt-0.5 h-4 w-4 accent-[hsl(var(--primary))]"
            defaultChecked={Boolean(patient.phone)}
            disabled={!patient.phone}
            {...register("sendSmsConfirmation")}
          />
          <span>
            {t("checkIn.sendSms")} {patient.phone ?? t("checkIn.noPhone")}
          </span>
        </label>
      </CardContent>
    </Card>
  );
}

function Row({
  label,
  value,
  mono,
  warn,
}: {
  label: string;
  value: string;
  mono?: boolean;
  warn?: boolean;
}) {
  return (
    <div className="flex items-baseline justify-between gap-3 border-b border-border/40 pb-1 last:border-b-0">
      <span className="text-[10px] uppercase tracking-widest text-muted-foreground">
        {label}
      </span>
      <span
        className={
          warn
            ? "text-right text-sm font-medium text-warning"
            : mono
            ? "font-mono text-xs"
            : "text-right text-sm"
        }
      >
        {value}
      </span>
    </div>
  );
}

function coverageLabel(
  value: CheckInValues["insuranceStatus"],
  t: (key: TranslationKey) => string,
) {
  return t(`checkIn.coverage.${value}` as TranslationKey);
}

function destLabel(d: CheckInValues["destination"], t: (key: TranslationKey) => string) {
  switch (d) {
    case "triage":
      return t("checkIn.destination.triageShort");
    case "provider":
      return t("checkIn.destination.providerShort");
    default:
      return t("checkIn.destination.waitingShort");
  }
}

/* ── error / not-found fallback used by the page itself ──────────── */

export function CheckInPatientMissing({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  const { t } = useI18n();

  return (
    <Card>
      <CardContent className="flex flex-col items-center gap-3 py-12 text-center">
        <span className="flex h-10 w-10 items-center justify-center rounded-full bg-destructive/10 text-destructive">
          <ShieldAlert className="h-5 w-5" />
        </span>
        <div>
          <p className="text-sm font-medium">{t("checkIn.patientNotLoaded")}</p>
          <p className="mt-1 text-xs text-muted-foreground">{message}</p>
        </div>
        <div className="flex gap-2">
          {onRetry ? (
            <Button variant="secondary" size="sm" onClick={onRetry}>
              {t("common.tryAgain")}
            </Button>
          ) : null}
          <Button asChild size="sm">
            <Link href={routes.patients.list}>
              <UserPlus className="h-4 w-4" /> {t("checkIn.searchPatients")}
            </Link>
          </Button>
          <Button asChild variant="outline" size="sm">
            <Link href={routes.visits.list}>
              <Stethoscope className="h-4 w-4" /> {t("checkIn.todaysVisits")}
            </Link>
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
