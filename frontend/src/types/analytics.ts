import { type ID, type ISODateString } from "./common";

export type AnalyticsTimePreset = "today" | "7d" | "30d" | "custom";
export type AnalyticsPriority = "info" | "warning" | "critical";
export type AnalyticsTrend = "up" | "down" | "flat";
export type AnalyticsChartType = "line" | "bar" | "stacked_bar";
export type AnalyticsUnit = "count" | "minutes" | "currency" | "percent";

export interface AnalyticsRange {
  preset: AnalyticsTimePreset;
  startAt: ISODateString;
  endAt: ISODateString;
  previousStartAt: ISODateString;
  previousEndAt: ISODateString;
  departmentId?: ID;
}

export interface AnalyticsDepartment {
  id: ID;
  code: string;
  name: string;
}

export interface AnalyticsKpi {
  key: string;
  labelKey: string;
  value: number;
  unit: AnalyticsUnit;
  precision: number;
  trend: AnalyticsTrend;
  deltaValue: number;
  deltaPercent?: number;
  priority: AnalyticsPriority;
  sourceModule: string;
  href?: string;
}

export interface AnalyticsSeriesPoint {
  bucket: string;
  label: string;
  value: number;
  secondaryValue?: number;
  stacks: Record<string, number>;
}

export interface AnalyticsSeries {
  key: string;
  labelKey: string;
  chartType: AnalyticsChartType;
  unit: AnalyticsUnit;
  sourceModule: string;
  href?: string;
  points: AnalyticsSeriesPoint[];
}

export interface AnalyticsQueueItem {
  key: string;
  labelKey: string;
  value: number;
  unit: AnalyticsUnit;
  priority: AnalyticsPriority;
  sourceModule: string;
  href?: string;
  descriptionKey?: string;
}

export interface AnalyticsHeatmapPoint {
  day: number;
  hour: number;
  value: number;
}

export interface AnalyticsHeatmap {
  key: string;
  labelKey: string;
  sourceModule: string;
  points: AnalyticsHeatmapPoint[];
}

export interface AnalyticsCommandCenter {
  generatedAt: ISODateString;
  range: AnalyticsRange;
  availableModules: string[];
  kpis: AnalyticsKpi[];
  series: AnalyticsSeries[];
  bottlenecks: AnalyticsQueueItem[];
  queues: AnalyticsQueueItem[];
  heatmaps: AnalyticsHeatmap[];
  departments: AnalyticsDepartment[];
}

export interface AnalyticsCommandCenterParams {
  preset?: AnalyticsTimePreset;
  startDate?: string;
  endDate?: string;
  departmentId?: ID;
}

