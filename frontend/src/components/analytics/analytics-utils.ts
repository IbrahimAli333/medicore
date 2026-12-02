import { en, type TranslationKey } from "@/i18n";
import { type AnalyticsPriority, type AnalyticsUnit } from "@/types/analytics";

export const PRIORITY_VARIANTS: Record<AnalyticsPriority, "muted" | "warning" | "destructive"> = {
  info: "muted",
  warning: "warning",
  critical: "destructive",
};

export const STACK_LABEL_KEYS: Record<string, TranslationKey> = {
  scheduled: "analytics.legend.scheduled",
  checked_in: "analytics.legend.checkedIn",
  triaged: "analytics.legend.triaged",
  with_provider: "analytics.legend.withProvider",
  ready_for_discharge: "analytics.legend.readyForDischarge",
  active: "analytics.legend.active",
  completed: "analytics.legend.completed",
  cancelled: "analytics.legend.cancelled",
  no_show: "analytics.legend.noShow",
  requested: "analytics.legend.requested",
  collected: "analytics.legend.collected",
  in_lab: "analytics.legend.inLab",
  processing: "analytics.legend.processing",
  result_pending: "analytics.legend.resultPending",
  resulted: "analytics.legend.resulted",
  ordered: "analytics.legend.ordered",
  in_progress: "analytics.legend.inProgress",
  verified: "analytics.legend.verified",
  dispensing: "analytics.legend.dispensing",
  dispensed: "analytics.legend.dispensed",
  administered: "analytics.legend.administered",
  warnings: "analytics.legend.warnings",
  approved: "analytics.legend.approved",
  denied: "analytics.legend.denied",
  pending: "analytics.legend.pending",
  info: "notifications.priority.info",
  warning: "notifications.priority.warning",
  critical: "notifications.priority.critical",
  event_info: "analytics.legend.eventInfo",
  event_warning: "analytics.legend.eventWarning",
  event_critical: "analytics.legend.eventCritical",
};

export function translateDynamic(
  t: (key: TranslationKey, values?: Record<string, string | number>) => string,
  key: string | undefined,
  fallback?: string,
): string {
  if (key && Object.prototype.hasOwnProperty.call(en, key)) {
    return t(key as TranslationKey);
  }
  return fallback ?? key ?? "";
}

export function stackLabel(
  t: (key: TranslationKey, values?: Record<string, string | number>) => string,
  value: string,
): string {
  const key = STACK_LABEL_KEYS[value];
  if (key) return t(key);
  return value.replaceAll("_", " ");
}

export function formatAnalyticsValue(
  formatNumber: (value: number, options?: Intl.NumberFormatOptions) => string,
  value: number,
  unit: AnalyticsUnit,
  precision = 0,
): string {
  if (unit === "currency") {
    return formatNumber(value, { style: "currency", currency: "USD", maximumFractionDigits: 0 });
  }
  if (unit === "percent") {
    return `${formatNumber(value, { maximumFractionDigits: precision })}%`;
  }
  if (unit === "minutes") {
    return `${formatNumber(value, { maximumFractionDigits: precision })}m`;
  }
  return formatNumber(value, { maximumFractionDigits: precision });
}

export function moduleDisplay(module: string): string {
  if (module === "radiology") return "Radiology";
  return module.replaceAll("_", " ").replace(/\b\w/g, (char) => char.toUpperCase());
}

