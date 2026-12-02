"use client";

import {
  Activity,
  AlertTriangle,
  CalendarDays,
  FlaskConical,
  PackageOpen,
  Pill,
  ScanLine,
  ShieldCheck,
  Stethoscope,
  Wallet,
} from "lucide-react";

import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { NotificationPriorityBadge } from "@/components/notifications/notification-badges";
import { NotificationEntityText } from "@/components/notifications/notification-entity-text";
import {
  localized,
  moduleLabel,
} from "@/components/notifications/notification-utils";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useI18n } from "@/i18n";
import {
  useActivityEvents,
  usePatientActivityEvents,
} from "@/lib/hooks/use-notifications";
import { cn } from "@/lib/utils/cn";
import { formatDate, formatRelative } from "@/lib/utils/format";
import {
  type ActivityEvent,
  type ActivityEventListParams,
} from "@/types/notifications";

const MODULE_ICONS: Record<string, React.ElementType> = {
  patients: Stethoscope,
  appointments: CalendarDays,
  visits: Activity,
  laboratory: FlaskConical,
  imaging: ScanLine,
  pharmacy: Pill,
  inventory: PackageOpen,
  insurance: Wallet,
  billing: Wallet,
  staff: ShieldCheck,
};

interface ActivityEventFeedProps {
  patientId?: string;
  params?: ActivityEventListParams;
  title?: string;
  compact?: boolean;
}

export function ActivityEventFeed({
  patientId,
  params,
  title,
  compact,
}: ActivityEventFeedProps) {
  const { t, locale } = useI18n();
  const patientActivity = usePatientActivityEvents(patientId, params, { enabled: Boolean(patientId) });
  const moduleActivity = useActivityEvents(params, { enabled: !patientId });
  const activity = patientId ? patientActivity : moduleActivity;
  const events = activity.data ?? [];
  const grouped = groupByDay(events);

  return (
    <Card className="h-full">
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
        <CardTitle>{title ?? t("notifications.activityFeed")}</CardTitle>
        <span className="text-xs text-muted-foreground">
          {params?.sourceModule ? moduleLabel(params.sourceModule, t) : t("common.live")}
        </span>
      </CardHeader>
      <CardContent className={cn(compact ? "px-2" : "space-y-4")}>
        {activity.isLoading ? (
          <div className="space-y-2">
            {Array.from({ length: 5 }).map((_, index) => (
              <Skeleton key={index} className="h-16" />
            ))}
          </div>
        ) : activity.isError ? (
          <ErrorState
            description={t("notifications.activityLoadError")}
            onRetry={() => activity.refetch()}
          />
        ) : events.length === 0 ? (
          <EmptyState
            icon={Activity}
            title={t("notifications.activityEmpty")}
            description={t("notifications.activityEmptyDesc")}
          />
        ) : (
          <div className="space-y-4">
            {grouped.map((group) => (
              <section key={group.day} className="space-y-2">
                <p className="text-[10px] font-semibold uppercase text-muted-foreground">
                  {formatDate(group.day)}
                </p>
                <ul className="space-y-2">
                  {group.items.map((event) => (
                    <ActivityEventRow
                      key={event.id}
                      event={event}
                      title={localized(event.titleI18n, event.title, locale)}
                      description={localized(event.descriptionI18n, event.description, locale)}
                    />
                  ))}
                </ul>
              </section>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function ActivityEventRow({
  event,
  title,
  description,
}: {
  event: ActivityEvent;
  title: string;
  description: string;
}) {
  const { t } = useI18n();
  const Icon = MODULE_ICONS[event.sourceModule] ?? Activity;
  return (
    <li
      className={cn(
        "flex gap-3 rounded-md border border-border bg-surface px-3 py-2.5",
        event.priority === "critical" && "border-destructive/60 bg-destructive/10",
      )}
    >
      <div
        className={cn(
          "mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-muted text-muted-foreground",
          event.priority === "critical" && "bg-destructive text-destructive-foreground",
        )}
      >
        {event.priority === "critical" ? (
          <AlertTriangle className="h-4 w-4" />
        ) : (
          <Icon className="h-4 w-4" />
        )}
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <p className="text-sm font-medium leading-snug">{title}</p>
          {event.priority !== "info" ? (
            <NotificationPriorityBadge priority={event.priority} />
          ) : null}
        </div>
        <p className="mt-0.5 text-xs text-muted-foreground">
          <NotificationEntityText
            text={description}
            sourceEntityType={event.sourceEntityType}
            sourceEntityId={event.sourceEntityId}
          />
        </p>
        <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
          <span className="uppercase">{moduleLabel(event.sourceModule, t)}</span>
          <span>{formatRelative(event.createdAt)}</span>
        </div>
      </div>
    </li>
  );
}

function groupByDay(events: ActivityEvent[]) {
  const map = new Map<string, ActivityEvent[]>();
  for (const event of events) {
    const day = event.createdAt.slice(0, 10);
    map.set(day, [...(map.get(day) ?? []), event]);
  }
  return Array.from(map.entries()).map(([day, items]) => ({ day, items }));
}
