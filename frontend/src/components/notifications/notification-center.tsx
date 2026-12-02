"use client";

import { Archive, Bell, CheckCheck, Inbox, MailOpen, X } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { NotificationPriorityBadge } from "@/components/notifications/notification-badges";
import { NotificationEntityText } from "@/components/notifications/notification-entity-text";
import {
  localized,
  moduleLabel,
} from "@/components/notifications/notification-utils";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetBody,
  SheetContent,
  SheetFooter,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import {
  useArchiveNotification,
  useBulkMarkNotificationsRead,
  useDismissNotification,
  useMarkNotificationRead,
  useMarkNotificationUnread,
  useNotificationEventStream,
  useNotifications,
  useUnreadNotificationCount,
} from "@/lib/hooks/use-notifications";
import { cn } from "@/lib/utils/cn";
import { formatRelative } from "@/lib/utils/format";
import { type NotificationItem } from "@/types/notifications";

export function NotificationCenter() {
  const [open, setOpen] = useState(false);
  const { t, locale } = useI18n();
  useNotificationEventStream();
  const unread = useUnreadNotificationCount();
  const notifications = useNotifications({ pageSize: 12 });
  const markRead = useMarkNotificationRead();
  const markUnread = useMarkNotificationUnread();
  const dismiss = useDismissNotification();
  const archive = useArchiveNotification();
  const bulkRead = useBulkMarkNotificationsRead();
  const unreadCount = unread.data?.unread ?? 0;
  const criticalCount = unread.data?.critical ?? 0;

  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          aria-label={t("notifications.aria")}
          className={cn(criticalCount > 0 && "text-destructive ring-2 ring-destructive/40")}
        >
          <span className="relative">
            <Bell className="h-5 w-5" />
            {unreadCount > 0 ? (
              <span className="absolute -right-2 -top-2 min-w-4 rounded-full bg-destructive px-1 text-center text-[10px] font-semibold leading-4 text-destructive-foreground">
                {unreadCount > 99 ? "99+" : unreadCount}
              </span>
            ) : null}
          </span>
        </Button>
      </SheetTrigger>
      <SheetContent className="sm:max-w-xl">
        <SheetHeader>
          <SheetTitle>{t("notifications.title")}</SheetTitle>
        </SheetHeader>
        <SheetBody className="space-y-3">
          <div className="flex items-center justify-between gap-2 rounded-md border border-border bg-surface px-3 py-2">
            <div>
              <p className="text-sm font-medium">{t("notifications.unread")}</p>
              <p className="text-xs text-muted-foreground">
                {criticalCount > 0
                  ? t("notifications.criticalCount", { count: criticalCount })
                  : t("notifications.noCritical")}
              </p>
            </div>
            <Button
              variant="outline"
              size="sm"
              disabled={unreadCount === 0 || bulkRead.isPending}
              onClick={() => bulkRead.mutate({})}
            >
              <CheckCheck className="h-4 w-4" />
              {t("notifications.markAllRead")}
            </Button>
          </div>

          {notifications.isLoading ? (
            <div className="space-y-2">
              {Array.from({ length: 5 }).map((_, index) => (
                <Skeleton key={index} className="h-24" />
              ))}
            </div>
          ) : notifications.isError ? (
            <ErrorState
              description={t("notifications.loadError")}
              onRetry={() => notifications.refetch()}
            />
          ) : notifications.data && notifications.data.length > 0 ? (
            <ul className="space-y-2">
              {notifications.data.map((item) => (
                <NotificationRow
                  key={item.id}
                  item={item}
                  title={localized(item.titleI18n, item.title, locale)}
                  message={localized(item.messageI18n, item.message, locale)}
                  onRead={() =>
                    item.isRead
                      ? markUnread.mutate(item.id)
                      : markRead.mutate(item.id)
                  }
                  onDismiss={() => dismiss.mutate(item.id)}
                  onArchive={() => archive.mutate(item.id)}
                  unreadLabel={t("notifications.unread")}
                />
              ))}
            </ul>
          ) : (
            <EmptyState
              icon={Inbox}
              title={t("notifications.empty")}
              description={t("notifications.emptyDesc")}
            />
          )}
        </SheetBody>
        <SheetFooter>
          <Button variant="outline" asChild onClick={() => setOpen(false)}>
            <Link href={routes.notifications}>
              <Inbox className="h-4 w-4" />
              {t("notifications.openWorkspace")}
            </Link>
          </Button>
        </SheetFooter>
      </SheetContent>
    </Sheet>
  );
}

function NotificationRow({
  item,
  title,
  message,
  onRead,
  onDismiss,
  onArchive,
  unreadLabel,
}: {
  item: NotificationItem;
  title: string;
  message: string;
  onRead: () => void;
  onDismiss: () => void;
  onArchive: () => void;
  unreadLabel: string;
}) {
  const { t } = useI18n();
  return (
    <li
      className={cn(
        "rounded-md border bg-surface p-3",
        item.priority === "critical"
          ? "border-destructive/70 bg-destructive/10 shadow-[0_0_0_1px_hsl(var(--destructive)/0.35)]"
          : "border-border",
        !item.isRead && "ring-1 ring-primary/30",
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <NotificationPriorityBadge priority={item.priority} />
            <span className="text-[10px] uppercase text-muted-foreground">
              {moduleLabel(item.sourceModule, t)}
            </span>
            {!item.isRead ? (
              <span className="rounded-full bg-primary/15 px-2 py-0.5 text-[10px] font-medium text-primary">
                {unreadLabel}
              </span>
            ) : null}
          </div>
          <p className="text-sm font-semibold leading-snug">{title}</p>
          <p className="line-clamp-2 text-xs text-muted-foreground">
            <NotificationEntityText
              text={message}
              sourceEntityType={item.sourceEntityType}
              sourceEntityId={item.sourceEntityId}
            />
          </p>
          <p className="text-[11px] text-muted-foreground">
            {formatRelative(item.createdAt)}
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-1">
          <Button variant="ghost" size="icon" className="h-8 w-8" onClick={onRead}>
            <MailOpen className="h-4 w-4" />
          </Button>
          <Button variant="ghost" size="icon" className="h-8 w-8" onClick={onArchive}>
            <Archive className="h-4 w-4" />
          </Button>
          <Button variant="ghost" size="icon" className="h-8 w-8" onClick={onDismiss}>
            <X className="h-4 w-4" />
          </Button>
        </div>
      </div>
    </li>
  );
}
