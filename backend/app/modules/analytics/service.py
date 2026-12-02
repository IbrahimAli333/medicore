from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Callable, Iterable, Optional
from uuid import UUID

from fastapi import HTTPException, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.enums import Permission
from app.models.patient import Patient
from app.models.user import User
from app.modules.analytics.schemas import (
    AnalyticsCommandCenterRead,
    AnalyticsDepartmentRead,
    AnalyticsHeatmapPointRead,
    AnalyticsHeatmapRead,
    AnalyticsKpiRead,
    AnalyticsQueueItemRead,
    AnalyticsRangeRead,
    AnalyticsSeriesPointRead,
    AnalyticsSeriesRead,
    AnalyticsTimePreset,
)
from app.modules.appointments.models import Appointment
from app.modules.billing.models import BillingInvoice, BillingPayment
from app.modules.departments.models import Department
from app.modules.imaging.models import ImagingCriticalFinding, ImagingOrder, ImagingReport
from app.modules.insurance.models import InsuranceClaim
from app.modules.inventory.models import InventoryItem, InventoryStockLot, InventoryStockMovement
from app.modules.laboratory.models import LabOrder, LabResult
from app.modules.notifications.models import ActivityEvent, Notification
from app.modules.notifications.repository import NotificationRepository
from app.modules.pharmacy.models import MedicationOrder, MedicationOrderWarning
from app.modules.staff.models import StaffProfile
from app.modules.surgery.models import SurgicalCase
from app.modules.visits.models import Visit
from app.services.access_control import (
    deny_access,
    filter_appointment_statement,
    filter_imaging_order_statement,
    filter_lab_order_statement,
    filter_patient_statement,
    filter_pharmacy_order_statement,
    filter_surgical_case_statement,
    filter_visit_statement,
    get_access_scope,
    has_permission_in_scope,
)
from app.services.audit import record_audit_log


ACTIVE_VISIT_STATUSES = {"checked_in", "triaged", "with_provider", "ready_for_discharge", "active"}
OPEN_LAB_STATUSES = {"requested", "collected", "in_lab", "processing", "result_pending"}
OPEN_IMAGING_STATUSES = {"ordered", "scheduled", "checked_in", "in_progress"}
OPEN_PHARMACY_STATUSES = {"ordered", "verified", "dispensing", "dispensed"}
OPEN_SURGERY_STATUSES = {"requested", "scheduled", "pre_op", "patient_arriving", "in_operation", "closing", "pacu"}
CONSUMPTION_MOVEMENTS = {"consume", "pharmacy_dispense", "laboratory_usage", "imaging_usage"}


MODULE_PERMISSIONS: dict[str, Permission] = {
    "patients": Permission.patients_view,
    "appointments": Permission.appointments_view,
    "visits": Permission.visits_view,
    "surgery": Permission.surgery_view,
    "laboratory": Permission.laboratory_view,
    "radiology": Permission.radiology_view,
    "pharmacy": Permission.pharmacy_view,
    "inventory": Permission.inventory_view,
    "billing": Permission.billing_view,
    "insurance": Permission.insurance_view,
    "notifications": Permission.notifications_view,
    "ai": Permission.ai_view,
    "staff": Permission.staff_view,
}


@dataclass(frozen=True)
class AnalyticsWindow:
    preset: AnalyticsTimePreset
    start_at: datetime
    end_at: datetime
    previous_start_at: datetime
    previous_end_at: datetime
    department_id: Optional[UUID]

    @property
    def start_date(self) -> date:
        return self.start_at.date()

    @property
    def end_date(self) -> date:
        return self.end_at.date()


def _decimal(value: object) -> Decimal:
    if value is None:
        return Decimal("0")
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _float(value: object) -> float:
    return float(_decimal(value))


def _minutes_between(start: Optional[datetime], end: Optional[datetime]) -> Optional[float]:
    if not start or not end or end < start:
        return None
    return (end - start).total_seconds() / 60


