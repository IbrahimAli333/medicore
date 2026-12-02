"use client";

import { ClipboardList, FileText, UserPlus, Wallet } from "lucide-react";
import Link from "next/link";
import { type ElementType } from "react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { routes } from "@/config/routes";
import { type TranslationKey, useI18n } from "@/i18n";

const ACTIONS = [
  {
    labelKey: "dashboard.action.registerPatient",
    descriptionKey: "dashboard.action.registerPatientDesc",
    href: routes.patients.new,
    icon: UserPlus,
  },
  {
    labelKey: "dashboard.action.reception",
    descriptionKey: "dashboard.action.receptionDesc",
    href: routes.reception,
    icon: ClipboardList,
  },
  {
    labelKey: "dashboard.action.verifyInsurance",
    descriptionKey: "dashboard.action.verifyInsuranceDesc",
    href: routes.insurance.list,
    icon: Wallet,
  },
  {
    labelKey: "dashboard.action.auditLog",
    descriptionKey: "dashboard.action.auditLogDesc",
    href: routes.auditLogs,
    icon: FileText,
  },
] satisfies Array<{
  labelKey: TranslationKey;
  descriptionKey: TranslationKey;
  href: string;
  icon: ElementType;
}>;

export function QuickActions() {
  const { t } = useI18n();

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle>{t("dashboard.quickActions")}</CardTitle>
      </CardHeader>
      <CardContent className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        {ACTIONS.map((a) => {
          const Icon = a.icon;
          return (
            <Link
              key={a.href}
              href={a.href}
              className="group flex items-center gap-3 rounded-md border border-border bg-surface-elevated p-3 transition-colors hover:border-primary/40 hover:bg-primary/5"
            >
              <span className="flex h-8 w-8 items-center justify-center rounded-md bg-primary/10 text-primary">
                <Icon className="h-4 w-4" />
              </span>
              <span className="flex flex-col">
                <span className="text-sm font-medium">{t(a.labelKey)}</span>
                <span className="text-xs text-muted-foreground">
                  {t(a.descriptionKey)}
                </span>
              </span>
            </Link>
          );
        })}
      </CardContent>
    </Card>
  );
}
