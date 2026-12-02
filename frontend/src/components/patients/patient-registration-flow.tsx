"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowLeft, ArrowRight, Check, History, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useMemo, useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { z } from "zod";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import {
  MultiStepForm,
  MultiStepHeader,
  Step,
  useMultiStep,
} from "@/components/shared/multi-step-form";
import { InsuranceProviderSelect } from "@/components/patients/insurance-provider-select";
import {
  RegistrationSuccess,
  type RegistrationSummary,
} from "@/components/patients/registration-success";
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
import { useI18n, type TranslationKey } from "@/i18n";
import { getApiErrorDetails, getApiErrorMessage } from "@/lib/api/errors";
import { useFormDraft } from "@/lib/hooks/use-form-draft";
import { useKeyboardShortcut } from "@/lib/hooks/use-keyboard-shortcut";
import { useCreatePatient } from "@/lib/hooks/use-patients";
import { formatDate } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { type PatientCreatePayload } from "@/types/patient";

const DRAFT_KEY = "draft:patient-registration:v1";
let registrationDraftStep = 0;

const optionalStr = (max: number) =>
  z.string().max(max).optional().or(z.literal(""));

export const patientRegistrationSchema = z.object({
  // Demographics
  firstName: z.string().min(1, "validation.required").max(80),
  middleName: optionalStr(80),
  lastName: z.string().min(1, "validation.required").max(80),
  dateOfBirth: z.string().min(1, "validation.required"),
  sex: z.enum(["male", "female", "other", "unknown"]),
  identityNumber: optionalStr(100),
  organization: optionalStr(255),
  socialGuaranteeNumber: optionalStr(100),
  archiveNumber: optionalStr(100),
  fileNumber: optionalStr(100),
  bloodGroup: optionalStr(20),
  workplace: optionalStr(255),
  priorityReason: optionalStr(255),
  preferredLanguage: optionalStr(80),

  // Contact
  email: z.string().email("validation.email").optional().or(z.literal("")),
  phone: z
    .string()
    .min(7, "validation.phoneTooShort")
    .max(20, "validation.phoneTooLong")
    .optional()
    .or(z.literal("")),
  addressLine1: optionalStr(120),
  addressLine2: optionalStr(120),
  city: optionalStr(80),
  state: optionalStr(40),
  postalCode: optionalStr(20),
  country: optionalStr(80),

  // Emergency contact
  emergencyName: optionalStr(120),
  emergencyRelationship: optionalStr(60),
  emergencyPhone: optionalStr(20),

  // Insurance
  primaryInsuranceId: optionalStr(64),
  primaryInsurance: optionalStr(120),
  policyNumber: optionalStr(80),

  // Clinical
  allergies: optionalStr(500),
  medications: optionalStr(500),
  conditions: optionalStr(500),
  notes: optionalStr(2000),

  // Consent
  consentToTreat: z.boolean().refine((v) => v, "validation.consentRequired"),
  consentToShare: z.boolean().optional(),
});

export type PatientRegistrationValues = z.infer<typeof patientRegistrationSchema>;

const REGISTRATION_STEP_COUNT = 6;

const FIELDS_BY_STEP: Array<readonly (keyof PatientRegistrationValues)[]> = [
  ["firstName", "lastName", "dateOfBirth", "sex"],
  ["email", "phone"],
  [],
  [],
  [],
  ["consentToTreat"],
];

function defaultRegistrationValues(): Partial<PatientRegistrationValues> {
  return {
    sex: "unknown",
    country: "Azerbaijan",
    consentToTreat: false,
    consentToShare: false,
  };
}

function fieldError(message: string | undefined, t: (key: TranslationKey) => string) {
  return message ? t(message as TranslationKey) : undefined;
}

function sanitizeDraftStep(value: number): number {
  const parsed = Number(value);
  if (!Number.isInteger(parsed)) return 0;
  return Math.max(0, Math.min(REGISTRATION_STEP_COUNT - 1, parsed));
}

function readDraftStep(): number {
  return sanitizeDraftStep(registrationDraftStep);
}

function writeDraftStep(index: number): void {
  registrationDraftStep = sanitizeDraftStep(index);
}

