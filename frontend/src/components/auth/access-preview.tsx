"use client";

import { CheckCircle2, Eye, Lock, ShieldCheck, Sparkles } from "lucide-react";
import Link from "next/link";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { type TranslationKey, useI18n } from "@/i18n";
import {
  type ModuleAccess,
  MODULES,
  defaultLanding,
  moduleAccessForRole,
} from "@/lib/auth/role-profiles";
import { cn } from "@/lib/utils/cn";
import { type Role } from "@/lib/constants/roles";

const MODULE_LABEL_KEYS: Record<string, TranslationKey> = {
  reception: "nav.reception",
  patients: "nav.patients",
  appointments: "nav.appointments",
  visits: "nav.visits",
  departments: "nav.departments",
  staff: "nav.staff",
  users: "nav.users",
  imaging: "nav.imaging",
  laboratory: "nav.laboratory",
  pharmacy: "nav.pharmacy",
  inventory: "nav.inventory",
  insurance: "nav.insurance",
  billing: "nav.billing",
  analytics: "nav.analytics",
  audit: "nav.auditLogs",
  admin: "nav.admin",
};

interface AccessPreviewProps {
  role: Role;
  className?: string;
  /** Compact mode renders the module strip only, no summary card chrome. */
  compact?: boolean;
}

/**
 * Module access preview. Shows every module the role can reach, tier
 * (primary/secondary/view-only), and whether they can manage or only view.
 *
 * The 4-column layout stays dense even at 12+ modules and keeps the order
 * stable across roles so reviewers can scan the same column for the same
 * module each time.
 */
export function AccessPreview({ role, className, compact }: AccessPreviewProps) {
  const { t } = useI18n();
  const access = moduleAccessForRole(role);
  const landing = defaultLanding(role);
  const total = MODULES.length;
  const accessible = access.length;

  const body = (
    <ul className="grid grid-cols-1 gap-1.5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {MODULES.map((module) => {
        const row = access.find((entry) => entry.module.id === module.id);
        const tier: "primary" | "secondary" | "view" | "none" = row
          ? row.tier === "primary"
            ? "primary"
            : row.canManage
            ? "secondary"
            : row.canView
            ? "view"
            : "none"
          : "none";
        return <ModuleCell key={module.id} module={module} tier={tier} />;
      })}
    </ul>
  );

  if (compact) {
    return <div className={cn("space-y-2", className)}>{body}</div>;
  }

  return (
    <Card className={className}>
      <CardHeader className="pb-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle className="flex items-center gap-2 text-base">
            <Sparkles className="h-4 w-4 text-muted-foreground" />
            {t("workforce.accessPreview")}
          </CardTitle>
          <span className="font-mono text-xs text-muted-foreground tabular-nums">
            {accessible} / {total}
          </span>
        </div>
        <CardDescription className="flex flex-wrap items-center gap-2 text-xs">
          {t("workforce.accessPreviewDesc")}
          <span className="text-muted-foreground">
            · {t("workforce.primaryWorkspace")}:
          </span>
          <Link
            href={landing}
            className="font-medium text-primary hover:underline"
          >
            {landing}
          </Link>
        </CardDescription>
      </CardHeader>
      <CardContent>{body}</CardContent>
    </Card>
  );
}

function ModuleCell({
  module,
  tier,
}: {
  module: ModuleAccess;
  tier: "primary" | "secondary" | "view" | "none";
}) {
  const { t } = useI18n();
  const Icon = module.icon;
  const tierMeta = {
    primary: {
      label: t("access.primary"),
      classes: "border-primary/40 bg-primary/5 text-primary",
      iconClasses: "text-primary",
    },
    secondary: {
      label: t("access.canManage"),
      classes: "border-success/30 bg-success/5 text-success",
      iconClasses: "text-success",
    },
    view: {
      label: t("access.viewOnly"),
      classes: "border-warning/30 bg-warning/5 text-warning",
      iconClasses: "text-warning",
    },
    none: {
      label: t("access.notAccessible"),
      classes: "border-border bg-surface-sunken text-muted-foreground line-through",
      iconClasses: "text-muted-foreground",
    },
  }[tier];

  const TierIcon = tier === "primary" ? Sparkles : tier === "secondary" ? ShieldCheck : tier === "view" ? Eye : Lock;

  return (
    <li>
      <div
        className={cn(
          "flex h-full items-start gap-2 rounded-md border px-2 py-1.5",
          tierMeta.classes,
        )}
      >
        <Icon className={cn("mt-0.5 h-3.5 w-3.5 shrink-0", tierMeta.iconClasses)} />
        <div className="flex min-w-0 flex-1 flex-col">
          <span className="truncate text-xs font-medium">{t(MODULE_LABEL_KEYS[module.id] ?? "common.noData")}</span>
          <span className="flex items-center gap-1 text-[10px] uppercase tracking-widest opacity-80">
            <TierIcon className="h-2.5 w-2.5" />
            {tierMeta.label}
          </span>
        </div>
        {tier !== "none" && tier === "secondary" ? (
          <CheckCircle2 className="mt-0.5 h-3 w-3 shrink-0 opacity-60" />
        ) : null}
      </div>
    </li>
  );
}
