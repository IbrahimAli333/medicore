"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Save } from "lucide-react";
import { useRouter } from "next/navigation";
import { Controller, useForm } from "react-hook-form";
import { z } from "zod";

import { InsuranceProviderSelect } from "@/components/patients/insurance-provider-select";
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
import { getApiErrorDetails, getApiErrorMessage } from "@/lib/api/errors";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { type Patient, type PatientCreatePayload } from "@/types/patient";

const optionalStr = (max: number) =>
  z.string().max(max).optional().or(z.literal(""));

export const patientFormSchema = z.object({
  firstName: z.string().min(1, "validation.required").max(80),
  middleName: z.string().max(80).optional().or(z.literal("")),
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

  email: z.string().email("validation.email").optional().or(z.literal("")),
  phone: z
    .string()
    .min(7, "validation.phoneTooShort")
    .max(20, "validation.phoneTooLong")
    .optional()
    .or(z.literal("")),

  addressLine1: z.string().max(120).optional().or(z.literal("")),
  addressLine2: z.string().max(120).optional().or(z.literal("")),
  city: z.string().max(80).optional().or(z.literal("")),
  state: z.string().max(40).optional().or(z.literal("")),
  postalCode: z.string().max(20).optional().or(z.literal("")),
  country: z.string().max(80).optional().or(z.literal("")),

  emergencyName: z.string().max(120).optional().or(z.literal("")),
  emergencyRelationship: z.string().max(60).optional().or(z.literal("")),
  emergencyPhone: z.string().max(20).optional().or(z.literal("")),

  primaryInsuranceId: z.string().max(64).optional().or(z.literal("")),
  primaryInsurance: z.string().max(120).optional().or(z.literal("")),
  policyNumber: z.string().max(80).optional().or(z.literal("")),

  allergies: z.string().max(500).optional().or(z.literal("")),
  notes: z.string().max(2000).optional().or(z.literal("")),
});

export type PatientFormValues = z.infer<typeof patientFormSchema>;

interface PatientFormProps {
  defaultValues?: Partial<PatientFormValues>;
  mode?: "create" | "edit";
  onSubmitted?: (values: PatientFormValues) => Promise<void> | void;
  isPending?: boolean;
}

function fieldError(message: string | undefined, t: (key: TranslationKey) => string) {
  return message ? t(message as TranslationKey) : undefined;
}

export function PatientForm({
  defaultValues,
  mode = "create",
  onSubmitted,
  isPending,
}: PatientFormProps) {
  const { t } = useI18n();
  const router = useRouter();
  const {
    register,
    handleSubmit,
    control,
    setValue,
    formState: { errors, isSubmitting, isDirty },
    reset,
  } = useForm<PatientFormValues>({
    resolver: zodResolver(patientFormSchema),
    defaultValues: {
      sex: "unknown",
      country: "Azerbaijan",
      ...defaultValues,
    },
  });

  async function onSubmit(values: PatientFormValues) {
    try {
      await onSubmitted?.(values);
      toastSaved(
        mode === "create"
          ? `${t("patientForm.registeredToast")}: ${values.firstName} ${values.lastName}`
          : `${t("patientForm.updatedToast")}: ${values.firstName} ${values.lastName}`,
      );
      if (mode === "create") {
        router.push(routes.patients.list);
      } else {
        reset(values);
      }
    } catch (error) {
      toastError(
        mode === "create" ? t("patientForm.registerError") : t("patientForm.updateError"),
        getApiErrorDetails(error) ?? getApiErrorMessage(error),
      );
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>{t("patientForm.demographics")}</CardTitle>
          <CardDescription>
            {t("patientForm.demographicsDesc")}
          </CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          <FormField label={t("patientForm.firstName")} htmlFor="firstName" required error={fieldError(errors.firstName?.message, t)}>
            <Input id="firstName" {...register("firstName")} />
          </FormField>
          <FormField label={t("patientForm.middleName")} htmlFor="middleName" error={fieldError(errors.middleName?.message, t)}>
            <Input id="middleName" {...register("middleName")} />
          </FormField>
          <FormField label={t("patientForm.lastName")} htmlFor="lastName" required error={fieldError(errors.lastName?.message, t)}>
            <Input id="lastName" {...register("lastName")} />
          </FormField>
          <FormField label={t("patientForm.dateOfBirth")} htmlFor="dateOfBirth" required error={fieldError(errors.dateOfBirth?.message, t)}>
            <Input id="dateOfBirth" type="date" {...register("dateOfBirth")} />
          </FormField>
          <FormField label={t("patientForm.sex")} htmlFor="sex" required error={fieldError(errors.sex?.message, t)}>
            <Controller
              control={control}
              name="sex"
              render={({ field }) => (
                <Select value={field.value} onValueChange={field.onChange}>
                  <SelectTrigger id="sex">
                    <SelectValue placeholder={t("common.select")} />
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
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("patientForm.intakeInformation")}</CardTitle>
          <CardDescription>{t("patientForm.intakeInformationDesc")}</CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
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
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("patientForm.contact")}</CardTitle>
          <CardDescription>{t("patientForm.contactDesc")}</CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 md:grid-cols-2">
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
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("patientForm.emergencyContact")}</CardTitle>
          <CardDescription>{t("patientForm.emergencyContactDesc")}</CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <FormField label={t("patientForm.fullName")} htmlFor="emergencyName">
            <Input id="emergencyName" {...register("emergencyName")} />
          </FormField>
          <FormField label={t("patientForm.relationship")} htmlFor="emergencyRelationship">
            <Input id="emergencyRelationship" placeholder={t("patientForm.relationshipPlaceholder")} {...register("emergencyRelationship")} />
          </FormField>
          <FormField label={t("common.phone")} htmlFor="emergencyPhone">
            <Input id="emergencyPhone" type="tel" {...register("emergencyPhone")} />
          </FormField>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("patientForm.insurance")}</CardTitle>
          <CardDescription>{t("patientForm.insuranceDesc")}</CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 md:grid-cols-3">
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
                    setValue("primaryInsurance", provider?.name ?? "", { shouldDirty: true });
                  }}
                />
              )}
            />
          </FormField>
          <FormField label={t("patientForm.policyNumber")} htmlFor="policyNumber">
            <Input id="policyNumber" {...register("policyNumber")} />
          </FormField>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("patientForm.clinicalNotes")}</CardTitle>
          <CardDescription>{t("patientForm.clinicalNotesDesc")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <FormField label={t("patientForm.knownAllergies")} htmlFor="allergies" description={t("patientForm.allergiesPlaceholder")}>
            <Input id="allergies" {...register("allergies")} />
          </FormField>
          <FormField label={t("patientForm.intakeNotes")} htmlFor="notes">
            <Textarea id="notes" rows={4} {...register("notes")} />
          </FormField>
        </CardContent>
      </Card>

      <div className="sticky bottom-0 -mx-4 flex items-center justify-end gap-2 border-t border-border bg-background/95 px-4 py-3 backdrop-blur sm:-mx-6">
        <Button
          type="button"
          variant="ghost"
          onClick={() => router.back()}
          disabled={isSubmitting}
        >
          {t("common.cancel")}
        </Button>
        <Button type="submit" loading={isSubmitting || isPending} disabled={!isDirty && mode === "edit"}>
          <Save className="h-4 w-4" />
          {mode === "create" ? t("pages.patients.new") : t("patientForm.saveChanges")}
        </Button>
      </div>
    </form>
  );
}

