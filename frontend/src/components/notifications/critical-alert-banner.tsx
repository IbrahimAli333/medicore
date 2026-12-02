"use client";

import { AlertTriangle, CheckCheck, Siren } from "lucide-react";
import Link from "next/link";

import { NotificationPriorityBadge } from "@/components/notifications/notification-badges";
import { localized } from "@/components/notifications/notification-utils";
import { Button } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import {
  useBulkMarkNotificationsRead,
  useCriticalNotifications,
} from "@/lib/hooks/use-notifications";

export function CriticalAlertBanner() {
  const { t, locale } = useI18n();
  const critical = useCriticalNotifications(4);
  const bulkRead = useBulkMarkNotificationsRead();
  const items = critical.data ?? [];

  if (critical.isLoading || critical.isError || items.length === 0) {
    return null;
  }

  return (
    <section
      role="alert"
      aria-live="assertive"
      className="rounded-md border-2 border-destructive bg-destructive/15 px-4 py-3 text-destructive shadow-[0_0_0_2px_hsl(var(--destructive)/0.2)]"
    >
      <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
        <div className="flex min-w-0 gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-destructive text-destructive-foreground">
            <Siren className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <p className="text-sm font-bold uppercase">
                {t("notifications.criticalBannerTitle")}
              </p>
              <NotificationPriorityBadge priority="critical" />
            </div>
            <ul className="mt-2 space-y-1">
              {items.map((item) => (
                <li key={item.id} className="flex gap-2 text-sm text-foreground">
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-destructive" />
                  <span className="font-medium">
                    {localized(item.titleI18n, item.title, locale)}
                  </span>
                  <span className="text-muted-foreground">
                    {localized(item.messageI18n, item.message, locale)}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </div>
        <div className="flex shrink-0 gap-2">
          <Button
            variant="outline"
            size="sm"
            className="border-destructive/50"
            disabled={bulkRead.isPending}
            onClick={() =>
              bulkRead.mutate({
                notificationIds: items.map((item) => item.id),
              })
            }
          >
            <CheckCheck className="h-4 w-4" />
            {t("notifications.acknowledgeVisible")}
          </Button>
          <Button variant="destructive" size="sm" asChild>
            <Link href={routes.notifications}>
              {t("notifications.reviewCritical")}
            </Link>
          </Button>
        </div>
      </div>
    </section>
  );
}

