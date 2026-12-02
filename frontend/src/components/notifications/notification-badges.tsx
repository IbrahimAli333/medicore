import { AlertTriangle, Info, Siren } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/utils/cn";
import { type NotificationPriority } from "@/types/notifications";

const PRIORITY_META = {
  info: { icon: Info, variant: "muted" as const, key: "notifications.priority.info" as const },
  warning: { icon: AlertTriangle, variant: "warning" as const, key: "notifications.priority.warning" as const },
  critical: { icon: Siren, variant: "destructive" as const, key: "notifications.priority.critical" as const },
};

export function NotificationPriorityBadge({
  priority,
  className,
}: {
  priority: NotificationPriority;
  className?: string;
}) {
  const { t } = useI18n();
  const meta = PRIORITY_META[priority];
  const Icon = meta.icon;
  return (
    <Badge
      variant={meta.variant}
      className={cn(priority === "critical" && "ring-2 ring-destructive/40", className)}
    >
      <Icon className="h-3 w-3" />
      {t(meta.key)}
    </Badge>
  );
}