export function patientFormToPayload(values: PatientFormValues): PatientCreatePayload {
  return {
    firstName: values.firstName,
    middleName: values.middleName || undefined,
    lastName: values.lastName,
    dateOfBirth: values.dateOfBirth,
    sex: values.sex,
    identityNumber: values.identityNumber,
    organization: values.organization,
    socialGuaranteeNumber: values.socialGuaranteeNumber,
    archiveNumber: values.archiveNumber,
    fileNumber: values.fileNumber,
    bloodGroup: values.bloodGroup,
    workplace: values.workplace,
    priorityReason: values.priorityReason,
    preferredLanguage: values.preferredLanguage,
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
    primaryInsuranceId: values.primaryInsuranceId,
    primaryInsurance: values.primaryInsurance,
    insurancePolicyNumber: values.policyNumber,
    allergies: values.allergies
      ? values.allergies.split(",").map((item) => item.trim()).filter(Boolean)
      : undefined,
    notes: values.notes || undefined,
  };
}

export function patientToFormValues(patient: Patient): Partial<PatientFormValues> {
  return {
    firstName: patient.firstName,
    middleName: patient.middleName ?? "",
    lastName: patient.lastName,
    dateOfBirth: patient.dateOfBirth.slice(0, 10),
    sex: patient.sex,
    identityNumber: patient.identityNumber ?? "",
    organization: patient.organization ?? "",
    socialGuaranteeNumber: patient.socialGuaranteeNumber ?? "",
    archiveNumber: patient.archiveNumber ?? "",
    fileNumber: patient.fileNumber ?? "",
    bloodGroup: patient.bloodGroup ?? "",
    workplace: patient.workplace ?? "",
    priorityReason: patient.priorityReason ?? "",
    preferredLanguage: patient.preferredLanguage ?? "",
    email: patient.email ?? "",
    phone: patient.phone ?? "",
    addressLine1: patient.address?.line1 ?? "",
    addressLine2: patient.address?.line2 ?? "",
    city: patient.address?.city ?? "",
    state: patient.address?.state ?? "",
    postalCode: patient.address?.postalCode ?? "",
    country: patient.address?.country ?? "Azerbaijan",
    emergencyName: patient.emergencyContact?.name ?? "",
    emergencyRelationship: patient.emergencyContact?.relationship ?? "",
    emergencyPhone: patient.emergencyContact?.phone ?? "",
    primaryInsuranceId: patient.primaryInsuranceId ?? "",
    primaryInsurance: patient.primaryInsurance ?? "",
    policyNumber: patient.insurancePolicyNumber ?? "",
    allergies: patient.allergies?.join(", ") ?? "",
    notes: patient.notes ?? "",
  };
}