class AnalyticsService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_departments(self) -> list[AnalyticsDepartmentRead]:
        statement = (
            select(Department)
            .where(Department.is_deleted.is_(False), Department.is_active.is_(True))
            .order_by(Department.name.asc())
        )
        return [
            AnalyticsDepartmentRead(id=department.id, code=department.code, name=department.name)
            for department in self.db.scalars(statement)
        ]

    def command_center(
        self,
        *,
        current_user: User,
        request: Request,
        preset: AnalyticsTimePreset,
        start_date: Optional[date],
        end_date: Optional[date],
        department_id: Optional[UUID],
    ) -> AnalyticsCommandCenterRead:
        if department_id and not self.db.get(Department, department_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")

        scope = get_access_scope(self.db, current_user)
        if department_id and scope.department_id and scope.role != UserRole.admin:
            # Users may only narrow command-center scope to their own department unless they are administrators.
            if department_id != scope.department_id:
                deny_access(
                    self.db,
                    current_user,
                    request,
                    reason="analytics_department_scope_denied",
                    entity_type="department",
                    entity_id=department_id,
                )

        window = self._resolve_window(preset, start_date, end_date, department_id)
        available = [module for module in MODULE_PERMISSIONS if self._can(current_user, module)]

        kpis: list[AnalyticsKpiRead] = []
        series: list[AnalyticsSeriesRead] = []
        bottlenecks: list[AnalyticsQueueItemRead] = []
        queues: list[AnalyticsQueueItemRead] = []
        heatmaps: list[AnalyticsHeatmapRead] = []

        if self._can_any(current_user, ("patients", "visits", "appointments")):
            operational = self._operational_metrics(current_user, window)
            kpis.extend(operational[0])
            series.extend(operational[1])
            bottlenecks.extend(operational[2])
            queues.extend(operational[3])
            heatmaps.extend(operational[4])

        if self._can(current_user, "laboratory"):
            lab = self._lab_metrics(current_user, window)
            kpis.extend(lab[0])
            series.extend(lab[1])
            bottlenecks.extend(lab[2])
            queues.extend(lab[3])

        if self._can(current_user, "radiology"):
            imaging = self._imaging_metrics(current_user, window)
            kpis.extend(imaging[0])
            series.extend(imaging[1])
            bottlenecks.extend(imaging[2])
            queues.extend(imaging[3])

        if self._can(current_user, "pharmacy"):
            pharmacy = self._pharmacy_metrics(current_user, window)
            kpis.extend(pharmacy[0])
            series.extend(pharmacy[1])
            bottlenecks.extend(pharmacy[2])
            queues.extend(pharmacy[3])

        if self._can(current_user, "surgery"):
            surgery = self._surgery_metrics(current_user, window)
            kpis.extend(surgery[0])
            series.extend(surgery[1])
            bottlenecks.extend(surgery[2])
            queues.extend(surgery[3])

        if self._can(current_user, "inventory"):
            inventory = self._inventory_metrics(window)
            kpis.extend(inventory[0])
            series.extend(inventory[1])
            bottlenecks.extend(inventory[2])
            queues.extend(inventory[3])

        if self._can_any(current_user, ("billing", "insurance")):
            revenue = self._revenue_metrics(current_user, window)
            kpis.extend(revenue[0])
            series.extend(revenue[1])
            bottlenecks.extend(revenue[2])
            queues.extend(revenue[3])

        if self._can(current_user, "notifications"):
            notification_metrics = self._notification_metrics(current_user, window)
            kpis.extend(notification_metrics[0])
            series.extend(notification_metrics[1])
            bottlenecks.extend(notification_metrics[2])
            queues.extend(notification_metrics[3])

        if self._can(current_user, "staff"):
            staff = self._staff_metrics(window)
            kpis.extend(staff[0])
            series.extend(staff[1])
            bottlenecks.extend(staff[2])
            queues.extend(staff[3])

        record_audit_log(
            self.db,
            actor_id=current_user.id,
            action="analytics_command_center_view",
            entity_type="analytics",
            entity_id="command_center",
            request=request,
            details={
                "preset": preset.value,
                "start_at": window.start_at.isoformat(),
                "end_at": window.end_at.isoformat(),
                "department_id": str(department_id) if department_id else None,
                "modules": available,
            },
        )

        return AnalyticsCommandCenterRead(
            generated_at=datetime.now(timezone.utc),
            range=AnalyticsRangeRead(
                preset=window.preset,
                start_at=window.start_at,
                end_at=window.end_at,
                previous_start_at=window.previous_start_at,
                previous_end_at=window.previous_end_at,
                department_id=department_id,
            ),
            available_modules=available,
            kpis=kpis,
            series=series,
            bottlenecks=sorted(bottlenecks, key=self._priority_sort),
            queues=queues,
            heatmaps=heatmaps,
            departments=self.list_departments(),
        )

    def _resolve_window(
        self,
        preset: AnalyticsTimePreset,
        start_date: Optional[date],
        end_date: Optional[date],
        department_id: Optional[UUID],
    ) -> AnalyticsWindow:
        now = datetime.now(timezone.utc)
        today_start = datetime.combine(now.date(), time.min, tzinfo=timezone.utc)
        if preset == AnalyticsTimePreset.today:
            start_at = today_start
            end_at = now
        elif preset == AnalyticsTimePreset.seven_days:
            start_at = today_start - timedelta(days=6)
            end_at = now
        elif preset == AnalyticsTimePreset.thirty_days:
            start_at = today_start - timedelta(days=29)
            end_at = now
        else:
            start = start_date or (now.date() - timedelta(days=29))
            end = end_date or now.date()
            if end < start:
                start, end = end, start
            if (end - start).days > 365:
                start = end - timedelta(days=365)
            start_at = datetime.combine(start, time.min, tzinfo=timezone.utc)
            end_at = datetime.combine(end, time.max, tzinfo=timezone.utc)

        span = end_at - start_at
        previous_end_at = start_at - timedelta(microseconds=1)
        previous_start_at = previous_end_at - span
        return AnalyticsWindow(
            preset=preset,
            start_at=start_at,
            end_at=end_at,
            previous_start_at=previous_start_at,
            previous_end_at=previous_end_at,
            department_id=department_id,
        )

    def _can(self, current_user: User, module: str) -> bool:
        permission = MODULE_PERMISSIONS[module]
        return has_permission_in_scope(self.db, current_user, permission)

    def _can_any(self, current_user: User, modules: tuple[str, ...]) -> bool:
        return any(self._can(current_user, module) for module in modules)

    def _count(self, statement) -> int:
        return int(self.db.scalar(select(func.count()).select_from(statement.subquery())) or 0)

    def _trend(self, current: float, previous: float) -> tuple[str, float, Optional[float]]:
        delta = current - previous
        if abs(delta) < 0.0001:
            return "flat", delta, 0.0 if previous else None
        direction = "up" if delta > 0 else "down"
        percent = (delta / previous * 100) if previous else None
        return direction, delta, percent

    def _kpi(
        self,
        *,
        key: str,
        label_key: str,
        value: float,
        previous: float,
        source_module: str,
        unit: str = "count",
        precision: int = 0,
        priority: str = "info",
        href: Optional[str] = None,
    ) -> AnalyticsKpiRead:
        trend, delta, delta_percent = self._trend(value, previous)
        return AnalyticsKpiRead(
            key=key,
            label_key=label_key,
            value=value,
            unit=unit,
            precision=precision,
            trend=trend,
            delta_value=delta,
            delta_percent=delta_percent,
            priority=priority,
            source_module=source_module,
            href=href,
        )

    def _day_buckets(self, window: AnalyticsWindow) -> list[date]:
        buckets: list[date] = []
        current = window.start_date
        while current <= window.end_date:
            buckets.append(current)
            current += timedelta(days=1)
        return buckets

    def _date_series(
        self,
        *,
        key: str,
        label_key: str,
        source_module: str,
        window: AnalyticsWindow,
        values: dict[date, float],
        chart_type: str = "line",
        unit: str = "count",
        href: Optional[str] = None,
    ) -> AnalyticsSeriesRead:
        return AnalyticsSeriesRead(
            key=key,
            label_key=label_key,
            chart_type=chart_type,
            source_module=source_module,
            unit=unit,
            href=href,
            points=[
                AnalyticsSeriesPointRead(bucket=bucket, label=bucket.isoformat(), value=float(values.get(bucket, 0)))
                for bucket in self._day_buckets(window)
            ],
        )

    def _stacked_series(
        self,
        *,
        key: str,
        label_key: str,
        source_module: str,
        window: AnalyticsWindow,
        values: dict[date, dict[str, float]],
        href: Optional[str] = None,
    ) -> AnalyticsSeriesRead:
        return AnalyticsSeriesRead(
            key=key,
            label_key=label_key,
            chart_type="stacked_bar",
            source_module=source_module,
            href=href,
            points=[
                AnalyticsSeriesPointRead(
                    bucket=bucket,
                    label=bucket.isoformat(),
                    value=sum(values.get(bucket, {}).values()),
                    stacks=values.get(bucket, {}),
                )
                for bucket in self._day_buckets(window)
            ],
        )

    def _avg_series(
        self,
        *,
        key: str,
        label_key: str,
        source_module: str,
        window: AnalyticsWindow,
        values: dict[date, list[float]],
        href: Optional[str] = None,
    ) -> AnalyticsSeriesRead:
        averaged = {
            bucket: (sum(items) / len(items) if items else 0)
            for bucket, items in values.items()
        }
        return self._date_series(
            key=key,
            label_key=label_key,
            source_module=source_module,
            window=window,
            values=averaged,
            unit="minutes",
            href=href,
        )

    def _queue(
        self,
        key: str,
        label_key: str,
        value: float,
        source_module: str,
        *,
        unit: str = "count",
        priority: str = "info",
        href: Optional[str] = None,
        description_key: Optional[str] = None,
    ) -> AnalyticsQueueItemRead:
        return AnalyticsQueueItemRead(
            key=key,
            label_key=label_key,
            value=value,
            unit=unit,
            priority=priority,
            source_module=source_module,
            href=href,
            description_key=description_key,
        )

    def _priority_sort(self, item: AnalyticsQueueItemRead) -> int:
        return {"critical": 0, "warning": 1, "info": 2}.get(item.priority, 3)

    def _range_filter(self, statement, column, window: AnalyticsWindow):
        return statement.where(column >= window.start_at, column <= window.end_at)

    def _previous_filter(self, statement, column, window: AnalyticsWindow):
        return statement.where(column >= window.previous_start_at, column <= window.previous_end_at)

    def _department_filter(self, statement, model, window: AnalyticsWindow):
        if window.department_id and hasattr(model, "department_id"):
            return statement.where(model.department_id == window.department_id)
        return statement

    def _scalars(self, statement) -> list:
        return list(self.db.scalars(statement).unique().all())

    def _operational_metrics(self, current_user: User, window: AnalyticsWindow):
        kpis: list[AnalyticsKpiRead] = []
        series: list[AnalyticsSeriesRead] = []
        bottlenecks: list[AnalyticsQueueItemRead] = []
        queues: list[AnalyticsQueueItemRead] = []
        heatmaps: list[AnalyticsHeatmapRead] = []

        if self._can(current_user, "patients"):
            patient_stmt = filter_patient_statement(
                select(Patient).where(Patient.is_deleted.is_(False)),
                self.db,
                current_user,
            )
            patient_count = self._count(self._range_filter(patient_stmt, Patient.created_at, window))
            previous_patient_count = self._count(self._previous_filter(patient_stmt, Patient.created_at, window))
            kpis.append(
                self._kpi(
                    key="patients_today",
                    label_key="analytics.kpi.patientsToday",
                    value=patient_count,
                    previous=previous_patient_count,
                    source_module="patients",
                    href="/patients",
                )
            )
            patients = self._scalars(self._range_filter(patient_stmt, Patient.created_at, window))
            registered_daily: dict[date, float] = defaultdict(float)
            for patient in patients:
                registered_daily[patient.created_at.date()] += 1
            series.append(
                self._date_series(
                    key="patient_throughput",
                    label_key="analytics.series.patientThroughput",
                    source_module="patients",
                    window=window,
                    values=registered_daily,
                    href="/patients",
                )
            )

        if self._can(current_user, "visits"):
            visit_base = filter_visit_statement(select(Visit), self.db, current_user)
            visit_base = self._department_filter(visit_base, Visit, window)
            visits_in_range = self._scalars(self._range_filter(visit_base, Visit.created_at, window))
            previous_visits = self._count(self._previous_filter(visit_base, Visit.created_at, window))
            active_count = self._count(visit_base.where(Visit.status.in_(ACTIVE_VISIT_STATUSES)))
            admissions = sum(1 for visit in visits_in_range if visit.admitted_at and window.start_at <= visit.admitted_at <= window.end_at)
            discharges = sum(1 for visit in visits_in_range if visit.discharged_at and window.start_at <= visit.discharged_at <= window.end_at)
            wait_values = [
                minutes
                for minutes in (_minutes_between(visit.created_at, visit.admitted_at) for visit in visits_in_range)
                if minutes is not None
            ]
            avg_wait = sum(wait_values) / len(wait_values) if wait_values else 0
            kpis.extend(
                [
                    self._kpi(
                        key="active_visits",
                        label_key="analytics.kpi.activeVisits",
                        value=active_count,
                        previous=previous_visits,
                        source_module="visits",
                        href="/visits",
                    ),
                    self._kpi(
                        key="average_wait_time",
                        label_key="analytics.kpi.averageWaitTime",
                        value=avg_wait,
                        previous=0,
                        source_module="visits",
                        unit="minutes",
                        precision=0,
                        priority="warning" if avg_wait >= 45 else "info",
                        href="/visits",
                    ),
                    self._kpi(
                        key="admissions",
                        label_key="analytics.kpi.admissions",
                        value=admissions,
                        previous=0,
                        source_module="visits",
                        href="/visits",
                    ),
                    self._kpi(
                        key="discharges",
                        label_key="analytics.kpi.discharges",
                        value=discharges,
                        previous=0,
                        source_module="visits",
                        href="/visits",
                    ),
                ]
            )

            visit_volume: dict[date, dict[str, float]] = defaultdict(lambda: defaultdict(float))
            heatmap_counts: dict[tuple[int, int], float] = defaultdict(float)
            for visit in visits_in_range:
                visit_volume[visit.created_at.date()][visit.status] += 1
                heatmap_counts[(visit.created_at.weekday(), visit.created_at.hour)] += 1
            series.append(
                self._stacked_series(
                    key="visit_volume",
                    label_key="analytics.series.visitVolume",
                    source_module="visits",
                    window=window,
                    values=visit_volume,
                    href="/visits",
                )
            )
            heatmaps.append(
                AnalyticsHeatmapRead(
                    key="visit_arrival_heatmap",
                    label_key="analytics.heatmap.visitArrivals",
                    source_module="visits",
                    points=[
                        AnalyticsHeatmapPointRead(day=day, hour=hour, value=value)
                        for (day, hour), value in sorted(heatmap_counts.items())
                    ],
                )
            )
            queues.append(
                self._queue(
                    "current_visit_queue",
                    "analytics.queue.currentVisitQueue",
                    active_count,
                    "visits",
                    priority="warning" if active_count >= 20 else "info",
                    href="/visits",
                )
            )
            if avg_wait >= 45:
                bottlenecks.append(
                    self._queue(
                        "wait_time_bottleneck",
                        "analytics.bottleneck.waitTime",
                        avg_wait,
                        "visits",
                        unit="minutes",
                        priority="warning",
                        href="/visits",
                    )
                )

        if self._can(current_user, "appointments"):
            appointment_base = filter_appointment_statement(select(Appointment), self.db, current_user)
            appointment_base = self._department_filter(appointment_base, Appointment, window)
            appointments = self._scalars(self._range_filter(appointment_base, Appointment.appointment_datetime, window))
            appointment_values: dict[date, dict[str, float]] = defaultdict(lambda: defaultdict(float))
            for appointment in appointments:
                appointment_values[appointment.appointment_datetime.date()][appointment.status] += 1
            series.append(
                self._stacked_series(
                    key="appointment_trends",
                    label_key="analytics.series.appointmentTrends",
                    source_module="appointments",
                    window=window,
                    values=appointment_values,
                    href="/appointments",
                )
            )

        return kpis, series, bottlenecks, queues, heatmaps

    def _lab_metrics(self, current_user: User, window: AnalyticsWindow):
        kpis: list[AnalyticsKpiRead] = []
        series: list[AnalyticsSeriesRead] = []
        bottlenecks: list[AnalyticsQueueItemRead] = []
        queues: list[AnalyticsQueueItemRead] = []

        base = filter_lab_order_statement(
            select(LabOrder).options(selectinload(LabOrder.results).selectinload(LabResult.critical_acknowledgement)),
            self.db,
            current_user,
        )
        base = self._department_filter(base, LabOrder, window)
        orders = self._scalars(self._range_filter(base, LabOrder.requested_at, window))
        open_orders = self._count(base.where(LabOrder.status.in_(OPEN_LAB_STATUSES)))
        tat_values = [
            minutes
            for minutes in (_minutes_between(order.requested_at, order.reported_at) for order in orders)
            if minutes is not None
        ]
        avg_tat = sum(tat_values) / len(tat_values) if tat_values else 0
        critical_open = sum(
            1
            for order in orders
            for result in order.results
            if result.flag in {"critical_low", "critical_high"} and not result.critical_acknowledgement
        )
        kpis.extend(
            [
                self._kpi(
                    key="lab_tat",
                    label_key="analytics.kpi.labTat",
                    value=avg_tat,
                    previous=0,
                    source_module="laboratory",
                    unit="minutes",
                    priority="warning" if avg_tat >= 120 else "info",
                    href="/laboratory",
                ),
                self._kpi(
                    key="lab_critical_results",
                    label_key="analytics.kpi.labCriticalResults",
                    value=critical_open,
                    previous=0,
                    source_module="laboratory",
                    priority="critical" if critical_open else "info",
                    href="/laboratory/critical",
                ),
            ]
        )
        tat_daily: dict[date, list[float]] = defaultdict(list)
        pipeline: dict[date, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        for order in orders:
            pipeline[order.requested_at.date()][order.status] += 1
            minutes = _minutes_between(order.requested_at, order.reported_at)
            if minutes is not None and order.reported_at:
                tat_daily[order.reported_at.date()].append(minutes)
        series.extend(
            [
                self._avg_series(
                    key="lab_turnaround_times",
                    label_key="analytics.series.labTat",
                    source_module="laboratory",
                    window=window,
                    values=tat_daily,
                    href="/laboratory/orders",
                ),
                self._stacked_series(
                    key="lab_pipeline",
                    label_key="analytics.series.labPipeline",
                    source_module="laboratory",
                    window=window,
                    values=pipeline,
                    href="/laboratory/orders",
                ),
            ]
        )
        queues.append(self._queue("lab_open_orders", "analytics.queue.labOpenOrders", open_orders, "laboratory", href="/laboratory"))
        if critical_open:
            bottlenecks.append(
                self._queue(
                    "lab_critical_open",
                    "analytics.bottleneck.labCritical",
                    critical_open,
                    "laboratory",
                    priority="critical",
                    href="/laboratory/critical",
                )
            )
        return kpis, series, bottlenecks, queues

    def _imaging_metrics(self, current_user: User, window: AnalyticsWindow):
        kpis: list[AnalyticsKpiRead] = []
        series: list[AnalyticsSeriesRead] = []
        bottlenecks: list[AnalyticsQueueItemRead] = []
        queues: list[AnalyticsQueueItemRead] = []

        base = filter_imaging_order_statement(
            select(ImagingOrder).options(selectinload(ImagingOrder.report), selectinload(ImagingOrder.critical_findings)),
            self.db,
            current_user,
        )
        base = self._department_filter(base, ImagingOrder, window)
        orders = self._scalars(self._range_filter(base, ImagingOrder.ordered_at, window))
        open_orders = self._count(base.where(ImagingOrder.status.in_(OPEN_IMAGING_STATUSES)))
        awaiting_report = sum(1 for order in orders if order.status == "completed" and (not order.report or order.report.status != "final"))
        critical_open = sum(1 for order in orders for finding in order.critical_findings if not finding.acknowledged_at)
        tat_values = [
            minutes
            for minutes in (_minutes_between(order.ordered_at, order.completed_at) for order in orders)
            if minutes is not None
        ]
        avg_tat = sum(tat_values) / len(tat_values) if tat_values else 0
        kpis.extend(
            [
                self._kpi(
                    key="imaging_tat",
                    label_key="analytics.kpi.imagingTat",
                    value=avg_tat,
                    previous=0,
                    source_module="radiology",
                    unit="minutes",
                    priority="warning" if avg_tat >= 180 else "info",
                    href="/imaging",
                ),
                self._kpi(
                    key="critical_findings_count",
                    label_key="analytics.kpi.criticalFindings",
                    value=critical_open,
                    previous=0,
                    source_module="radiology",
                    priority="critical" if critical_open else "info",
                    href="/imaging/critical",
                ),
            ]
        )
        tat_daily: dict[date, list[float]] = defaultdict(list)
        pipeline: dict[date, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        for order in orders:
            pipeline[order.ordered_at.date()][order.status] += 1
            minutes = _minutes_between(order.ordered_at, order.completed_at)
            if minutes is not None and order.completed_at:
                tat_daily[order.completed_at.date()].append(minutes)
        series.extend(
            [
                self._avg_series(
                    key="imaging_turnaround_times",
                    label_key="analytics.series.imagingTat",
                    source_module="radiology",
                    window=window,
                    values=tat_daily,
                    href="/imaging/orders",
                ),
                self._stacked_series(
                    key="imaging_pipeline",
                    label_key="analytics.series.imagingPipeline",
                    source_module="radiology",
                    window=window,
                    values=pipeline,
                    href="/imaging/orders",
                ),
            ]
        )
        queues.append(self._queue("imaging_open_orders", "analytics.queue.imagingOpenOrders", open_orders, "radiology", href="/imaging"))
        if critical_open:
            bottlenecks.append(
                self._queue(
                    "imaging_critical_open",
                    "analytics.bottleneck.imagingCritical",
                    critical_open,
                    "radiology",
                    priority="critical",
                    href="/imaging/critical",
                )
            )
        if awaiting_report:
            bottlenecks.append(
                self._queue(
                    "imaging_awaiting_report",
                    "analytics.bottleneck.imagingReports",
                    awaiting_report,
                    "radiology",
                    priority="warning",
                    href="/imaging/orders",
                )
            )
        return kpis, series, bottlenecks, queues

    def _pharmacy_metrics(self, current_user: User, window: AnalyticsWindow):
        kpis: list[AnalyticsKpiRead] = []
        series: list[AnalyticsSeriesRead] = []
        bottlenecks: list[AnalyticsQueueItemRead] = []
        queues: list[AnalyticsQueueItemRead] = []

        base = filter_pharmacy_order_statement(
            select(MedicationOrder).options(selectinload(MedicationOrder.warnings)),
            self.db,
            current_user,
        )
        base = self._department_filter(base, MedicationOrder, window)
        orders = self._scalars(self._range_filter(base, MedicationOrder.ordered_at, window))
        open_orders = self._count(base.where(MedicationOrder.status.in_(OPEN_PHARMACY_STATUSES)))
        warnings = [
            warning
            for order in orders
            for warning in order.warnings
            if window.start_at <= warning.created_at <= window.end_at
        ]
        warning_count = sum(1 for warning in warnings if not warning.acknowledged_at)
        kpis.append(
            self._kpi(
                key="medication_warnings",
                label_key="analytics.kpi.medicationWarnings",
                value=warning_count,
                previous=0,
                source_module="pharmacy",
                priority="critical" if any(w.severity == "critical" and not w.acknowledged_at for w in warnings) else ("warning" if warning_count else "info"),
                href="/pharmacy/orders",
            )
        )
        workload: dict[date, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        for order in orders:
            workload[order.ordered_at.date()][order.status] += 1
            if order.dispensed_at:
                workload[order.dispensed_at.date()]["dispensed"] += 1
            if order.administered_at:
                workload[order.administered_at.date()]["administered"] += 1
        for warning in warnings:
            workload[warning.created_at.date()]["warnings"] += 1
        series.append(
            self._stacked_series(
                key="pharmacy_workload",
                label_key="analytics.series.pharmacyWorkload",
                source_module="pharmacy",
                window=window,
                values=workload,
                href="/pharmacy/orders",
            )
        )
        queues.append(self._queue("pharmacy_open_orders", "analytics.queue.pharmacyOpenOrders", open_orders, "pharmacy", href="/pharmacy"))
        if warning_count:
            bottlenecks.append(
                self._queue(
                    "pharmacy_warnings",
                    "analytics.bottleneck.medicationWarnings",
                    warning_count,
                    "pharmacy",
                    priority="critical" if any(w.severity == "critical" and not w.acknowledged_at for w in warnings) else "warning",
                    href="/pharmacy/orders",
                )
            )
        return kpis, series, bottlenecks, queues

    def _surgery_metrics(self, current_user: User, window: AnalyticsWindow):
        kpis: list[AnalyticsKpiRead] = []
        series: list[AnalyticsSeriesRead] = []
        bottlenecks: list[AnalyticsQueueItemRead] = []
        queues: list[AnalyticsQueueItemRead] = []

        base = filter_surgical_case_statement(select(SurgicalCase), self.db, current_user)
        base = self._department_filter(base, SurgicalCase, window)
        current_cases = self._scalars(self._range_filter(base, SurgicalCase.created_at, window))
        previous_window = AnalyticsWindow(
            preset=window.preset,
            start_at=window.previous_start_at,
            end_at=window.previous_end_at,
            previous_start_at=window.previous_start_at,
            previous_end_at=window.previous_end_at,
            department_id=window.department_id,
        )
        previous_cases = self._count(self._range_filter(base, SurgicalCase.created_at, previous_window))
        active_cases = self._count(base.where(SurgicalCase.status.in_(OPEN_SURGERY_STATUSES)))
        pacu_count = self._count(base.where(SurgicalCase.status == "pacu"))
        now = datetime.now(timezone.utc)
        delayed_cases = self._count(
            base.where(
                SurgicalCase.status.in_(OPEN_SURGERY_STATUSES),
                SurgicalCase.scheduled_start_at.is_not(None),
                SurgicalCase.scheduled_start_at < now - timedelta(minutes=15),
                SurgicalCase.procedure_start_at.is_(None),
            )
        )
        kpis.extend(
            [
                self._kpi(
                    key="surgical_cases",
                    label_key="analytics.kpi.surgicalCases",
                    value=len(current_cases),
                    previous=previous_cases,
                    source_module="surgery",
                    href="/surgery",
                ),
                self._kpi(
                    key="or_delays",
                    label_key="analytics.kpi.orDelays",
                    value=delayed_cases,
                    previous=0,
                    source_module="surgery",
                    priority="warning" if delayed_cases else "info",
                    href="/surgery",
                ),
            ]
        )
        workload: dict[date, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        for case in current_cases:
            bucket_at = case.scheduled_start_at or case.created_at
            workload[bucket_at.date()][case.status] += 1
            if case.procedure_start_at:
                workload[case.procedure_start_at.date()]["in_operation"] += 1
            if case.pacu_assigned_at:
                workload[case.pacu_assigned_at.date()]["pacu"] += 1
        series.append(
            self._stacked_series(
                key="surgery_pipeline",
                label_key="analytics.series.surgeryPipeline",
                source_module="surgery",
                window=window,
                values=workload,
                href="/surgery",
            )
        )
        queues.append(self._queue("surgery_active_cases", "analytics.queue.surgeryActiveCases", active_cases, "surgery", href="/surgery"))
        queues.append(self._queue("surgery_pacu_queue", "analytics.queue.surgeryPacuQueue", pacu_count, "surgery", href="/surgery"))
        if delayed_cases:
            bottlenecks.append(
                self._queue(
                    "surgery_or_delays",
                    "analytics.bottleneck.orDelays",
                    delayed_cases,
                    "surgery",
                    priority="warning",
                    href="/surgery",
                )
            )
        return kpis, series, bottlenecks, queues

    def _inventory_metrics(self, window: AnalyticsWindow):
        kpis: list[AnalyticsKpiRead] = []
        series: list[AnalyticsSeriesRead] = []
        bottlenecks: list[AnalyticsQueueItemRead] = []
        queues: list[AnalyticsQueueItemRead] = []

        item_stmt = select(InventoryItem).options(selectinload(InventoryItem.stock_lots)).where(InventoryItem.is_active.is_(True))
        items = self._scalars(item_stmt)
        low_stock_count = 0
        emergency_shortage_count = 0
        for item in items:
            lots = [lot for lot in item.stock_lots if lot.status == "available"]
            if window.department_id:
                lots = [lot for lot in lots if lot.department_id == window.department_id]
            available = sum((_decimal(lot.quantity_on_hand) - _decimal(lot.quantity_reserved) for lot in lots), Decimal("0"))
            if available <= item.low_stock_threshold:
                low_stock_count += 1
            if available <= 0 and item.low_stock_threshold > 0:
                emergency_shortage_count += 1
        kpis.append(
            self._kpi(
                key="low_stock_count",
                label_key="analytics.kpi.lowStockCount",
                value=low_stock_count,
                previous=0,
                source_module="inventory",
                priority="critical" if emergency_shortage_count else ("warning" if low_stock_count else "info"),
                href="/inventory",
            )
        )

        movement_stmt = select(InventoryStockMovement).where(
            InventoryStockMovement.performed_at >= window.start_at,
            InventoryStockMovement.performed_at <= window.end_at,
            InventoryStockMovement.movement_type.in_(CONSUMPTION_MOVEMENTS),
        )
        if window.department_id:
            movement_stmt = movement_stmt.where(InventoryStockMovement.department_id == window.department_id)
        movements = self._scalars(movement_stmt)
        consumption_qty: dict[date, float] = defaultdict(float)
        consumption_value: dict[date, float] = defaultdict(float)
        for movement in movements:
            day = movement.performed_at.date()
            quantity = abs(_float(movement.quantity))
            consumption_qty[day] += quantity
            consumption_value[day] += quantity * _float(movement.unit_cost)
        series.extend(
            [
                self._date_series(
                    key="inventory_consumption",
                    label_key="analytics.series.inventoryConsumption",
                    source_module="inventory",
                    window=window,
                    values=consumption_qty,
                    chart_type="bar",
                    href="/inventory",
                ),
                self._date_series(
                    key="inventory_consumption_value",
                    label_key="analytics.series.inventoryConsumptionValue",
                    source_module="inventory",
                    window=window,
                    values=consumption_value,
                    chart_type="line",
                    unit="currency",
                    href="/inventory",
                ),
            ]
        )
        queues.append(self._queue("inventory_consumption_queue", "analytics.queue.inventoryConsumption", sum(consumption_qty.values()), "inventory", href="/inventory"))
        if low_stock_count:
            bottlenecks.append(
                self._queue(
                    "inventory_low_stock",
                    "analytics.bottleneck.lowStock",
                    low_stock_count,
                    "inventory",
                    priority="critical" if emergency_shortage_count else "warning",
                    href="/inventory",
                )
            )
        return kpis, series, bottlenecks, queues

    def _revenue_metrics(self, current_user: User, window: AnalyticsWindow):
        kpis: list[AnalyticsKpiRead] = []
        series: list[AnalyticsSeriesRead] = []
        bottlenecks: list[AnalyticsQueueItemRead] = []
        queues: list[AnalyticsQueueItemRead] = []

        if self._can(current_user, "billing"):
            invoice_stmt = select(BillingInvoice).where(BillingInvoice.created_at >= window.start_at, BillingInvoice.created_at <= window.end_at)
            if window.department_id:
                invoice_stmt = invoice_stmt.join(Visit, BillingInvoice.visit_id == Visit.id).where(Visit.department_id == window.department_id)
            invoices = self._scalars(invoice_stmt)
            month_start = datetime.combine(window.end_at.date().replace(day=1), time.min, tzinfo=timezone.utc)
            payment_stmt = select(BillingPayment).where(BillingPayment.status != "voided", BillingPayment.paid_at >= month_start, BillingPayment.paid_at <= window.end_at)
            payments_month = self._scalars(payment_stmt)
            revenue_month = sum((_float(payment.amount) - _float(payment.refunded_amount) for payment in payments_month), 0.0)
            kpis.append(
                self._kpi(
                    key="revenue_this_month",
                    label_key="analytics.kpi.revenueThisMonth",
                    value=revenue_month,
                    previous=0,
                    source_module="billing",
                    unit="currency",
                    precision=2,
                    href="/billing",
                )
            )
            revenue_daily: dict[date, float] = defaultdict(float)
            billed_daily: dict[date, float] = defaultdict(float)
            for invoice in invoices:
                billed_daily[invoice.created_at.date()] += _float(invoice.subtotal_amount)
                revenue_daily[invoice.created_at.date()] += _float(invoice.paid_amount) - _float(invoice.refunded_amount)
            series.extend(
                [
                    self._date_series(
                        key="billing_revenue",
                        label_key="analytics.series.billingRevenue",
                        source_module="billing",
                        window=window,
                        values=revenue_daily,
                        unit="currency",
                        href="/billing",
                    ),
                    self._date_series(
                        key="billing_charges",
                        label_key="analytics.series.billingCharges",
                        source_module="billing",
                        window=window,
                        values=billed_daily,
                        chart_type="bar",
                        unit="currency",
                        href="/billing/invoices",
                    ),
                ]
            )

        if self._can(current_user, "insurance"):
            claim_stmt = select(InsuranceClaim).where(InsuranceClaim.created_at >= window.start_at, InsuranceClaim.created_at <= window.end_at)
            if window.department_id:
                claim_stmt = claim_stmt.join(Visit, InsuranceClaim.visit_id == Visit.id).where(Visit.department_id == window.department_id)
            claims = self._scalars(claim_stmt)
            pending_claims = sum(1 for claim in claims if claim.status in {"pending", "submitted"})
            denied_claims = sum(1 for claim in claims if claim.status == "denied")
            approved_claims = sum(1 for claim in claims if claim.status in {"approved", "partially_approved"})
            kpis.extend(
                [
                    self._kpi(
                        key="pending_claims",
                        label_key="analytics.kpi.pendingClaims",
                        value=pending_claims,
                        previous=0,
                        source_module="insurance",
                        priority="warning" if pending_claims else "info",
                        href="/insurance/claims",
                    ),
                    self._kpi(
                        key="denied_claims",
                        label_key="analytics.kpi.deniedClaims",
                        value=denied_claims,
                        previous=0,
                        source_module="insurance",
                        priority="critical" if denied_claims else "info",
                        href="/insurance/claims",
                    ),
                ]
            )
            approval_values: dict[date, dict[str, float]] = defaultdict(lambda: defaultdict(float))
            for claim in claims:
                day = claim.created_at.date()
                if claim.status in {"approved", "partially_approved"}:
                    approval_values[day]["approved"] += 1
                elif claim.status == "denied":
                    approval_values[day]["denied"] += 1
                else:
                    approval_values[day]["pending"] += 1
            series.append(
                self._stacked_series(
                    key="insurance_approval_denial",
                    label_key="analytics.series.insuranceApprovalDenial",
                    source_module="insurance",
                    window=window,
                    values=approval_values,
                    href="/insurance/claims",
                )
            )
            queues.append(self._queue("insurance_claim_queue", "analytics.queue.insuranceClaims", pending_claims, "insurance", href="/insurance/claims"))
            if denied_claims:
                denial_rate = denied_claims / max(denied_claims + approved_claims, 1) * 100
                bottlenecks.append(
                    self._queue(
                        "insurance_denials",
                        "analytics.bottleneck.deniedClaims",
                        denial_rate,
                        "insurance",
                        unit="percent",
                        priority="critical" if denial_rate >= 20 else "warning",
                        href="/insurance/claims",
                    )
                )
        return kpis, series, bottlenecks, queues

    def _notification_metrics(self, current_user: User, window: AnalyticsWindow):
        kpis: list[AnalyticsKpiRead] = []
        series: list[AnalyticsSeriesRead] = []
        bottlenecks: list[AnalyticsQueueItemRead] = []
        queues: list[AnalyticsQueueItemRead] = []

        unread, critical_unread = NotificationRepository(self.db).unread_counts(current_user)
        kpis.append(
            self._kpi(
                key="critical_alerts",
                label_key="analytics.kpi.criticalAlerts",
                value=critical_unread,
                previous=0,
                source_module="notifications",
                priority="critical" if critical_unread else "info",
                href="/notifications",
            )
        )
        notification_stmt = select(Notification).where(Notification.created_at >= window.start_at, Notification.created_at <= window.end_at)
        activity_stmt = select(ActivityEvent).where(ActivityEvent.created_at >= window.start_at, ActivityEvent.created_at <= window.end_at)
        if window.department_id:
            notification_stmt = notification_stmt.where(
                or_(Notification.department_id == window.department_id, Notification.target_department_id == window.department_id)
            )
            activity_stmt = activity_stmt.where(ActivityEvent.department_id == window.department_id)
        notifications = self._scalars(notification_stmt)
        events = self._scalars(activity_stmt)
        notification_values: dict[date, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        for notification in notifications:
            notification_values[notification.created_at.date()][notification.priority] += 1
        for event in events:
            notification_values[event.created_at.date()][f"event_{event.priority}"] += 1
        series.append(
            self._stacked_series(
                key="notification_event_metrics",
                label_key="analytics.series.notificationEventMetrics",
                source_module="notifications",
                window=window,
                values=notification_values,
                href="/notifications",
            )
        )
        queues.append(self._queue("unread_notifications", "analytics.queue.unreadNotifications", unread, "notifications", href="/notifications"))
        if critical_unread:
            bottlenecks.append(
                self._queue(
                    "critical_alerts_unread",
                    "analytics.bottleneck.criticalAlerts",
                    critical_unread,
                    "notifications",
                    priority="critical",
                    href="/notifications",
                )
            )
        return kpis, series, bottlenecks, queues

    def _staff_metrics(self, window: AnalyticsWindow):
        kpis: list[AnalyticsKpiRead] = []
        series: list[AnalyticsSeriesRead] = []
        bottlenecks: list[AnalyticsQueueItemRead] = []
        queues: list[AnalyticsQueueItemRead] = []

        staff_stmt = select(StaffProfile).where(StaffProfile.is_active.is_(True), StaffProfile.status == "active")
        if window.department_id:
            staff_stmt = staff_stmt.where(StaffProfile.department_id == window.department_id)
        active_staff = self._count(staff_stmt)
        created_staff = self._scalars(
            select(StaffProfile).where(StaffProfile.created_at >= window.start_at, StaffProfile.created_at <= window.end_at)
        )
        staff_by_day: dict[date, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        for staff in created_staff:
            staff_by_day[staff.created_at.date()][staff.status] += 1
        kpis.append(
            self._kpi(
                key="active_staff",
                label_key="analytics.kpi.activeStaff",
                value=active_staff,
                previous=0,
                source_module="staff",
                href="/staff",
            )
        )
        series.append(
            self._stacked_series(
                key="staff_workload",
                label_key="analytics.series.staffWorkload",
                source_module="staff",
                window=window,
                values=staff_by_day,
                href="/staff",
            )
        )
        queues.append(self._queue("active_staff_roster", "analytics.queue.activeStaff", active_staff, "staff", href="/staff"))
        return kpis, series, bottlenecks, queues
