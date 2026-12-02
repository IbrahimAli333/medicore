"use client";

import {
  Lock,
  Server,
  ShieldCheck,
  Users,
} from "lucide-react";
import Link from "next/link";
import { type ElementType } from "react";

import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { PageHeader } from "@/components/shared/page-header";
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { routes } from "@/config/routes";
import { type TranslationKey, useI18n } from "@/i18n";

const CONTROL_PANELS = [
  {
    labelKey: "pages.admin.users",
    descriptionKey: "pages.admin.usersDesc",
    href: routes.users.list,
    icon: Users,
  },
  {
    labelKey: "pages.admin.roles",
    descriptionKey: "pages.admin.rolesDesc",
    href: routes.admin.roles,
    icon: ShieldCheck,
  },
  {
    labelKey: "pages.admin.settings",
    descriptionKey: "pages.admin.settingsDesc",
    href: routes.admin.settings,
    icon: Server,
  },
  {
    labelKey: "pages.admin.audit",
    descriptionKey: "pages.admin.auditDesc",
    href: routes.auditLogs,
    icon: Lock,
  },
] satisfies Array<{
  labelKey: TranslationKey;
  descriptionKey: TranslationKey;
  href: string;
  icon: ElementType;
}>;

export default function AdminPage() {
  const { t } = useI18n();

  return (
    <>
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("nav.admin") }]} />
      <PageHeader
        title={t("pages.admin.title")}
        description={t("pages.admin.description")}
      />

      <section className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {CONTROL_PANELS.map((c) => {
          const Icon = c.icon;
          return (
            <Link
              key={c.href}
              href={c.href}
              className="group block focus:outline-none"
            >
              <Card className="transition-colors group-hover:border-primary/40 group-focus-visible:border-primary">
                <CardHeader className="flex flex-row items-start gap-3 space-y-0">
                  <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                    <Icon className="h-5 w-5" />
                  </span>
                  <div className="space-y-1">
                    <CardTitle>{t(c.labelKey)}</CardTitle>
                    <CardDescription>{t(c.descriptionKey)}</CardDescription>
                  </div>
                </CardHeader>
              </Card>
            </Link>
          );
        })}
      </section>
    </>
  );
}
