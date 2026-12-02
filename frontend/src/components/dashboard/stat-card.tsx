import { ArrowDownRight, ArrowUpRight, type LucideIcon } from "lucide-react";

import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils/cn";

interface StatCardProps {
  label: string;
  value: string;
  delta?: { value: string; direction: "up" | "down" | "flat" };
  hint?: string;
  icon?: LucideIcon;
}

export function StatCard({ label, value, delta, hint, icon: Icon }: StatCardProps) {
  return (
    <Card className="min-w-0">
      <CardContent className="flex min-w-0 items-start justify-between gap-2 p-4 sm:gap-3 sm:p-5">
        <div className="min-w-0 space-y-1.5">
          <p className="break-words text-xs font-medium uppercase tracking-wider text-muted-foreground">
            {label}
          </p>
          <p className="text-2xl font-semibold tracking-tight tabular-nums">
            {value}
          </p>
          {delta ? (
            <p
              className={cn(
                "inline-flex items-center gap-1 text-xs font-medium",
                delta.direction === "up" && "text-success",
                delta.direction === "down" && "text-destructive",
                delta.direction === "flat" && "text-muted-foreground",
              )}
            >
              {delta.direction === "up" ? (
                <ArrowUpRight className="h-3.5 w-3.5" />
              ) : delta.direction === "down" ? (
                <ArrowDownRight className="h-3.5 w-3.5" />
              ) : null}
              {delta.value}
              {hint ? (
                <span className="text-muted-foreground">· {hint}</span>
              ) : null}
            </p>
          ) : hint ? (
            <p className="text-xs font-medium text-muted-foreground">{hint}</p>
          ) : null}
        </div>
        {Icon ? (
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-primary/10 text-primary">
            <Icon className="h-4 w-4" />
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
