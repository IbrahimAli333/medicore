"use client";

import {
  AlertTriangle,
  Building2,
  Clock,
  Globe,
  Key,
  ScrollText,
  ShieldCheck,
  Sparkles,
  Users as UsersIcon,
} from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import * as React from "react";

import { AccessPreview } from "@/components/auth/access-preview";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { LoginFailuresCard } from "@/components/users/login-failures-card";
import { RoleBadge } from "@/components/users/role-badge";
import { UserStatusBadge } from "@/components/users/user-status-badge";
import {
  DepartmentChip,
  LanguageChip,
  RiskBadge,
} from "@/components/users/workforce-badges";
import { routes } from "@/config/routes";
import { LOCALE_LABELS, LOCALES, type Locale, type TranslationKey, useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { assignableRoles, canManageAccountRole, hasBackendPermission } from "@/lib/auth/permissions";
import { ROLE_PROFILES, defaultLanding, permissionSummary } from "@/lib/auth/role-profiles";
import { type Role } from "@/lib/constants/roles";
import { useUpdateUser, useUser } from "@/lib/hooks/use-users";
import { formatDate, formatRelative, initials } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import { type UserShiftStatus } from "@/types/user";

const SHIFT_LABEL_KEY: Record<UserShiftStatus, TranslationKey> = {
  on_duty: "workforce.shift.on_duty",
  off_duty: "workforce.shift.off_duty",
  on_break: "workforce.shift.on_break",
  on_leave: "workforce.shift.on_leave",
};

const SHIFT_TONE: Record<UserShiftStatus, string> = {
  on_duty: "border-success/40 bg-success/10 text-success",
  on_break: "border-warning/40 bg-warning/10 text-warning",
  off_duty: "border-border bg-surface text-muted-foreground",
  on_leave: "border-border bg-surface text-muted-foreground",
};

export default function UserDetailPage() {
  const params = useParams<{ id: string }>();
  const { t } = useI18n();
  const userQuery = useUser(params?.id ?? "");
  const updateUser = useUpdateUser();
  const currentRole = useAuthStore((s) => s.user?.role ?? null);
  const canReviewSignIns = hasBackendPermission(currentRole, "audit_logs.view");
  const user = userQuery.data;
  const [previewRole, setPreviewRole] = React.useState<Role>("receptionist");
  const [previewLanguage, setPreviewLanguage] = React.useState<Locale | "unset">("unset");

  React.useEffect(() => {
    if (!user) return;
    setPreviewRole(user.role);
    setPreviewLanguage(user.languagePreference ?? "unset");
  }, [user]);

  if (userQuery.isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-24" />
        <Skeleton className="h-96" />
      </div>
    );
  }

  if (userQuery.isError || !user) {
    return <ErrorState description={getApiErrorMessage(userQuery.error)} onRetry={() => userQuery.refetch()} />;
  }

  const profile = ROLE_PROFILES[user.role];
  const landing = defaultLanding(user.role);
  const summary = permissionSummary(user.role);
  const elevated = profile?.risk === "elevated";
  const roleChanged = previewRole !== user.role;
  // Mirror the backend: only roles this user may grant, and only on accounts they may manage.
  const canChangeRole = canManageAccountRole(currentRole, user.role);
  const roleOptions = canChangeRole ? assignableRoles(currentRole) : [user.role];
  const userId = user.id;
  const userName = user.name;

  async function saveRole() {
    try {
      await updateUser.mutateAsync({ id: userId, payload: { role: previewRole } });
      toastSaved(
        t("workforce.roleUpdated"),
        t("workforce.roleUpdatedDesc", {
          name: userName,
          role: t(`role.${previewRole}` as TranslationKey),
        }),
      );
    } catch (error) {
      toastError(t("workforce.roleUpdateError"), getApiErrorMessage(error));
    }
  }

  return (
    <>
      <Breadcrumbs
        items={[
          { label: t("common.home"), href: routes.dashboard },
          { label: t("workforce.title"), href: routes.users.list },
          { label: user.name },
        ]}
      />
      <PageHeader
        title={user.name}
        description={`${user.email} · ${user.title ?? t(`role.${user.role}` as TranslationKey)}`}
        actions={
          <>
            <RoleBadge role={user.role} />
            <UserStatusBadge status={user.status} />
            <Button variant="outline" disabled title={t("workforce.passwordResetDisabled")}>
              <Key className="h-4 w-4" /> {t("workforce.sendResetLink")}
            </Button>
            <Button variant="outline" disabled title={t("workforce.changeRoleDisabled")}>
              <ShieldCheck className="h-4 w-4" /> {t("workforce.changeRole")}
            </Button>
          </>
        }
      />

      {elevated ? (
        <Card className="border-2 border-destructive/50 bg-destructive/5">
          <CardContent className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center">
            <div className="flex items-start gap-3">
              <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-destructive/15 text-destructive ring-2 ring-destructive/30">
                <AlertTriangle className="h-4 w-4" />
              </span>
              <div>
                <p className="text-sm font-semibold text-destructive">
                  {t("workforce.elevatedWarning")}
                </p>
                <p className="text-xs text-muted-foreground">
                  {t("workforce.elevatedFallback")}
                </p>
              </div>
            </div>
            <div className="ml-auto flex flex-wrap gap-2">
              <Button asChild variant="outline" size="sm" className="border-destructive/40 text-destructive hover:bg-destructive/10">
                <Link href={routes.auditLogs}>
                  <ScrollText className="h-3.5 w-3.5" /> {t("workforce.reviewAuditTrail")}
                </Link>
              </Button>
            </div>
          </CardContent>
        </Card>
      ) : null}

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
        <div className="space-y-4">
          <Card>
            <CardContent className="flex flex-col items-center gap-3 p-6 text-center">
              <Avatar className="h-16 w-16">
                <AvatarFallback className="bg-primary/15 text-lg text-primary">
                  {initials(user.name)}
                </AvatarFallback>
              </Avatar>
              <div>
                <p className="text-base font-semibold">{user.name}</p>
                <p className="text-xs text-muted-foreground">{user.email}</p>
              </div>
              <div className="flex flex-wrap items-center justify-center gap-1.5">
                <RoleBadge role={user.role} />
                <RiskBadge role={user.role} />
                <UserStatusBadge status={user.status} />
              </div>
              {user.shiftStatus ? (
                <div
                  className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[10px] uppercase tracking-widest ${SHIFT_TONE[user.shiftStatus]}`}
                >
                  <Clock className="h-3 w-3" />
                  {t("workforce.shiftStatus")}: {t(SHIFT_LABEL_KEY[user.shiftStatus])}
                </div>
              ) : null}
              <div className="mt-3 w-full space-y-2 text-left text-sm">
                <Row
                  label={t("workforce.departmentAssignment")}
                  value={<DepartmentChip department={user.department} />}
                />
                <Row
                  label={t("workforce.titleAssignment")}
                  value={user.title ?? "—"}
                />
                <Row label={t("workforce.joined")} value={formatDate(user.createdAt)} />
                <Row
                  label={t("workforce.lastLogin")}
                  value={user.lastLoginAt ? formatRelative(user.lastLoginAt) : "—"}
                />
                <Row
                  label={t("workforce.mfa")}
                  value={
                    user.mfaEnabled ? (
                      <span className="inline-flex items-center gap-1 text-success">
                        <ShieldCheck className="h-3 w-3" />
                        {t("common.on")}
                      </span>
                    ) : (
                      <span className="text-warning">{t("common.off")}</span>
                    )
                  }
                />
                <Row
                  label={t("workforce.languagePreference")}
                  value={<LanguageChip locale={user.languagePreference} />}
                />
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2 text-base">
                <Sparkles className="h-4 w-4 text-muted-foreground" />
                {t("workforce.permissionSummary")}
              </CardTitle>
              <CardDescription>
                {t("workforce.accessPreviewDesc")}
              </CardDescription>
            </CardHeader>
            <CardContent className="grid grid-cols-2 gap-2 text-xs">
              <Stat label={t("workforce.accessibleModules")} value={`${summary.modules.length}`} />
              <Stat label={t("workforce.grantedCapabilities")} value={`${summary.totalReadable}`} />
              <Stat label={t("workforce.manageableActions")} value={`${summary.totalManageable}`} />
              <Stat
                label={t("workforce.riskTier")}
                value={profile?.risk ?? "—"}
                tone={profile?.risk === "elevated" ? "destructive" : profile?.risk === "clinical" ? "warning" : "muted"}
              />
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2 text-base">
                <UsersIcon className="h-4 w-4 text-muted-foreground" />
                {t("workforce.adjustRoleLanguage")}
              </CardTitle>
              <CardDescription>
                {t("workforce.adjustRoleLanguageDesc")}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              <div className="space-y-1">
                <label className="text-[10px] uppercase tracking-widest text-muted-foreground">
                  {t("workforce.filterRole")}
                </label>
                <Select
                  value={previewRole}
                  onValueChange={(value) => setPreviewRole(value as Role)}
                  disabled={!canChangeRole}
                >
                  <SelectTrigger className="h-9">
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
              </div>
              {!canChangeRole ? (
                <p className="text-[11px] text-muted-foreground">{t("workforce.roleNotManageable")}</p>
              ) : null}
              <div className="space-y-1">
                <label className="text-[10px] uppercase tracking-widest text-muted-foreground">
                  {t("workforce.languagePreference")}
                </label>
                <Select
                  value={previewLanguage}
                  onValueChange={(value) =>
                    setPreviewLanguage(value === "unset" ? "unset" : (value as Locale))
                  }
                >
                  <SelectTrigger className="h-9">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="unset">
                      <span className="inline-flex items-center gap-1.5">
                        <Globe className="h-3 w-3" /> {t("workforce.browserDefault")}
                      </span>
                    </SelectItem>
                    {LOCALES.map((locale) => (
                      <SelectItem key={locale} value={locale}>
                        {LOCALE_LABELS[locale]}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <p className="rounded-md border border-dashed border-border bg-surface px-2 py-1.5 text-[11px] text-muted-foreground">
                {previewLanguage !== "unset"
                  ? t("workforce.languagePreviewOnly")
                  : t("workforce.auditHint")}
              </p>
              <Button
                type="button"
                size="sm"
                disabled={!canChangeRole || !roleChanged || updateUser.isPending}
                loading={updateUser.isPending}
                onClick={saveRole}
              >
                <ShieldCheck className="h-4 w-4" /> {t("workforce.saveRole")}
              </Button>
            </CardContent>
          </Card>

          {canReviewSignIns ? <LoginFailuresCard userId={userId} /> : null}

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2 text-base">
                <Building2 className="h-4 w-4 text-muted-foreground" />
                {t("workforce.primaryWorkspace")}
              </CardTitle>
              <CardDescription>{t("workforce.primaryWorkspaceDesc")}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              <Button asChild variant="outline" size="sm" className="w-full justify-between">
                <Link href={landing}>
                  <span>{landing}</span>
                  <span className="text-[10px] text-muted-foreground">{t("common.open")}</span>
                </Link>
              </Button>
              <p className="text-[11px] text-muted-foreground">
                {t("workforce.accessPreviewDesc")}
              </p>
            </CardContent>
          </Card>
        </div>

        <AccessPreview role={previewRole} />
      </div>
    </>
  );
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-2 border-b border-border/50 py-1.5 last:border-b-0">
      <span className="text-[10px] uppercase tracking-widest text-muted-foreground">
        {label}
      </span>
      <span className="text-right text-sm">{value}</span>
    </div>
  );
}

function Stat({
  label,
  value,
  tone,
}: {
  label: string;
  value: string;
  tone?: "destructive" | "warning" | "muted";
}) {
  return (
    <div
      className={`rounded-md border px-3 py-2 ${
        tone === "destructive"
          ? "border-destructive/40 bg-destructive/5 text-destructive"
          : tone === "warning"
            ? "border-warning/40 bg-warning/5 text-warning"
            : "border-border bg-surface"
      }`}
    >
      <p className="text-[10px] uppercase tracking-widest text-muted-foreground">{label}</p>
      <p className="font-mono text-base font-semibold tabular-nums">{value}</p>
    </div>
  );
}
