"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { useI18n, type TranslationKey } from "@/i18n";
import { useChangePassword } from "@/lib/hooks/use-auth";
import { type ApiError } from "@/types/common";

// Mirrors backend/app/schemas/user.py PasswordChange.
const PASSWORD_MIN = 8;
const PASSWORD_MAX = 128;

// Backend details for 400 responses from POST /auth/change-password.
const WRONG_CURRENT_DETAIL = "Current password is incorrect";
const SAME_PASSWORD_DETAIL = "New password must be different from the current password";

const schema = z
  .object({
    currentPassword: z.string().min(1, "auth.changePassword.validationCurrent"),
    newPassword: z
      .string()
      .min(PASSWORD_MIN, "auth.changePassword.validationLength")
      .max(PASSWORD_MAX, "auth.changePassword.validationLength"),
    confirmPassword: z.string(),
  })
  .refine((values) => values.newPassword === values.confirmPassword, {
    path: ["confirmPassword"],
    message: "auth.changePassword.validationMatch",
  })
  .refine((values) => values.newPassword !== values.currentPassword, {
    path: ["newPassword"],
    message: "auth.changePassword.validationDifferent",
  });

export type ChangePasswordFormValues = z.infer<typeof schema>;

function fieldError(message: string | undefined, t: (key: TranslationKey) => string) {
  return message ? t(message as TranslationKey) : undefined;
}

function submitErrorKey(error: ApiError): TranslationKey | null {
  if (error.status === 429) return "auth.changePassword.errorRateLimited";
  if (error.status === 400 && error.message === WRONG_CURRENT_DETAIL) return "auth.changePassword.errorCurrent";
  if (error.status === 400 && error.message === SAME_PASSWORD_DETAIL) return "auth.changePassword.validationDifferent";
  return null;
}

export function ChangePasswordForm() {
  const { t } = useI18n();
  const changePassword = useChangePassword();
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<ChangePasswordFormValues>({
    resolver: zodResolver(schema),
    defaultValues: { currentPassword: "", newPassword: "", confirmPassword: "" },
  });

  async function onSubmit(values: ChangePasswordFormValues) {
    try {
      await changePassword.mutateAsync({
        currentPassword: values.currentPassword,
        newPassword: values.newPassword,
      });
      toast.success(t("auth.changePassword.success"));
    } catch (error) {
      const apiError = error as ApiError;
      const key = submitErrorKey(apiError);
      if (key === "auth.changePassword.errorCurrent") {
        setError("currentPassword", { message: key });
      } else if (key === "auth.changePassword.validationDifferent") {
        setError("newPassword", { message: key });
      } else {
        toast.error(key ? t(key) : apiError.message || t("auth.changePassword.error"));
      }
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
      <FormField
        label={t("auth.changePassword.currentPassword")}
        htmlFor="currentPassword"
        required
        error={fieldError(errors.currentPassword?.message, t)}
      >
        <Input
          id="currentPassword"
          type="password"
          autoComplete="current-password"
          {...register("currentPassword")}
        />
      </FormField>

      <FormField
        label={t("auth.changePassword.newPassword")}
        htmlFor="newPassword"
        required
        description={t("auth.changePassword.hint")}
        error={fieldError(errors.newPassword?.message, t)}
      >
        <Input id="newPassword" type="password" autoComplete="new-password" {...register("newPassword")} />
      </FormField>

      <FormField
        label={t("auth.changePassword.confirmPassword")}
        htmlFor="confirmPassword"
        required
        error={fieldError(errors.confirmPassword?.message, t)}
      >
        <Input
          id="confirmPassword"
          type="password"
          autoComplete="new-password"
          {...register("confirmPassword")}
        />
      </FormField>

      <Button type="submit" className="w-full" loading={isSubmitting || changePassword.isPending}>
        {t("auth.changePassword.submit")}
      </Button>
    </form>
  );
}
