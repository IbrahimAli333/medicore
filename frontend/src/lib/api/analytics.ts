import {
  type AnalyticsCommandCenter,
  type AnalyticsCommandCenterParams,
  type AnalyticsChartType,
  type AnalyticsDepartment,
  type AnalyticsHeatmap,
  type AnalyticsHeatmapPoint,
  type AnalyticsKpi,
  type AnalyticsPriority,
  type AnalyticsQueueItem,
  type AnalyticsRange,
  type AnalyticsSeries,
  type AnalyticsSeriesPoint,
  type AnalyticsTrend,
  type AnalyticsUnit,
} from "@/types/analytics";

import { apiGet } from "./client";
import { endpoints } from "./endpoints";
import { type components } from "./generated";

type AnalyticsRangeDto = components["schemas"]["AnalyticsRangeRead"];
type AnalyticsDepartmentDto = components["schemas"]["AnalyticsDepartmentRead"];
type AnalyticsKpiDto = components["schemas"]["AnalyticsKpiRead"];
type AnalyticsSeriesPointDto = components["schemas"]["AnalyticsSeriesPointRead"];
type AnalyticsSeriesDto = components["schemas"]["AnalyticsSeriesRead"];
type AnalyticsQueueItemDto = components["schemas"]["AnalyticsQueueItemRead"];
type AnalyticsHeatmapPointDto = components["schemas"]["AnalyticsHeatmapPointRead"];
type AnalyticsHeatmapDto = components["schemas"]["AnalyticsHeatmapRead"];
type AnalyticsCommandCenterDto = components["schemas"]["AnalyticsCommandCenterRead"];

function compactParams(params: Record<string, unknown>) {
  return Object.fromEntries(
    Object.entries(params).filter(([, value]) => value !== undefined && value !== null && value !== "" && value !== "all"),
  );
}

function unit(value: string): AnalyticsUnit {
  if (value === "minutes" || value === "currency" || value === "percent") return value;
  return "count";
}

function trend(value: string): AnalyticsTrend {
  if (value === "up" || value === "down") return value;
  return "flat";
}

function priority(value: string): AnalyticsPriority {
  if (value === "warning" || value === "critical") return value;
  return "info";
}

function chartType(value: string): AnalyticsChartType {
  if (value === "bar" || value === "stacked_bar") return value;
  return "line";
}

function mapRange(dto: AnalyticsRangeDto): AnalyticsRange {
  return {
    preset: dto.preset,
    startAt: dto.start_at,
    endAt: dto.end_at,
    previousStartAt: dto.previous_start_at,
    previousEndAt: dto.previous_end_at,
    departmentId: dto.department_id ?? undefined,
  };
}

function mapDepartment(dto: AnalyticsDepartmentDto): AnalyticsDepartment {
  return { id: dto.id, code: dto.code, name: dto.name };
}

function mapKpi(dto: AnalyticsKpiDto): AnalyticsKpi {
  return {
    key: dto.key,
    labelKey: dto.label_key,
    value: dto.value,
    unit: unit(dto.unit),
    precision: dto.precision,
    trend: trend(dto.trend),
    deltaValue: dto.delta_value,
    deltaPercent: dto.delta_percent ?? undefined,
    priority: priority(dto.priority),
    sourceModule: dto.source_module,
    href: dto.href ?? undefined,
  };
}

function mapSeriesPoint(dto: AnalyticsSeriesPointDto): AnalyticsSeriesPoint {
  return {
    bucket: dto.bucket,
    label: dto.label,
    value: dto.value,
    secondaryValue: dto.secondary_value ?? undefined,
    stacks: dto.stacks ?? {},
  };
}

function mapSeries(dto: AnalyticsSeriesDto): AnalyticsSeries {
  return {
    key: dto.key,
    labelKey: dto.label_key,
    chartType: chartType(dto.chart_type),
    unit: unit(dto.unit),
    sourceModule: dto.source_module,
    href: dto.href ?? undefined,
    points: (dto.points ?? []).map(mapSeriesPoint),
  };
}

function mapQueueItem(dto: AnalyticsQueueItemDto): AnalyticsQueueItem {
  return {
    key: dto.key,
    labelKey: dto.label_key,
    value: dto.value,
    unit: unit(dto.unit),
    priority: priority(dto.priority),
    sourceModule: dto.source_module,
    href: dto.href ?? undefined,
    descriptionKey: dto.description_key ?? undefined,
  };
}

function mapHeatmapPoint(dto: AnalyticsHeatmapPointDto): AnalyticsHeatmapPoint {
  return { day: dto.day, hour: dto.hour, value: dto.value };
}

function mapHeatmap(dto: AnalyticsHeatmapDto): AnalyticsHeatmap {
  return {
    key: dto.key,
    labelKey: dto.label_key,
    sourceModule: dto.source_module,
    points: (dto.points ?? []).map(mapHeatmapPoint),
  };
}

function mapCommandCenter(dto: AnalyticsCommandCenterDto): AnalyticsCommandCenter {
  return {
    generatedAt: dto.generated_at,
    range: mapRange(dto.range),
    availableModules: dto.available_modules ?? [],
    kpis: (dto.kpis ?? []).map(mapKpi),
    series: (dto.series ?? []).map(mapSeries),
    bottlenecks: (dto.bottlenecks ?? []).map(mapQueueItem),
    queues: (dto.queues ?? []).map(mapQueueItem),
    heatmaps: (dto.heatmaps ?? []).map(mapHeatmap),
    departments: (dto.departments ?? []).map(mapDepartment),
  };
}

export const analyticsApi = {
  departments: async () => {
    const data = await apiGet<AnalyticsDepartmentDto[]>(endpoints.analytics.departments);
    return data.map(mapDepartment);
  },
  commandCenter: async (params?: AnalyticsCommandCenterParams) => {
    const data = await apiGet<AnalyticsCommandCenterDto>(endpoints.analytics.commandCenter, {
      params: compactParams({
        preset: params?.preset,
        start_date: params?.startDate,
        end_date: params?.endDate,
        department_id: params?.departmentId,
      }),
    });
    return mapCommandCenter(data);
  },
};
