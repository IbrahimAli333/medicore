"use client";

import Link from "next/link";

import { Button } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";

export default function NotFound() {
  const { t } = useI18n();

  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 px-6 text-center">
      <p className="font-mono text-sm text-muted-foreground">404</p>
      <h1 className="text-2xl font-semibold tracking-tight">{t("app.notFound.title")}</h1>
      <p className="max-w-md text-sm text-muted-foreground">{t("app.notFound.description")}</p>
      <Button asChild className="mt-2">
        <Link href={routes.dashboard}>{t("app.notFound.back")}</Link>
      </Button>
    </div>
  );
}
