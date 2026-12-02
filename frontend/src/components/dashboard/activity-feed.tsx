"use client";

import { Activity, FileText, ShieldCheck, UserPlus, Wallet } from "lucide-react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/utils/cn";
import { formatRelative } from "@/lib/utils/format";

type ActivityKind = "patient" | "insurance" | "audit" | "admin" | "note";

const KIND_META: Record<
  ActivityKind,
  { icon: React.ElementType; tone: string }
> = {
  patient: { icon: UserPlus, tone: "text-primary bg-primary/10" },
  insurance: { icon: Wallet, tone: "text-warning bg-warning/10" },
  audit: { icon: ShieldCheck, tone: "text-success bg-success/10" },
  admin: { icon: Activity, tone: "text-foreground bg-muted" },
  note: { icon: FileText, tone: "text-muted-foreground bg-muted" },
};

export interface ActivityItem {
  id: string;
  kind: ActivityKind;
  actor: string;
  description: string;
  at: string;
}

export function ActivityFeed({ items }: { items: ActivityItem[] }) {
  const { t } = useI18n();

  return (
    <Card className="h-full">
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
        <CardTitle>{t("dashboard.recentActivity")}</CardTitle>
        <span className="text-xs text-muted-foreground">{t("common.last24h")}</span>
      </CardHeader>
      <CardContent className="px-2">
        <ul className="flex flex-col">
          {items.map((item) => {
            const { icon: Icon, tone } = KIND_META[item.kind];
            return (
              <li
                key={item.id}
                className="flex gap-3 rounded-md px-3 py-2.5 transition-colors hover:bg-accent/50"
              >
                <div
                  className={cn(
                    "mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full",
                    tone,
                  )}
                >
                  <Icon className="h-3.5 w-3.5" />
                </div>
                <div className="min-w-0 flex-1">
                  <p className="text-sm leading-snug">
                    <span className="font-medium">{item.actor}</span>{" "}
                    <span className="text-muted-foreground">
                      {item.description}
                    </span>
                  </p>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    {formatRelative(item.at)}
                  </p>
                </div>
              </li>
            );
          })}
        </ul>
      </CardContent>
    </Card>
  );
}
