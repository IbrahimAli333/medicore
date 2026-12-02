"use client";

import { Ban, CheckCircle2, Edit3, LogIn } from "lucide-react";
import { useRouter } from "next/navigation";
import { type ReactNode } from "react";

import { AppointmentStatusBadge } from "@/components/appointments/appointment-status-badge";
import { AppointmentTypeBadge } from "@/components/appointments/appointment-type-badge";
import { type Column, DataTable } from "@/components/shared/data-table";
import { RowActions, type RowAction } from "@/components/shared/row-actions";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { formatDateTime } from "@/lib/utils/format";
import { type Appointment } from "@/types/appointment";

interface AppointmentTableProps {
  appointments: Appointment[];
  isLoading?: boolean;
  page: number;
  pageSize: number;
  total: number;
  totalIsEstimated?: boolean;
  onPageChange: (page: number) => void;
  onPageSizeChange?: (pageSize: number) => void;
  error?: { message: string; onRetry?: () => void } | null;
  emptyAction?: ReactNode;
  onCheckIn?: (a: Appointment) => void;
  onComplete?: (a: Appointment) => void;
  onReschedule?: (a: Appointment) => void;
  onCancel?: (a: Appointment) => void;
}

export function AppointmentTable({
  appointments,
  isLoading,
  page,
  pageSize,
  total,
  totalIsEstimated,
  onPageChange,
  onPageSizeChange,
  error,
  emptyAction,
  onCheckIn,
  onComplete,
  onReschedule,
  onCancel,
}: AppointmentTableProps) {
  const { t } = useI18n();
  const router = useRouter();

  const columns: Column<Appointment>[] = [
    {
      key: "when",
      header: t("pages.appointments.when"),
      cell: (a) => (
        <div className="flex flex-col">
          <span className="font-medium tabular-nums">
            {formatDateTime(a.startAt, "d MMM · HH:mm")}
          </span>
          <span className="text-xs text-muted-foreground">
            {a.durationMinutes} {t("common.minShort")}
          </span>
        </div>
      ),
      width: "180px",
    },
    {
      key: "patient",
      header: t("common.patient"),
      cell: (a) => (
        <div className="flex flex-col">
          <span className="font-medium">{a.patientName}</span>
          <span className="text-xs text-muted-foreground">
            {t("common.mrn")} {a.patientMrn}
          </span>
        </div>
      ),
    },
    {
      key: "doctor",
      header: t("pages.appointments.clinician"),
      cell: (a) => (
        <div className="flex flex-col">
          <span className="text-sm">{a.doctorName}</span>
          <span className="text-xs text-muted-foreground">
            {a.departmentName}
          </span>
        </div>
      ),
    },
    {
      key: "type",
      header: t("common.type"),
      cell: (a) => <AppointmentTypeBadge type={a.type} />,
      width: "140px",
    },
    {
      key: "status",
      header: t("common.status"),
      cell: (a) => <AppointmentStatusBadge status={a.status} />,
      width: "140px",
    },
    {
      key: "actions",
      header: "",
      width: "60px",
      className: "text-right",
      cell: (a) => {
        const actions: (RowAction | "separator")[] = [];

        if (onCheckIn) {
          actions.push({
            id: "checkin",
            label: t("pages.reception.checkIn"),
            icon: LogIn,
            disabled: a.status !== "scheduled" && a.status !== "confirmed",
            onSelect: () => onCheckIn(a),
          });
        }

        if (onComplete) {
          actions.push({
            id: "complete",
            label: t("pages.appointments.markComplete"),
            icon: CheckCircle2,
            disabled:
              a.status === "completed" ||
              a.status === "cancelled" ||
              a.status === "no_show",
            onSelect: () => onComplete(a),
          });
        }

        if (onReschedule) {
          actions.push({
            id: "reschedule",
            label: t("pages.appointments.reschedule"),
            icon: Edit3,
            onSelect: () => onReschedule(a),
          });
        }

        if (onCancel) {
          actions.push(
            "separator",
            {
              id: "cancel",
              label: t("common.cancel"),
              icon: Ban,
              destructive: true,
              disabled: a.status === "completed" || a.status === "cancelled",
              onSelect: () => onCancel(a),
            },
          );
        }

        return actions.length > 0 ? <RowActions actions={actions} /> : null;
      },
    },
  ];

  return (
    <DataTable<Appointment>
      columns={columns}
      rows={appointments}
      rowKey={(a) => a.id}
      onRowClick={(a) => router.push(routes.appointments.detail(a.id))}
      isLoading={isLoading}
      page={page}
      pageSize={pageSize}
      total={total}
      totalIsEstimated={totalIsEstimated}
      onPageChange={onPageChange}
      onPageSizeChange={onPageSizeChange}
      error={error}
      emptyTitle={t("pages.appointments.noMatches")}
      emptyDescription={t("pages.appointments.noMatchesDesc")}
      emptyAction={emptyAction}
    />
  );
}
