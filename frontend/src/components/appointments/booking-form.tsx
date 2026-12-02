"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { format } from "date-fns";
import { CalendarCheck, Save } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useMemo } from "react";
import { Controller, useForm } from "react-hook-form";
import { z } from "zod";

import { AppointmentTypeBadge } from "@/components/appointments/appointment-type-badge";
import { DepartmentSelect } from "@/components/appointments/department-select";
import { DoctorSelect } from "@/components/appointments/doctor-select";
import { TimeSlotPicker } from "@/components/appointments/time-slot-picker";
import { PatientBanner } from "@/components/patients/patient-banner";
import { PatientSearchCombobox } from "@/components/patients/patient-search-combobox";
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
import { useAvailableAppointmentSlots, useCreateAppointment } from "@/lib/hooks/use-appointments";
import { formatDateTime } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { type AppointmentProvider, type AppointmentType } from "@/types/appointment";
import { type Department } from "@/types/department";
import { type Patient } from "@/types/patient";

const schema = z.object({
  patientId: z.string().min(1, "validation.required"),
  departmentId: z.string().min(1, "validation.required"),
  doctorId: z.string().min(1, "validation.required"),
  date: z.string().min(1, "validation.required"),
  startAt: z.string().min(1, "validation.pickTimeSlot"),
  durationMinutes: z.coerce.number().int().min(5).max(240),
  type: z.enum([
    "consultation",
    "follow_up",
    "procedure",
    "lab",
    "imaging",
    "telehealth",
  ]),
  reason: z.string().max(500).optional().or(z.literal("")),
});

export type BookingFormValues = z.infer<typeof schema>;

interface BookingFormProps {
  departments: Department[];
  doctors: AppointmentProvider[];
  patients: Patient[];
  /** Optional pre-selected patient (e.g. coming from a patient row). */
  defaultPatientId?: string;
  /** Display label shown before the patient list resolves. Currently unused
   *  visually (the combobox shows the resolved patient), kept for callers. */
  defaultPatientLabel?: string;
}

const TYPE_OPTIONS: AppointmentType[] = [
  "consultation",
  "follow_up",
  "procedure",
  "lab",
  "imaging",
  "telehealth",
];

