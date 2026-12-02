"use client";

import { Archive, Bell, CheckCheck, Inbox, MailOpen, X } from "lucide-react";

import { ActivityEventFeed } from "@/components/notifications/activity-event-feed";
import { NotificationPriorityBadge } from "@/components/notifications/notification-badges";
import { NotificationEntityText } from "@/components/notifications/notification-entity-text";
import {
  localized,
  moduleLabel,
} from "@/components/notifications/notification-utils";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useI18n } from "@/i18n";
import {
  useArchiveNotification,
  useBulkMarkNotificationsRead,
  useDismissNotification,
  useMarkNotificationRead,
  useMarkNotificationUnread,
  useNotifications,
  useUnreadNotificationCount,
} from "@/lib/hooks/use-notifications";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { cn } from "@/lib/utils/cn";
import { formatRelative } from "@/lib/utils/format";
import {
  type NotificationItem,
  type NotificationListParams,
  type NotificationPriority,
} from "@/types/notifications";

const MODULE_OPTIONS = [
  "patients",
  "appointments",
  "visits",
  "laboratory",
  "imaging",
  "pharmacy",
  "inventory",
  "insurance",
  "billing",
  "staff",
];

export default function NotificationsPage() {
  const { t, locale } = useI18n();
  const [filters, setFilters, resetFilters] = useUrlState({
    search: "",
    priority: "all",
    module: "all",
    read: "all",
  });
  const priority = isPriority(filters.priority) ? filters.priority : undefined;
  const params: NotificationListParams = {
    pageSize: 50,
    priority,
    sourceModule: filters.module === "all" ? undefined : filters.module,
    read: filters.read === "all" ? undefined : filters.read === "read",
  };
  const notifications = useNotifications(params);
  const unread = useUnreadNotificationCount();
  const markRead = useMarkNotificationRead();
  const markUnread = useMarkNotificationUnread();
  const dismiss = useDismissNotification();
  const archive = useArchiveNotification();
  const bulkRead = useBulkMarkNotificationsRead();
  const items = (notifications.data ?? []).filter((item) => {
    if (!filters.search) return true;
    const search = filters.search.toLowerCase();
    return (
      localized(item.titleI18n, item.title, locale).toLowerCase().includes(search) ||
      localized(item.messageI18n, item.message, locale).toLowerCase().includes(search) ||
      (item.sourceModule ?? "").toLowerCase().includes(search)
    );
  });

  return (
    <>
      <PageHeader
        title={t("notifications.workspaceTitle")}
        description={t("notifications.workspaceDesc")}
        actions={
          <Button
            disabled={(unread.data?.unread ?? 0) === 0 || bulkRead.isPending}
            onClick={() => bulkRead.mutate({})}
          >
            <CheckCheck className="h-4 w-4" />
            {t("notifications.markAllRead")}
          </Button>
        }
      />

      <section className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <Stat label={t("notifications.unread")} value={String(unread.data?.unread ?? 0)} />
        <Stat label={t("common.critical")} value={String(unread.data?.critical ?? 0)} critical={(unread.data?.critical ?? 0) > 0} />
        <Stat label={t("notifications.deliveryReady")} value="5" />
      </section>

      <FilterBar
        sticky
        search={filters.search}
        onSearchChange={(value) => setFilters({ search: value })}
        searchPlaceholder={t("notifications.search")}
        filters={[
          {
            id: "priority",
            label: t("common.priority"),
            options: [
              { value: "info", label: t("notifications.priority.info") },
              { value: "warning", label: t("notifications.priority.warning") },
              { value: "critical", label: t("notifications.priority.critical") },
            ],
          },
          {
            id: "module",
            label: t("notifications.module"),
            options: MODULE_OPTIONS.map((value) => ({
              value,
              label: moduleLabel(value, t),
            })),
          },
          {
            id: "read",
            label: t("notifications.state"),
            options: [
              { value: "unread", label: t("notifications.unread") },
              { value: "read", label: t("notifications.read") },
            ],
          },
        ]}
        values={{
          priority: filters.priority,
          module: filters.module,
          read: filters.read,
        }}
        onChange={(id, value) => setFilters({ [id]: value } as Partial<typeof filters>)}
        onReset={resetFilters}
      />

      <section className="grid grid-cols-1 gap-4 xl:grid-cols-5">
        <Card className="xl:col-span-3">
          <CardHeader>
            <CardTitle>{t("notifications.inbox")}</CardTitle>
          </CardHeader>
          <CardContent>
            {notifications.isLoading ? (
              <div className="space-y-2">
                {Array.from({ length: 8 }).map((_, index) => (
                  <Skeleton key={index} className="h-20" />
                ))}
              </div>
            ) : notifications.isError ? (
              <ErrorState
                description={t("notifications.loadError")}
                onRetry={() => notifications.refetch()}
              />
            ) : items.length > 0 ? (
              <ul className="space-y-2">
                {items.map((item) => (
                  <NotificationListRow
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
                    markReadLabel={t("notifications.markRead")}
                    markUnreadLabel={t("notifications.markUnread")}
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
          </CardContent>
        </Card>

        <div className="xl:col-span-2">
          <ActivityEventFeed
            params={{
              pageSize: 20,
              sourceModule: filters.module === "all" ? undefined : filters.module,
              priority,
            }}
            title={t("notifications.activityFeed")}
          />
        </div>
      </section>
    </>
  );
}

function isPriority(value: string): value is NotificationPriority {
  return value === "info" || value === "warning" || value === "critical";
}

function Stat({
  label,
  value,
  critical,
}: {
  label: string;
  value: string;
  critical?: boolean;
}) {
  return (
    <Card className={cn(critical && "border-destructive bg-destructive/10")}>
      <CardContent className="flex items-center justify-between p-4">
        <div>
          <p className="text-xs uppercase text-muted-foreground">{label}</p>
          <p className="mt-1 text-2xl font-semibold tabular-nums">{value}</p>
        </div>
        <Bell className={cn("h-5 w-5 text-muted-foreground", critical && "text-destructive")} />
      </CardContent>
    </Card>
  );
}

function NotificationListRow({
  item,
  title,
  message,
  onRead,
  onDismiss,
  onArchive,
  unreadLabel,
  markReadLabel,
  markUnreadLabel,
}: {
  item: NotificationItem;
  title: string;
  message: string;
  onRead: () => void;
  onDismiss: () => void;
  onArchive: () => void;
  unreadLabel: string;
  markReadLabel: string;
  markUnreadLabel: string;
}) {
  const { t } = useI18n();
  return (
    <li
      className={cn(
        "rounded-md border bg-surface p-3",
        item.priority === "critical"
          ? "border-destructive/70 bg-destructive/10 shadow-[0_0_0_1px_hsl(var(--destructive)/0.35)]"
          : "border-border",
      )}
    >
      <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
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
          <p className="text-sm font-semibold">{title}</p>
          <p className="text-xs text-muted-foreground">
            <NotificationEntityText
              text={message}
              sourceEntityType={item.sourceEntityType}
              sourceEntityId={item.sourceEntityId}
            />
          </p>
          <p className="text-[11px] text-muted-foreground">{formatRelative(item.createdAt)}</p>
        </div>
        <div className="flex shrink-0 items-center gap-1">
          <Button variant="outline" size="sm" onClick={onRead}>
            <MailOpen className="h-4 w-4" />
            {item.isRead ? markUnreadLabel : markReadLabel}
          </Button>
          <Button variant="ghost" size="icon" onClick={onArchive}>
            <Archive className="h-4 w-4" />
          </Button>
          <Button variant="ghost" size="icon" onClick={onDismiss}>
            <X className="h-4 w-4" />
          </Button>
        </div>
      </div>
    </li>
  );
}
