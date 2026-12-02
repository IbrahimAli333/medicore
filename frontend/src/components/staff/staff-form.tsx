"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Save } from "lucide-react";
import { Controller, useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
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
import { type TranslationKey, useI18n } from "@/i18n";
import { getApiErrorDetails, getApiErrorMessage } from "@/lib/api/errors";
import { assignableRoles } from "@/lib/auth/permissions";
import { ALL_ROLES, ROLES, type Role } from "@/lib/constants/roles";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import { type Department } from "@/types/department";
import { type Staff } from "@/types/staff";

const backendRoles = ALL_ROLES as [Role, ...Role[]];

export const staffFormSchema = z.object({
  fullName: z.string().min(2).max(255).optional(),
  email: z.string().email().optional(),
  password: z.string().min(8).max(128).optional(),
  role: z.enum(backendRoles).optional(),
  employeeId: z.string().min(1).max(100),
  departmentId: z.string().optional(),
  specialization: z.string().max(255).optional().or(z.literal("")),
  phone: z.string().max(50).optional().or(z.literal("")),
  emergencyContact: z.string().max(500).optional().or(z.literal("")),
  hireDate: z.string().optional().or(z.literal("")),
  status: z.enum(["active", "on_leave", "suspended", "terminated"]),
});

export type StaffFormValues = z.infer<typeof staffFormSchema>;

interface StaffFormProps {
  mode?: "create" | "edit";
  departments: Department[];
  defaultValues?: Partial<StaffFormValues>;
  onSubmitted?: (values: StaffFormValues) => Promise<void> | void;
  isPending?: boolean;
}

export function StaffForm({
  mode = "create",
  departments,
  defaultValues,
  onSubmitted,
  isPending,
}: StaffFormProps) {
  const { t } = useI18n();
  const currentRole = useAuthStore((s) => s.user?.role ?? null);
  // Only roles the backend lets this user grant; hr_staff never sees admin or hr_staff.
  const roleOptions = assignableRoles(currentRole);
  const requiredMessage = t("validation.required");
  const emailMessage = t("validation.email");
  const passwordMessage = t("validation.passwordMin");
  const localizedStaffFormSchema = staffFormSchema.extend({
    fullName: z.string().min(2, requiredMessage).max(255).optional(),
    email: z.string().email(emailMessage).optional(),
    password: z.string().min(8, passwordMessage).max(128).optional(),
    employeeId: z.string().min(1, requiredMessage).max(100),
  });
  const {
    register,
    handleSubmit,
    control,
    formState: { errors, isSubmitting, isDirty },
    reset,
  } = useForm<StaffFormValues>({
    resolver: zodResolver(
      mode === "create"
        ? localizedStaffFormSchema.extend({
            fullName: z.string().min(2, requiredMessage).max(255),
            email: z.string().email(emailMessage),
            password: z.string().min(8, passwordMessage).max(128),
            role: z.enum(backendRoles).refine((role) => roleOptions.includes(role), requiredMessage),
          })
        : localizedStaffFormSchema,
    ),
    defaultValues: {
      role: "doctor",
      status: "active",
      departmentId: "none",
      ...defaultValues,
    },
  });

  async function onSubmit(values: StaffFormValues) {
    try {
      await onSubmitted?.(values);
      toastSaved(mode === "create" ? t("staffForm.toastCreated") : t("staffForm.toastSaved"));
      if (mode === "create") {
        reset({ role: "doctor", status: "active", departmentId: "none" });
      } else {
        reset(values);
      }
    } catch (err) {
      toastError(
        mode === "create" ? t("staffForm.toastCreateError") : t("staffForm.toastSaveError"),
        getApiErrorDetails(err) ?? getApiErrorMessage(err),
      );
    }
  }

  return (
    <form id="staff-form" onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {mode === "create" ? (
          <>
            <FormField label={t("staffForm.fullName")} htmlFor="fullName" required error={errors.fullName?.message}>
              <Input id="fullName" autoFocus autoComplete="name" {...register("fullName")} />
            </FormField>
            <FormField label={t("staffForm.workEmail")} htmlFor="email" required error={errors.email?.message}>
              <Input id="email" type="email" autoComplete="email" {...register("email")} />
            </FormField>
            <FormField label={t("staffForm.temporaryPassword")} htmlFor="password" required error={errors.password?.message}>
              <Input id="password" type="password" autoComplete="new-password" {...register("password")} />
            </FormField>
            <FormField label={t("workforce.filterRole")} htmlFor="role" required error={errors.role?.message}>
              <Controller
                control={control}
                name="role"
                render={({ field }) => (
                  <Select value={field.value} onValueChange={field.onChange}>
                    <SelectTrigger id="role">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {roleOptions.map((role) => (
                        <SelectItem key={role} value={role}>
                          {t(`role.${role}` as TranslationKey)}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                )}
              />
            </FormField>
          </>
        ) : null}

        <FormField label={t("staffForm.employeeId")} htmlFor="employeeId" required error={errors.employeeId?.message}>
          <Input id="employeeId" autoComplete="off" {...register("employeeId")} />
        </FormField>
        <FormField label={t("common.department")} htmlFor="departmentId" error={errors.departmentId?.message}>
          <Controller
            control={control}
            name="departmentId"
            render={({ field }) => (
              <Select value={field.value ?? "none"} onValueChange={field.onChange}>
                <SelectTrigger id="departmentId">
                  <SelectValue placeholder={t("staffForm.unassigned")} />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="none">{t("staffForm.unassigned")}</SelectItem>
                  {departments.map((department) => (
                    <SelectItem key={department.id} value={department.id}>
                      {department.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            )}
          />
        </FormField>
        <FormField label={t("staffForm.specialization")} htmlFor="specialization" error={errors.specialization?.message}>
          <Input id="specialization" autoComplete="off" {...register("specialization")} />
        </FormField>
        <FormField label={t("common.phone")} htmlFor="phone" error={errors.phone?.message}>
          <Input id="phone" autoComplete="tel" {...register("phone")} />
        </FormField>
        <FormField label={t("staffForm.hireDate")} htmlFor="hireDate" error={errors.hireDate?.message}>
          <Input id="hireDate" type="date" {...register("hireDate")} />
        </FormField>
        <FormField label={t("common.status")} htmlFor="status" error={errors.status?.message}>
          <Controller
            control={control}
            name="status"
            render={({ field }) => (
              <Select value={field.value} onValueChange={field.onChange}>
                <SelectTrigger id="status">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="active">{t("common.active")}</SelectItem>
                  <SelectItem value="on_leave">{t("common.onLeave")}</SelectItem>
                  <SelectItem value="suspended">{t("common.suspended")}</SelectItem>
                  <SelectItem value="terminated">{t("common.terminated")}</SelectItem>
                </SelectContent>
              </Select>
            )}
          />
        </FormField>
        <FormField label={t("staffForm.emergencyContact")} htmlFor="emergencyContact" className="md:col-span-2">
          <Textarea id="emergencyContact" rows={3} {...register("emergencyContact")} />
        </FormField>
      </div>

      <div className="flex justify-end">
        <Button
          type="submit"
          loading={isSubmitting || isPending}
          disabled={mode === "edit" ? !isDirty : false}
        >
          <Save className="h-4 w-4" />
          {mode === "create" ? t("staffForm.createSubmit") : t("staffForm.saveChanges")}
        </Button>
      </div>
    </form>
  );
}

export function defaultsFromStaff(staff: Staff): Partial<StaffFormValues> {
  return {
    employeeId: staff.employeeId,
    departmentId: staff.departmentId ?? "none",
    specialization: staff.title ?? "",
    phone: staff.phone ?? "",
    hireDate: staff.hireDate?.slice(0, 10) ?? "",
    status: staff.status,
  };
}

export function backendRole(value: StaffFormValues["role"]): Role {
  return value ?? ROLES.DOCTOR;
}
