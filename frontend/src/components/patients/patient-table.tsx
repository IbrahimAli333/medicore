"use client";

import { Archive, CalendarPlus, Edit3, Eye, LogIn, RotateCcw } from "lucide-react";
import { useRouter } from "next/navigation";
import { type ReactNode } from "react";

import { type Column, DataTable } from "@/components/shared/data-table";
import { RowActions, type RowAction } from "@/components/shared/row-actions";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { formatDate, initials } from "@/lib/utils/format";
import { sexLabelKey } from "@/lib/utils/patient";
import { type Patient } from "@/types/patient";

import { PatientStatusBadge } from "./patient-status-badge";

interface PatientTableProps {
  patients: Patient[];
  isLoading?: boolean;
  page: number;
  pageSize: number;
  total: number;
  onPageChange: (page: number) => void;
  onPageSizeChange?: (pageSize: number) => void;
  error?: { message: string; onRetry?: () => void } | null;
  emptyAction?: ReactNode;
  onScheduleAppointment?: (p: Patient) => void;
  onCheckIn?: (p: Patient) => void;
  onEdit?: (p: Patient) => void;
  onArchive?: (p: Patient) => void;
  onReactivate?: (p: Patient) => void;
  lifecycleActionPending?: boolean;
}

export function PatientTable({
  patients,
  isLoading,
  page,
  pageSize,
  total,
  onPageChange,
  onPageSizeChange,
  error,
  emptyAction,
  onScheduleAppointment,
  onCheckIn,
  onEdit,
  onArchive,
  onReactivate,
  lifecycleActionPending,
}: PatientTableProps) {
  const { t } = useI18n();
  const router = useRouter();

  const columns: Column<Patient>[] = [
    {
      key: "name",
      header: t("common.patient"),
      cell: (p) => (
        <div className="flex items-center gap-3">
          <Avatar className="h-8 w-8">
            <AvatarFallback className="bg-primary/15 text-primary text-xs">
              {initials(`${p.firstName} ${p.lastName}`)}
            </AvatarFallback>
          </Avatar>
          <div className="flex flex-col">
            <span className="font-medium">
              {p.firstName} {p.lastName}
            </span>
            <span className="text-xs text-muted-foreground">
              {t("common.mrn")} {p.mrn} · {t(sexLabelKey(p.sex))}
            </span>
          </div>
        </div>
      ),
    },
    {
      key: "dob",
      header: t("common.dob"),
      cell: (p) => (
        <span className="text-sm">
          {formatDate(p.dateOfBirth)}
        </span>
      ),
    },
    {
      key: "primaryInsurance",
      header: t("common.insurance"),
      cell: (p) => (
        <span className="text-sm text-muted-foreground">
          {p.primaryInsurance ?? "—"}
        </span>
      ),
    },
    {
      key: "lastVisit",
      header: t("pages.patients.lastVisit"),
      cell: (p) => (
        <span className="text-sm text-muted-foreground">
          {formatDate(p.lastVisitAt)}
        </span>
      ),
    },
    {
      key: "status",
      header: t("common.status"),
      cell: (p) => <PatientStatusBadge status={p.status} />,
      width: "120px",
    },
    {
      key: "actions",
      header: "",
      width: "60px",
      className: "text-right",
      cell: (p) => {
        const actions: (RowAction | "separator")[] = [
          {
            id: "view",
            label: t("pages.patients.viewRecord"),
            icon: Eye,
            onSelect: () => router.push(routes.patients.detail(p.id)),
          },
        ];

        if (onCheckIn) {
          actions.push({
            id: "checkIn",
            label: t("pages.reception.checkIn"),
            icon: LogIn,
            onSelect: () => onCheckIn(p),
          });
        }

        if (onScheduleAppointment) {
          actions.push({
            id: "schedule",
            label: t("pages.patients.scheduleAppointment"),
            icon: CalendarPlus,
            onSelect: () => onScheduleAppointment(p),
          });
        }

        if (onEdit) {
          actions.push({ id: "edit", label: t("pages.patients.openChart"), icon: Edit3, onSelect: () => onEdit(p) });
        }

        if (p.status === "inactive" && onReactivate) {
          actions.push(
            "separator",
            {
              id: "reactivate",
              label: t("pages.patients.reactivate"),
              icon: RotateCcw,
              disabled: lifecycleActionPending,
              onSelect: () => onReactivate(p),
            },
          );
        } else if (p.status !== "inactive" && onArchive) {
          actions.push(
            "separator",
            {
              id: "archive",
              label: t("pages.patients.archive"),
              icon: Archive,
              destructive: true,
              disabled: lifecycleActionPending,
              onSelect: () => onArchive(p),
            },
          );
        }

        return <RowActions actions={actions} />;
      },
    },
  ];

  return (
    <DataTable<Patient>
      columns={columns}
      rows={patients}
      rowKey={(p) => p.id}
      onRowClick={(p) => router.push(routes.patients.detail(p.id))}
      isLoading={isLoading}
      page={page}
      pageSize={pageSize}
      total={total}
      onPageChange={onPageChange}
      onPageSizeChange={onPageSizeChange}
      error={error}
      emptyTitle={t("pages.patients.noPatients")}
      emptyDescription={t("pages.patients.noPatientsDesc")}
      emptyAction={emptyAction}
    />
  );
}
