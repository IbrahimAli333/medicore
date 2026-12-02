"use client";

import { Clock3, TimerReset } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/utils/cn";
import { type EDTimerSummary } from "@/types/emergency";

function tone(minutes?: number, breached?: boolean) {
  if (breached) return "border-destructive/50 bg-destructive/10 text-destructive";
  if ((minutes ?? 0) >= 90) return "border-destructive/40 bg-destructive/10 text-destructive";
  if ((minutes ?? 0) >= 45) return "border-warning/40 bg-warning/10 text-warning";
  return "border-border bg-muted/30 text-foreground";
}

export function EDTimerWidget({ timer }: { timer?: EDTimerSummary }) {
  const { t } = useI18n();
  const breached = timer?.breachedThresholds ?? [];
  return (
    <div className="grid min-w-[12rem] grid-cols-2 gap-1 text-[11px] tabular-nums">
      <Badge variant="outline" className={cn("justify-start", tone(timer?.waitMinutes, breached.includes("critical_wait_time")))}>
        <Clock3 className="h-3 w-3" />
        {t("ed.timer.wait")} {timer?.waitMinutes ?? 0}m
      </Badge>
      <Badge variant="outline" className={cn("justify-start", tone(timer?.doorToProviderMinutes, breached.includes("provider_delay")))}>
        <TimerReset className="h-3 w-3" />
        {t("ed.timer.provider")} {timer?.doorToProviderMinutes ?? "-"}m
      </Badge>
      <Badge variant="outline" className="justify-start">
        {t("ed.timer.lab")} {timer?.doorToLabMinutes ?? "-"}m
      </Badge>
      <Badge variant="outline" className="justify-start">
        {t("ed.timer.imaging")} {timer?.doorToImagingMinutes ?? "-"}m
      </Badge>
    </div>
  );
}

