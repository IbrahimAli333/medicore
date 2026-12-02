"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Eye, EyeOff } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { routes } from "@/config/routes";
import { useI18n, type TranslationKey } from "@/i18n";
import { useLogin } from "@/lib/hooks/use-auth";
import { type ApiError } from "@/types/common";

const schema = z.object({
  email: z.string().email("auth.login.validationEmail"),
  password: z.string().min(8, "auth.login.validationPassword"),
});

export type LoginFormValues = z.infer<typeof schema>;

function fieldError(message: string | undefined, t: (key: TranslationKey) => string) {
  return message ? t(message as TranslationKey) : undefined;
}

// The API client builds English messages; the common sign-in failures are
// shown from the dictionary so front-desk staff read them in their language.
function loginErrorMessage(error: ApiError | undefined, t: (key: TranslationKey) => string) {
  if (!error?.status) return t("auth.login.unreachable");
  if (error.status === 401) return t("auth.login.invalidCredentials");
  if (error.status === 429) return t("auth.login.rateLimited");
  return error.message || undefined;
}

export function LoginForm() {
  const { t } = useI18n();
  const [showPassword, setShowPassword] = useState(false);
  const login = useLogin();
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(schema),
    defaultValues: { email: "", password: "" },
  });

  async function onSubmit(values: LoginFormValues) {
    try {
      await login.mutateAsync(values);
      toast.success(t("auth.login.success", { email: values.email }));
    } catch (error) {
      toast.error(t("auth.login.error"), { description: loginErrorMessage(error as ApiError, t) });
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
      <FormField label={t("auth.login.workEmail")} htmlFor="email" required error={fieldError(errors.email?.message, t)}>
        <Input
          id="email"
          type="email"
          autoComplete="email"
          placeholder={t("auth.login.emailPlaceholder")}
          {...register("email")}
        />
      </FormField>

      <FormField
        label={t("auth.login.password")}
        htmlFor="password"
        required
        error={fieldError(errors.password?.message, t)}
      >
        <div className="relative">
          <Input
            id="password"
            type={showPassword ? "text" : "password"}
            autoComplete="current-password"
            placeholder="••••••••"
            {...register("password")}
          />
          <button
            type="button"
            onClick={() => setShowPassword((s) => !s)}
            className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-1 text-muted-foreground hover:text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
            aria-label={showPassword ? t("auth.login.hidePassword") : t("auth.login.showPassword")}
          >
            {showPassword ? (
              <EyeOff className="h-4 w-4" />
            ) : (
              <Eye className="h-4 w-4" />
            )}
          </button>
        </div>
      </FormField>

      <div className="flex items-center justify-end">
        <Link
          href={routes.forgotPassword}
          className="text-xs font-medium text-primary hover:underline"
        >
          {t("auth.login.forgotPassword")}
        </Link>
      </div>

      <Button type="submit" className="w-full" loading={isSubmitting || login.isPending}>
        {t("auth.login.submit")}
      </Button>

      <p className="text-center text-xs text-muted-foreground">
        {t("auth.login.needAccess")}
      </p>
    </form>
  );
}