function clearDraftStep(): void {
  registrationDraftStep = 0;
}

export function PatientRegistrationFlow() {
  const { t } = useI18n();
  const [discardOpen, setDiscardOpen] = useState(false);
  const [completed, setCompleted] = useState<RegistrationSummary | null>(null);
  const [initialStep, setInitialStep] = useState(readDraftStep);
  const [wizardInstance, setWizardInstance] = useState(0);
  const createPatient = useCreatePatient();
  const steps = useMemo<StepDef[]>(
    () => [
      { id: "demographics", label: t("patientRegistration.step.demographics"), description: t("patientRegistration.step.demographicsDesc") },
      { id: "contact", label: t("patientRegistration.step.contact"), description: t("patientRegistration.step.contactDesc") },
      { id: "emergency", label: t("patientRegistration.step.emergency"), description: t("patientRegistration.step.emergencyDesc") },
      { id: "insurance", label: t("patientRegistration.step.insurance"), description: t("patientRegistration.step.insuranceDesc") },
      { id: "clinical", label: t("patientRegistration.step.clinical"), description: t("patientRegistration.step.clinicalDesc") },
      { id: "review", label: t("patientRegistration.step.review"), description: t("patientRegistration.step.reviewDesc") },
    ],
    [t],
  );

  const form = useForm<PatientRegistrationValues>({
    resolver: zodResolver(patientRegistrationSchema),
    mode: "onBlur",
    defaultValues: defaultRegistrationValues(),
  });

  const draft = useFormDraft({ key: DRAFT_KEY, form, storage: "memory" });

  const clearRegistrationDraft = useCallback(() => {
    draft.clear();
    clearDraftStep();
  }, [draft]);

  const persistStep = useCallback((index: number) => {
    setInitialStep(index);
    writeDraftStep(index);
  }, []);

  async function onComplete(values: PatientRegistrationValues) {
    try {
      const patient = await createPatient.mutateAsync(toPatientCreatePayload(values));
      const summary: RegistrationSummary = {
        patientId: patient.id,
        mrn: patient.mrn,
        firstName: patient.firstName,
        lastName: patient.lastName,
        hasInsurance: Boolean(patient.primaryInsurance || patient.primaryInsuranceId),
        consentSigned: values.consentToTreat,
      };
      toastSaved(`${t("patientForm.registeredToast")}: ${patient.firstName} ${patient.lastName}`);
      clearRegistrationDraft();
      setCompleted(summary);
    } catch (error) {
      toastError(t("patientForm.registerError"), getApiErrorDetails(error) ?? getApiErrorMessage(error));
      throw error;
    }
  }

  function registerAnother() {
    setCompleted(null);
    form.reset(defaultRegistrationValues());
    clearRegistrationDraft();
    setInitialStep(0);
    setWizardInstance((value) => value + 1);
    // Scroll the wizard back to the top of the page.
    if (typeof window !== "undefined") {
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  }

  if (completed) {
    return (
      <RegistrationSuccess
        summary={completed}
        onRegisterAnother={registerAnother}
      />
    );
  }

  return (
    <MultiStepForm
      key={wizardInstance}
      form={form as never}
      steps={steps}
      fieldsByStep={FIELDS_BY_STEP as never}
      initialStep={initialStep}
      onStepChange={persistStep}
      onComplete={onComplete as never}
    >
      <MultiStepHeader
        trailing={
          <div className="flex items-center gap-2">
            {draft.restored ? (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-border bg-surface-elevated px-2.5 py-1 text-[11px] text-muted-foreground">
                <History className="h-3 w-3" /> {t("patientRegistration.draftRestored")}
              </span>
            ) : null}
            <Button
              variant="ghost"
              size="sm"
              type="button"
              onClick={() => setDiscardOpen(true)}
            >
              <Trash2 className="h-3.5 w-3.5" /> {t("patientRegistration.discard")}
            </Button>
          </div>
        }
      />

      <Step index={0}>
        <div className="space-y-4">
          <DemographicsSection />
          <IntakeInformationSection />
        </div>
      </Step>
      <Step index={1}>
        <ContactSection />
      </Step>
      <Step index={2}>
        <EmergencySection />
      </Step>
      <Step index={3}>
        <InsuranceSection />
      </Step>
      <Step index={4}>
        <ClinicalSection />
      </Step>
      <Step index={5}>
        <ReviewSection />
      </Step>

      <FlowFooter />

      <ConfirmDialog
        open={discardOpen}
        onOpenChange={setDiscardOpen}
        title={t("patientRegistration.discardTitle")}
        description={t("patientRegistration.discardDesc")}
        destructive
        confirmLabel={t("patientRegistration.discard")}
        onConfirm={() => {
          clearRegistrationDraft();
          form.reset(defaultRegistrationValues());
          setInitialStep(0);
          setWizardInstance((value) => value + 1);
          setDiscardOpen(false);
          toastSaved(t("patientRegistration.draftDiscarded"));
        }}
      />
    </MultiStepForm>
  );
}

export function toPatientCreatePayload(values: PatientRegistrationValues): PatientCreatePayload {
  return {
    firstName: values.firstName,
    middleName: values.middleName || undefined,
    lastName: values.lastName,
    dateOfBirth: values.dateOfBirth,
    sex: values.sex,
    identityNumber: values.identityNumber || undefined,
    organization: values.organization || undefined,
    socialGuaranteeNumber: values.socialGuaranteeNumber || undefined,
    archiveNumber: values.archiveNumber || undefined,
    fileNumber: values.fileNumber || undefined,
    bloodGroup: values.bloodGroup || undefined,
    workplace: values.workplace || undefined,
    priorityReason: values.priorityReason || undefined,
    preferredLanguage: values.preferredLanguage || undefined,
    email: values.email || undefined,
    phone: values.phone || undefined,
    address: {
      line1: values.addressLine1 || "",
      line2: values.addressLine2 || undefined,
      city: values.city || "",
      state: values.state || "",
      postalCode: values.postalCode || "",
      country: values.country || "Azerbaijan",
    },
    emergencyContact: values.emergencyName
      ? {
          name: values.emergencyName,
          relationship: values.emergencyRelationship || "",
          phone: values.emergencyPhone || "",
        }
      : undefined,
    primaryInsuranceId: values.primaryInsuranceId || undefined,
    primaryInsurance: values.primaryInsurance || undefined,
    insurancePolicyNumber: values.policyNumber || undefined,
    allergies: values.allergies
      ? values.allergies.split(",").map((item) => item.trim()).filter(Boolean)
      : undefined,
    notes: [
      values.notes,
      values.medications ? `Medications: ${values.medications}` : "",
      values.conditions ? `Conditions: ${values.conditions}` : "",
    ]
      .filter(Boolean)
      .join("\n"),
  };
}

function FlowFooter() {
  const { t } = useI18n();
  const { next, prev, isFirst, isLast, form } = useMultiStep<PatientRegistrationValues>();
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
        onClick={() => (isFirst ? router.back() : prev())}
        disabled={form.formState.isSubmitting}
      >
        <ArrowLeft className="h-4 w-4" />
        {isFirst ? t("common.cancel") : t("common.back")}
      </Button>
      <span className="hidden text-[11px] text-muted-foreground sm:inline">
        {t("patientRegistration.footerTip")} <kbd className="rounded border border-border bg-muted px-1 font-mono">⌘</kbd>{" "}
        + <kbd className="rounded border border-border bg-muted px-1 font-mono">Enter</kbd> {t("patientRegistration.toContinue")}
      </span>
      <Button
        type="button"
        onClick={() => next()}
        loading={form.formState.isSubmitting}
      >
        {isLast ? (
          <>
            <Check className="h-4 w-4" /> {t("pages.patients.new")}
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

/* -- sections ---------------------------------------------------------- */

function SectionCard({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children: React.ReactNode;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        {description ? <CardDescription>{description}</CardDescription> : null}
      </CardHeader>
      <CardContent>{children}</CardContent>
    </Card>
  );
}

function DemographicsSection() {
  const { t } = useI18n();
  const { form } = useMultiStep<PatientRegistrationValues>();
  const { register, control, formState: { errors } } = form;

  return (
    <SectionCard
      title={t("patientForm.demographics")}
      description={t("patientForm.demographicsClaimsDesc")}
    >
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
        <FormField label={t("patientForm.firstName")} htmlFor="firstName" required error={fieldError(errors.firstName?.message, t)}>
          <Input id="firstName" autoFocus {...register("firstName")} />
        </FormField>
        <FormField label={t("patientForm.middleName")} htmlFor="middleName">
          <Input id="middleName" {...register("middleName")} />
        </FormField>
        <FormField label={t("patientForm.lastName")} htmlFor="lastName" required error={fieldError(errors.lastName?.message, t)}>
          <Input id="lastName" {...register("lastName")} />
        </FormField>
        <FormField label={t("patientForm.dateOfBirth")} htmlFor="dateOfBirth" required error={fieldError(errors.dateOfBirth?.message, t)}>
          <Input id="dateOfBirth" type="date" {...register("dateOfBirth")} />
        </FormField>
        <FormField label={t("patientForm.sex")} htmlFor="sex" required>
          <Controller
            control={control}
            name="sex"
            render={({ field }) => (
              <Select value={field.value} onValueChange={field.onChange}>
                <SelectTrigger id="sex">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="female">{t("common.female")}</SelectItem>
                  <SelectItem value="male">{t("common.male")}</SelectItem>
                  <SelectItem value="other">{t("common.other")}</SelectItem>
                  <SelectItem value="unknown">{t("common.unknown")}</SelectItem>
                </SelectContent>
              </Select>
            )}
          />
        </FormField>
      </div>
    </SectionCard>
  );
}

function IntakeInformationSection() {
  const { t } = useI18n();
  const { form } = useMultiStep<PatientRegistrationValues>();
  const { register } = form;

  return (
    <SectionCard
      title={t("patientForm.intakeInformation")}
      description={t("patientForm.intakeInformationDesc")}
    >
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
        <FormField label={t("patientForm.identityNumber")} htmlFor="identityNumber">
          <Input id="identityNumber" {...register("identityNumber")} />
        </FormField>
        <FormField label={t("patientForm.organization")} htmlFor="organization">
          <Input id="organization" {...register("organization")} />
        </FormField>
        <FormField label={t("patientForm.socialGuaranteeNumber")} htmlFor="socialGuaranteeNumber">
          <Input id="socialGuaranteeNumber" {...register("socialGuaranteeNumber")} />
        </FormField>
        <FormField label={t("patientForm.archiveNumber")} htmlFor="archiveNumber">
          <Input id="archiveNumber" {...register("archiveNumber")} />
        </FormField>
        <FormField label={t("patientForm.fileNumber")} htmlFor="fileNumber">
          <Input id="fileNumber" {...register("fileNumber")} />
        </FormField>
        <FormField label={t("patientForm.bloodGroup")} htmlFor="bloodGroup">
          <Input id="bloodGroup" {...register("bloodGroup")} />
        </FormField>
        <FormField label={t("patientForm.workplace")} htmlFor="workplace">
          <Input id="workplace" {...register("workplace")} />
        </FormField>
        <FormField label={t("patientForm.priorityReason")} htmlFor="priorityReason">
          <Input id="priorityReason" {...register("priorityReason")} />
        </FormField>
        <FormField label={t("patientForm.preferredLanguage")} htmlFor="preferredLanguage">
          <Input id="preferredLanguage" placeholder={t("language.en")} {...register("preferredLanguage")} />
        </FormField>
      </div>
    </SectionCard>
  );
}

function ContactSection() {
  const { t } = useI18n();
  const { form } = useMultiStep<PatientRegistrationValues>();
  const { register, formState: { errors } } = form;
  return (
    <SectionCard
      title={t("patientForm.contact")}
      description={t("patientForm.contactDesc")}
    >
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <FormField label={t("common.email")} htmlFor="email" error={fieldError(errors.email?.message, t)}>
          <Input id="email" type="email" {...register("email")} />
        </FormField>
        <FormField label={t("common.phone")} htmlFor="phone" error={fieldError(errors.phone?.message, t)}>
          <Input id="phone" type="tel" {...register("phone")} />
        </FormField>
        <FormField label={t("patientForm.addressLine1")} htmlFor="addressLine1" className="md:col-span-2">
          <Input id="addressLine1" {...register("addressLine1")} />
        </FormField>
        <FormField label={t("patientForm.addressLine2")} htmlFor="addressLine2" className="md:col-span-2">
          <Input id="addressLine2" {...register("addressLine2")} />
        </FormField>
        <FormField label={t("patientForm.city")} htmlFor="city">
          <Input id="city" {...register("city")} />
        </FormField>
        <div className="grid grid-cols-2 gap-4">
            <FormField label={t("patientForm.state")} htmlFor="state">
            <Input id="state" {...register("state")} />
          </FormField>
            <FormField label={t("patientForm.postalCode")} htmlFor="postalCode">
            <Input id="postalCode" {...register("postalCode")} />
          </FormField>
        </div>
        <FormField label={t("patientForm.country")} htmlFor="country" className="md:col-span-2">
          <Input id="country" {...register("country")} />
        </FormField>
      </div>
    </SectionCard>
  );
}

function EmergencySection() {
  const { t } = useI18n();
  const { form } = useMultiStep<PatientRegistrationValues>();
  const { register } = form;
  return (
    <SectionCard
      title={t("patientForm.emergencyContact")}
      description={t("patientForm.emergencyContactDesc")}
    >
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <FormField label={t("patientForm.fullName")} htmlFor="emergencyName">
          <Input id="emergencyName" {...register("emergencyName")} />
        </FormField>
        <FormField label={t("patientForm.relationship")} htmlFor="emergencyRelationship">
          <Input
            id="emergencyRelationship"
            placeholder={t("patientForm.relationshipPlaceholder")}
            {...register("emergencyRelationship")}
          />
        </FormField>
        <FormField label={t("common.phone")} htmlFor="emergencyPhone">
          <Input id="emergencyPhone" type="tel" {...register("emergencyPhone")} />
        </FormField>
      </div>
    </SectionCard>
  );
}

function InsuranceSection() {
  const { t } = useI18n();
  const { form } = useMultiStep<PatientRegistrationValues>();
  const { register, control, setValue } = form;
  return (
    <SectionCard
      title={t("patientForm.primaryInsurance")}
      description={t("patientForm.primaryInsuranceDesc")}
    >
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <FormField label={t("insurance.provider")} htmlFor="primaryInsuranceId">
          <Controller
            control={control}
            name="primaryInsuranceId"
            render={({ field }) => (
              <InsuranceProviderSelect
                id="primaryInsuranceId"
                value={field.value}
                onChange={(provider) => {
                  field.onChange(provider?.id ?? "");
                  setValue("primaryInsurance", provider?.name ?? "");
                }}
              />
            )}
          />
        </FormField>
        <FormField label={t("patientForm.policyNumber")} htmlFor="policyNumber">
          <Input id="policyNumber" {...register("policyNumber")} />
        </FormField>
      </div>
    </SectionCard>
  );
}

function ClinicalSection() {
  const { t } = useI18n();
  const { form } = useMultiStep<PatientRegistrationValues>();
  const { register } = form;
  return (
    <SectionCard
      title={t("patientForm.clinicalBaseline")}
      description={t("patientForm.clinicalBaselineDesc")}
    >
      <div className="grid grid-cols-1 gap-4">
        <FormField label={t("patientForm.knownAllergies")} htmlFor="allergies" description={t("patientForm.allergiesPlaceholder")}>
          <Input id="allergies" {...register("allergies")} />
        </FormField>
        <FormField label={t("patientForm.activeMedications")} htmlFor="medications">
          <Input id="medications" {...register("medications")} />
        </FormField>
        <FormField label={t("patientForm.chronicConditions")} htmlFor="conditions">
          <Input id="conditions" {...register("conditions")} />
        </FormField>
        <FormField label={t("patientForm.intakeNotes")} htmlFor="notes">
          <Textarea id="notes" rows={4} {...register("notes")} />
        </FormField>
      </div>
    </SectionCard>
  );
}

function ReviewSection() {
  const { t } = useI18n();
  const { form } = useMultiStep<PatientRegistrationValues>();
  const v = form.watch();
  const errors = form.formState.errors;

  return (
    <SectionCard
      title={t("patientRegistration.reviewTitle")}
      description={t("patientRegistration.reviewDesc")}
    >
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <ReviewBlock title={t("patientRegistration.identity")}>
          <ReviewRow label={t("common.name")} value={`${v.firstName} ${v.middleName ?? ""} ${v.lastName}`.trim()} />
          <ReviewRow label={t("common.dob")} value={formatDate(v.dateOfBirth)} />
          <ReviewRow label={t("patientForm.sex")} value={v.sex ? t(`common.${v.sex}` as TranslationKey) : "—"} />
        </ReviewBlock>
        <ReviewBlock title={t("patientForm.intakeInformation")}>
          <ReviewRow label={t("patientForm.identityNumber")} value={v.identityNumber || "—"} />
          <ReviewRow label={t("patientForm.organization")} value={v.organization || "—"} />
          <ReviewRow label={t("patientForm.archiveNumber")} value={v.archiveNumber || "—"} />
          <ReviewRow label={t("patientForm.fileNumber")} value={v.fileNumber || "—"} />
          <ReviewRow label={t("patientForm.bloodGroup")} value={v.bloodGroup || "—"} />
          <ReviewRow label={t("patientForm.preferredLanguage")} value={v.preferredLanguage || "—"} />
        </ReviewBlock>
        <ReviewBlock title={t("patientForm.contact")}>
          <ReviewRow label={t("common.email")} value={v.email || "—"} />
          <ReviewRow label={t("common.phone")} value={v.phone || "—"} />
          <ReviewRow
            label={t("common.address")}
            value={[v.addressLine1, v.city, v.state, v.postalCode].filter(Boolean).join(", ") || "—"}
          />
        </ReviewBlock>
        <ReviewBlock title={t("patientForm.emergencyContact")}>
          <ReviewRow label={t("common.name")} value={v.emergencyName || "—"} />
          <ReviewRow label={t("patientForm.relationship")} value={v.emergencyRelationship || "—"} />
          <ReviewRow label={t("common.phone")} value={v.emergencyPhone || "—"} />
        </ReviewBlock>
        <ReviewBlock title={t("patientForm.insurance")}>
          <ReviewRow label={t("insurance.provider")} value={v.primaryInsurance || t("patientRegistration.selfPay")} />
          <ReviewRow label={t("patientForm.policyNumber")} value={v.policyNumber || "—"} />
        </ReviewBlock>
      </div>

      <div className="mt-6 space-y-3 rounded-md border border-border bg-surface-elevated p-4">
        <label className="flex items-start gap-3 text-sm">
          <input
            type="checkbox"
            className="mt-0.5 h-4 w-4 accent-[hsl(var(--primary))]"
            {...form.register("consentToTreat")}
          />
          <span>
            {t("patientRegistration.consentTreat")}
            <span className="text-destructive"> *</span>
          </span>
        </label>
        {errors.consentToTreat ? (
          <p className="text-xs text-destructive">{fieldError(errors.consentToTreat.message, t)}</p>
        ) : null}
        <label className="flex items-start gap-3 text-sm">
          <input
            type="checkbox"
            className="mt-0.5 h-4 w-4 accent-[hsl(var(--primary))]"
            {...form.register("consentToShare")}
          />
          <span>
            {t("patientRegistration.consentShare")}
          </span>
        </label>
      </div>
    </SectionCard>
  );
}

function ReviewBlock({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div className="rounded-md border border-border bg-surface-elevated p-3">
      <p className="mb-2 text-[10px] font-semibold uppercase tracking-widest text-muted-foreground">
        {title}
      </p>
      <dl className="space-y-1">{children}</dl>
    </div>
  );
}

function ReviewRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-3 text-sm">
      <dt className="shrink-0 text-xs text-muted-foreground">{label}</dt>
      <dd className="truncate text-right">{value}</dd>
    </div>
  );
}
