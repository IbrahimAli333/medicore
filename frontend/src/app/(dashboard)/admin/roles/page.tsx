"use client";

import { AlertTriangle, ShieldCheck, Sparkles, Stethoscope } from "lucide-react";
import Link from "next/link";

import { AccessPreview } from "@/components/auth/access-preview";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { PageHeader } from "@/components/shared/page-header";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { RoleBadge } from "@/components/users/role-badge";
import { RiskBadge } from "@/components/users/workforce-badges";
import { routes } from "@/config/routes";
import { type TranslationKey, useI18n } from "@/i18n";
import { ROLE_PROFILES, defaultLanding, permissionSummary } from "@/lib/auth/role-profiles";
import { ALL_ROLES } from "@/lib/constants/roles";

/**
 * Role templates page. Renders one card per role with its profile summary,
 * risk tier, and a compact module-access strip — the same data the workforce
 * admin sees when assigning a role to an individual user.
 *
 * Keeps the original page's intent (defining role policies) but presents it as
 * a registry rather than a flat table — easier to scan for "which roles touch
 * pharmacy?" or "which roles are elevated?".
 */
export default function RolesPage() {
  const { t } = useI18n();
  const sorted = [...ALL_ROLES].sort((a, b) => {
    const rankA = ROLE_PROFILES[a]?.risk === "elevated" ? 0 : ROLE_PROFILES[a]?.risk === "clinical" ? 1 : 2;
    const rankB = ROLE_PROFILES[b]?.risk === "elevated" ? 0 : ROLE_PROFILES[b]?.risk === "clinical" ? 1 : 2;
    if (rankA !== rankB) return rankA - rankB;
    return (ROLE_PROFILES[a]?.label ?? a).localeCompare(ROLE_PROFILES[b]?.label ?? b);
  });

  const elevated = sorted.filter((role) => ROLE_PROFILES[role]?.risk === "elevated");
  const clinical = sorted.filter((role) => ROLE_PROFILES[role]?.risk === "clinical");
  const operational = sorted.filter((role) => ROLE_PROFILES[role]?.risk === "operational");

  return (
    <>
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("nav.admin"), href: routes.admin.overview },
          { label: t("workforce.roleTemplates") },
        ]}
      />
      <PageHeader
        title={t("workforce.roleTemplates")}
        description={t("workforce.roleTemplatesDescription")}
      />

      <div className="grid gap-3 sm:grid-cols-3">
        <Stat
          label={t("workforce.elevatedWarning")}
          value={String(elevated.length)}
          icon={AlertTriangle}
          tone="destructive"
          hint={t("pages.admin.rolesReviewed")}
        />
        <Stat
          label={t("pages.admin.clinicalRoles")}
          value={String(clinical.length)}
          icon={Stethoscope}
          tone="warning"
          hint={t("pages.admin.directPhiAccess")}
        />
        <Stat
          label={t("pages.admin.operationalRoles")}
          value={String(operational.length)}
          icon={ShieldCheck}
          tone="muted"
          hint={t("pages.admin.workflowBound")}
        />
      </div>

      <p className="rounded-md border border-dashed border-border bg-surface px-3 py-2 text-xs text-muted-foreground">
        {t("workforce.auditHint")}
      </p>

      <div className="space-y-3">
        {sorted.map((role) => {
          const profile = ROLE_PROFILES[role];
          if (!profile) return null;
          const summary = permissionSummary(role);
          const landing = defaultLanding(role);
          return (
            <Card key={role}>
              <CardHeader className="pb-3">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <CardTitle className="flex items-center gap-2 text-base">
                        <Sparkles className="h-4 w-4 text-muted-foreground" />
                        {t(`role.${role}` as TranslationKey)}
                      </CardTitle>
                      <RoleBadge role={role} />
                      <RiskBadge role={role} />
                    </div>
                    <CardDescription className="mt-1 max-w-2xl">
                      {profile.summary}
                    </CardDescription>
                  </div>
                  <div className="flex flex-wrap items-center gap-3 text-[11px] text-muted-foreground">
                    <Marker label={t("pages.admin.modules")} value={summary.modules.length} />
                    <Marker label={t("pages.admin.capabilities")} value={summary.totalReadable} />
                    <Marker label={t("pages.admin.manageActions")} value={summary.totalManageable} />
                    <Link
                      href={landing}
                      className="text-primary hover:underline"
                    >
                      {t("pages.admin.defaultLanding")} →
                    </Link>
                  </div>
                </div>
                {profile.elevatedNotes ? (
                  <div className="mt-2 inline-flex items-start gap-2 rounded-md border border-destructive/40 bg-destructive/5 px-2 py-1.5 text-xs text-destructive">
                    <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                    <span>{profile.elevatedNotes}</span>
                  </div>
                ) : null}
              </CardHeader>
              <CardContent>
                <AccessPreview role={role} compact />
              </CardContent>
            </Card>
          );
        })}
      </div>
    </>
  );
}

function Marker({ label, value }: { label: string; value: number }) {
  return (
    <span className="inline-flex items-center gap-1 rounded-md border border-border bg-surface-elevated px-2 py-0.5">
      <span className="text-[10px] uppercase tracking-widest text-muted-foreground">{label}</span>
      <span className="font-mono font-semibold tabular-nums">{value}</span>
    </span>
  );
}

function Stat({
  label,
  value,
  icon: Icon,
  tone,
  hint,
}: {
  label: string;
  value: string;
  icon: typeof ShieldCheck;
  tone: "destructive" | "warning" | "muted";
  hint: string;
}) {
  return (
    <Card
      className={
        tone === "destructive"
          ? "border-destructive/40"
          : tone === "warning"
            ? "border-warning/40"
            : undefined
      }
    >
      <CardContent className="flex items-start justify-between gap-3 p-4">
        <div>
          <p className="text-[10px] uppercase tracking-widest text-muted-foreground">{label}</p>
          <p className="mt-1 font-mono text-2xl font-semibold tabular-nums">{value}</p>
          <p className="text-[11px] text-muted-foreground">{hint}</p>
        </div>
        <Icon
          className={
            tone === "destructive"
              ? "h-5 w-5 text-destructive"
              : tone === "warning"
                ? "h-5 w-5 text-warning"
                : "h-5 w-5 text-muted-foreground"
          }
        />
      </CardContent>
    </Card>
  );
}
