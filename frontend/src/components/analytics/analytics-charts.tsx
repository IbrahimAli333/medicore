"use client";

import Link from "next/link";

import {
  stackLabel,
  translateDynamic,
} from "@/components/analytics/analytics-utils";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/utils/cn";
import {
  type AnalyticsHeatmap,
  type AnalyticsSeries,
} from "@/types/analytics";

const STACK_COLORS = [
  "bg-primary",
  "bg-success",
  "bg-warning",
  "bg-destructive",
  "bg-info",
  "bg-muted-foreground",
  "bg-accent-foreground",
];

export function AnalyticsChartCard({ series }: { series: AnalyticsSeries }) {
  const { t, formatNumber } = useI18n();
  const title = translateDynamic(t, series.labelKey, series.key);
  const content =
    series.chartType === "stacked_bar" ? (
      <StackedBars series={series} />
    ) : series.chartType === "bar" ? (
      <BarChart series={series} />
    ) : (
      <LineChart series={series} />
    );

  return (
    <Card className="h-full">
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
        <CardTitle className="text-sm">{title}</CardTitle>
        {series.href ? (
          <Link href={series.href} className="text-xs font-medium text-primary hover:underline">
            {t("common.open")}
          </Link>
        ) : null}
      </CardHeader>
      <CardContent className="space-y-3">
        {content}
        {series.chartType === "stacked_bar" ? <Legend series={series} /> : null}
        <div className="flex justify-between text-[11px] text-muted-foreground">
          <span>{series.points[0]?.label ?? ""}</span>
          <span>
            {formatNumber(
              series.points.reduce((total, point) => total + point.value, 0),
              { maximumFractionDigits: series.unit === "currency" ? 0 : 1 },
            )}
          </span>
          <span>{series.points.at(-1)?.label ?? ""}</span>
        </div>
      </CardContent>
    </Card>
  );
}

export function AnalyticsHeatmapCard({ heatmap }: { heatmap: AnalyticsHeatmap }) {
  const { t, formatNumber } = useI18n();
  const max = Math.max(...heatmap.points.map((point) => point.value), 1);
  const byCell = new Map(heatmap.points.map((point) => [`${point.day}:${point.hour}`, point.value]));
  const days = [
    t("analytics.day.mon"),
    t("analytics.day.tue"),
    t("analytics.day.wed"),
    t("analytics.day.thu"),
    t("analytics.day.fri"),
    t("analytics.day.sat"),
    t("analytics.day.sun"),
  ];
  const hours = [0, 4, 8, 12, 16, 20];

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="text-sm">{translateDynamic(t, heatmap.labelKey, heatmap.key)}</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-[2.5rem_repeat(6,minmax(0,1fr))] gap-1">
          <span />
          {hours.map((hour) => (
            <span key={hour} className="text-center text-[10px] text-muted-foreground">
              {String(hour).padStart(2, "0")}
            </span>
          ))}
          {days.map((day, dayIndex) => (
            <div key={day} className="contents">
              <span className="self-center text-[10px] text-muted-foreground">{day}</span>
              {hours.map((hour) => {
                const windowValue = [0, 1, 2, 3].reduce((sum, offset) => sum + (byCell.get(`${dayIndex}:${hour + offset}`) ?? 0), 0);
                const intensity = Math.min(windowValue / max, 1);
                return (
                  <div
                    key={`${day}-${hour}`}
                    className="h-8 rounded border border-border bg-primary/10"
                    title={`${day} ${hour}:00 · ${formatNumber(windowValue)}`}
                    style={{ opacity: 0.25 + intensity * 0.75 }}
                  />
                );
              })}
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

function LineChart({ series }: { series: AnalyticsSeries }) {
  const values = series.points.map((point) => point.value);
  const max = Math.max(...values, 1);
  const width = 360;
  const height = 128;
  const points = values.map((value, index) => {
    const x = values.length <= 1 ? 0 : (index / (values.length - 1)) * width;
    const y = height - (value / max) * (height - 12) - 6;
    return `${x},${y}`;
  });

  return (
    <div className="aspect-[3/1] w-full text-primary">
      <svg viewBox={`0 0 ${width} ${height}`} role="img" className="h-full w-full overflow-visible">
        <polyline points={points.join(" ")} fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
        <line x1="0" y1={height - 1} x2={width} y2={height - 1} className="stroke-border" strokeWidth="1" />
      </svg>
    </div>
  );
}

function BarChart({ series }: { series: AnalyticsSeries }) {
  const max = Math.max(...series.points.map((point) => point.value), 1);
  return (
    <div className="flex h-32 items-end gap-1">
      {series.points.map((point) => (
        <div key={point.bucket} className="flex min-w-0 flex-1 items-end">
          <div
            className="w-full rounded-t bg-primary/80"
            style={{ height: `${Math.max((point.value / max) * 100, point.value ? 6 : 0)}%` }}
            title={`${point.label}: ${point.value}`}
          />
        </div>
      ))}
    </div>
  );
}

function StackedBars({ series }: { series: AnalyticsSeries }) {
  const max = Math.max(...series.points.map((point) => point.value), 1);
  const stackNames = stackKeys(series);
  return (
    <div className="flex h-32 items-end gap-1">
      {series.points.map((point) => (
        <div key={point.bucket} className="flex min-w-0 flex-1 flex-col-reverse overflow-hidden rounded-t bg-muted">
          {stackNames.map((stack, index) => {
            const value = point.stacks[stack] ?? 0;
            return (
              <div
                key={stack}
                className={cn(STACK_COLORS[index % STACK_COLORS.length])}
                style={{ height: `${(value / max) * 100}%` }}
                title={`${point.label}: ${stack} ${value}`}
              />
            );
          })}
        </div>
      ))}
    </div>
  );
}

function Legend({ series }: { series: AnalyticsSeries }) {
  const { t } = useI18n();
  return (
    <div className="flex flex-wrap gap-2">
      {stackKeys(series).map((stack, index) => (
        <span key={stack} className="inline-flex items-center gap-1 text-[11px] text-muted-foreground">
          <span className={cn("h-2 w-2 rounded-full", STACK_COLORS[index % STACK_COLORS.length])} />
          {stackLabel(t, stack)}
        </span>
      ))}
    </div>
  );
}

function stackKeys(series: AnalyticsSeries) {
  return Array.from(new Set(series.points.flatMap((point) => Object.keys(point.stacks)))).sort();
}