const TYPE_LABEL_KEY: Record<AppointmentType, TranslationKey> = {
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

export function BookingForm({
  departments,
  doctors,
  patients,
  defaultPatientId,
}: BookingFormProps) {
  const { t, formatDate } = useI18n();
  const router = useRouter();
  const createAppointment = useCreateAppointment();

  const {
    register,
    handleSubmit,
    control,
    watch,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<BookingFormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      patientId: defaultPatientId ?? "",
      departmentId: "",
      doctorId: "",
      date: format(new Date(), "yyyy-MM-dd"),
      startAt: "",
      durationMinutes: 30,
      type: "consultation",
      reason: "",
    },
  });

  const departmentId = watch("departmentId");
  const doctorId = watch("doctorId");
  const date = watch("date");
  const startAt = watch("startAt");
  const type = watch("type");
  const patientId = watch("patientId");
  const watchedDurationMinutes = Number(watch("durationMinutes") || 30);
  const durationMinutes =
    Number.isFinite(watchedDurationMinutes) &&
    watchedDurationMinutes >= 5 &&
    watchedDurationMinutes <= 240
      ? watchedDurationMinutes
      : 30;

  const selectedPatient = useMemo(
    () => patients.find((p) => p.id === patientId),
    [patients, patientId],
  );

  const slotsQuery = useAvailableAppointmentSlots(
    doctorId && date
      ? {
          doctorId,
          departmentId: departmentId || undefined,
          date,
          durationMinutes,
        }
      : undefined,
  );
  const slots = useMemo(
    () => (slotsQuery.isError ? [] : slotsQuery.data ?? []),
    [slotsQuery.data, slotsQuery.isError],
  );
  const hasAvailabilityError = Boolean(doctorId && slotsQuery.isError);

  useEffect(() => {
    if (!startAt || !slotsQuery.isSuccess) return;
    const selectedSlot = slots.find((slot) => slot.start === startAt);
    if (!selectedSlot?.available) {
      setValue("startAt", "");
    }
  }, [setValue, slots, slotsQuery.isSuccess, startAt]);

  async function onSubmit(values: BookingFormValues) {
    if (slotsQuery.isError) {
      toastError(
        t("pages.appointments.slotErrorTitle"),
        getApiErrorMessage(slotsQuery.error),
      );
      return;
    }

    try {
      const appointment = await createAppointment.mutateAsync({
        patientId: values.patientId,
        doctorId: values.doctorId,
        departmentId: values.departmentId,
        startAt: values.startAt,
        durationMinutes: values.durationMinutes,
        type: values.type,
        status: "scheduled",
        reason: values.reason || undefined,
      });
      toastSaved(
        t("pages.appointments.toastBooked"),
        // date-fns carries its own month/day names, so this reads correctly
        // even where the browser lacks Azerbaijani Intl data.
        formatDateTime(appointment.startAt, "EEE, d MMM, HH:mm"),
      );
      router.push(routes.appointments.list);
    } catch (error) {
      toastError(t("pages.appointments.toastBookError"), getApiErrorDetails(error) ?? getApiErrorMessage(error));
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>{t("pages.appointments.patientVisitType")}</CardTitle>
          <CardDescription>
            {t("pages.appointments.patientVisitDescriptionPrefix")}{" "}
            <a className="text-primary hover:underline" href={routes.patients.new}>
              {t("pages.appointments.registeredFirst")}
            </a>
            .
          </CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <FormField
            label={t("common.patient")}
            htmlFor="patientId"
            required
            error={fieldError(errors.patientId?.message, t)}
            className="md:col-span-2"
            description={t("pages.appointments.patientSearchDescription")}
          >
            <Controller
              control={control}
              name="patientId"
              render={({ field }) => (
                <PatientSearchCombobox
                  id="patientId"
                  patients={patients}
                  value={field.value}
                  onSelect={(p) => field.onChange(p.id)}
                  onClear={() => field.onChange("")}
                  autoFocus={!field.value}
                />
              )}
            />
          </FormField>
          {selectedPatient ? (
            <div className="md:col-span-2">
              <PatientBanner patient={selectedPatient} compact />
            </div>
          ) : null}
          <FormField label={t("pages.appointments.visitType")} htmlFor="type" required>
            <Controller
              control={control}
              name="type"
              render={({ field }) => (
                <Select value={field.value} onValueChange={field.onChange}>
                  <SelectTrigger id="type">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {TYPE_OPTIONS.map((type) => (
                      <SelectItem key={type} value={type}>
                        {t(TYPE_LABEL_KEY[type])}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              )}
            />
          </FormField>
          <FormField
            label={t("pages.appointments.reason")}
            htmlFor="reason"
            className="md:col-span-2"
            description={t("pages.appointments.reasonDesc")}
          >
            <Textarea id="reason" rows={2} {...register("reason")} />
          </FormField>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("pages.appointments.departmentClinician")}</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <FormField label={t("common.department")} htmlFor="departmentId" required error={fieldError(errors.departmentId?.message, t)}>
            <Controller
              control={control}
              name="departmentId"
              render={({ field }) => (
                <DepartmentSelect
                  id="departmentId"
                  value={field.value}
                  onChange={(v) => {
                    field.onChange(v);
                    // Clear doctor since pool changes.
                    setValue("doctorId", "");
                    setValue("startAt", "");
                  }}
                  departments={departments}
                />
              )}
            />
          </FormField>
          <FormField label={t("pages.appointments.clinician")} htmlFor="doctorId" required error={fieldError(errors.doctorId?.message, t)}>
            <Controller
              control={control}
              name="doctorId"
              render={({ field }) => (
                <DoctorSelect
                  id="doctorId"
                  value={field.value}
                  onChange={(v) => {
                    field.onChange(v);
                    setValue("startAt", "");
                  }}
                  doctors={doctors}
                  departmentId={departmentId || undefined}
                />
              )}
            />
          </FormField>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex flex-row items-start justify-between space-y-0">
          <div className="space-y-1">
            <CardTitle>{t("pages.appointments.dateTime")}</CardTitle>
            <CardDescription>
              {doctorId
                ? t("pages.appointments.pickSlot")
                : t("pages.appointments.selectClinicianSlots")}
            </CardDescription>
          </div>
          {type ? <AppointmentTypeBadge type={type} /> : null}
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <FormField label={t("common.date")} htmlFor="date" required>
              <Input
                id="date"
                type="date"
                min={format(new Date(), "yyyy-MM-dd")}
                {...register("date")}
              />
            </FormField>
            <FormField label={t("pages.appointments.durationMinutes")} htmlFor="durationMinutes" required>
              <Input
                id="durationMinutes"
                type="number"
                min={5}
                max={240}
                step={5}
                {...register("durationMinutes")}
              />
            </FormField>
            <FormField label={t("pages.appointments.selectedSlot")} htmlFor="startAt" error={fieldError(errors.startAt?.message, t)}>
              <Input
                id="startAt"
                readOnly
                value={startAt ? formatDate(startAt, { hour: "numeric", minute: "2-digit" }) : ""}
                placeholder="—"
              />
            </FormField>
          </div>

          {doctorId ? (
            <Controller
              control={control}
              name="startAt"
              render={({ field }) => (
                <TimeSlotPicker
                  slots={slots}
                  isLoading={slotsQuery.isLoading}
                  error={slotsQuery.isError ? slotsQuery.error : undefined}
                  onRetry={() => slotsQuery.refetch()}
                  value={field.value}
                  onChange={field.onChange}
                />
              )}
            />
          ) : null}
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
        <Button
          type="submit"
          loading={isSubmitting || createAppointment.isPending}
          disabled={hasAvailabilityError}
        >
          {startAt ? <CalendarCheck className="h-4 w-4" /> : <Save className="h-4 w-4" />}
          {t("pages.appointments.book")}
        </Button>
      </div>
    </form>
  );
}
