"use client";

import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { PageHeader } from "@/components/shared/page-header";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { ROLE_LABELS } from "@/lib/constants/roles";
import { useAuthStore } from "@/store/auth-store";

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-4 border-b border-border/60 py-2 text-sm last:border-b-0">
      <span className="text-muted-foreground">{label}</span>
      <span className="font-medium">{value}</span>
    </div>
  );
}

export default function AccountSettingsPage() {
  const { t } = useI18n();
  const user = useAuthStore((state) => state.user);
  const role = user?.role ?? user?.globalRole ?? null;

  return (
    <>
      <Breadcrumbs
        items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("pages.settings.breadcrumb") }]}
      />
      <PageHeader title={t("pages.settings.title")} description={t("pages.settings.description")} />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>{t("pages.settings.profileTitle")}</CardTitle>
            <CardDescription>{t("pages.settings.profileDescription")}</CardDescription>
          </CardHeader>
          <CardContent>
            <InfoRow label={t("pages.settings.displayName")} value={user?.name ?? "—"} />
            <InfoRow label={t("pages.settings.workEmail")} value={user?.email ?? "—"} />
            <InfoRow label={t("pages.settings.role")} value={role ? ROLE_LABELS[role] : "—"} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>{t("pages.settings.securityTitle")}</CardTitle>
            <CardDescription>{t("pages.settings.securityDescription")}</CardDescription>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-muted-foreground">{t("pages.settings.securityNote")}</p>
          </CardContent>
        </Card>
      </div>
    </>
  );
}
