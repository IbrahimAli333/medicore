"use client";

import { ShieldCheck } from "lucide-react";

import { Logo } from "@/components/layout/logo";
import { siteConfig } from "@/config/site";
import { useI18n } from "@/i18n";

export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const { t } = useI18n();

  return (
    <div className="relative grid min-h-screen lg:grid-cols-2">
      <div className="relative hidden flex-col justify-between overflow-hidden border-r border-border bg-surface p-10 lg:flex">
        <div className="absolute inset-0 bg-grid opacity-30" />
        <div className="absolute inset-0 bg-radial-fade" />

        <div className="relative">
          <Logo />
        </div>

        <div className="relative space-y-6">
          <div className="flex items-center gap-2 rounded-full border border-border bg-surface-elevated px-3 py-1 text-xs text-muted-foreground w-fit">
            <ShieldCheck className="h-3.5 w-3.5 text-primary" />
            {t("auth.layout.badge")}
          </div>
          <h2 className="text-balance text-3xl font-semibold leading-tight tracking-tight">
            {t("auth.layout.headlineLine1")}
            <br />
            {t("auth.layout.headlineLine2")}
          </h2>
          <p className="max-w-md text-sm text-muted-foreground">
            {t("auth.layout.description")}
          </p>
        </div>

        <p className="relative text-xs text-muted-foreground">
          {t("auth.layout.rights", { year: new Date().getFullYear(), name: siteConfig.name })}
        </p>
      </div>

      <div className="flex items-center justify-center px-6 py-12 sm:px-12">
        <div className="w-full max-w-sm">{children}</div>
      </div>
    </div>
  );
}
