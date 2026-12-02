from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class AnalyticsTimePreset(str, Enum):
    today = "today"
    seven_days = "7d"
    thirty_days = "30d"
    custom = "custom"


class AnalyticsRangeRead(BaseModel):
    preset: AnalyticsTimePreset
    start_at: datetime
    end_at: datetime
    previous_start_at: datetime
    previous_end_at: datetime
    department_id: Optional[UUID] = None


class AnalyticsDepartmentRead(BaseModel):
    id: UUID
    code: str
    name: str


class AnalyticsKpiRead(BaseModel):
    key: str
    label_key: str
    value: float
    unit: str = "count"
    precision: int = 0
    trend: str = "flat"
    delta_value: float = 0
    delta_percent: Optional[float] = None
    priority: str = "info"
    source_module: str
    href: Optional[str] = None


class AnalyticsSeriesPointRead(BaseModel):
    bucket: date
    label: str
    value: float = 0
    secondary_value: Optional[float] = None
    stacks: dict[str, float] = Field(default_factory=dict)


class AnalyticsSeriesRead(BaseModel):
    key: str
    label_key: str
    chart_type: str
    unit: str = "count"
    source_module: str
    href: Optional[str] = None
    points: list[AnalyticsSeriesPointRead] = Field(default_factory=list)


class AnalyticsQueueItemRead(BaseModel):
    key: str
    label_key: str
    value: float
    unit: str = "count"
    priority: str = "info"
    source_module: str
    href: Optional[str] = None
    description_key: Optional[str] = None


class AnalyticsHeatmapPointRead(BaseModel):
    day: int
    hour: int
    value: float


class AnalyticsHeatmapRead(BaseModel):
    key: str
    label_key: str
    source_module: str
    points: list[AnalyticsHeatmapPointRead] = Field(default_factory=list)


class AnalyticsCommandCenterRead(BaseModel):
    generated_at: datetime
    range: AnalyticsRangeRead
    available_modules: list[str] = Field(default_factory=list)
    kpis: list[AnalyticsKpiRead] = Field(default_factory=list)
    series: list[AnalyticsSeriesRead] = Field(default_factory=list)
    bottlenecks: list[AnalyticsQueueItemRead] = Field(default_factory=list)
    queues: list[AnalyticsQueueItemRead] = Field(default_factory=list)
    heatmaps: list[AnalyticsHeatmapRead] = Field(default_factory=list)
    departments: list[AnalyticsDepartmentRead] = Field(default_factory=list)

