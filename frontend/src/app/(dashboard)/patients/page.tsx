"use client";

import { UserPlus } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { PatientTable } from "@/components/patients/patient-table";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { useDebounce } from "@/lib/hooks/use-debounce";
import { useKeyboardShortcut } from "@/lib/hooks/use-keyboard-shortcut";
import { useLocalStorage } from "@/lib/hooks/use-local-storage";
import { useArchivePatient, usePatients, useReactivatePatient } from "@/lib/hooks/use-patients";
import { useAuthStore } from "@/store/auth-store";

export default function PatientsPage() {
  const { t } = useI18n();
  const router = useRouter();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("all");
  const [sex, setSex] = useState("all");
  const [insured, setInsured] = useState("all");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useLocalStorage<number>("patients:pageSize", 25);
  const userRole = useAuthStore((s) => s.user?.role);
  const canManagePatients = hasCapability(userRole, "PATIENTS_MANAGE");
  const canManageAppointments = hasCapability(userRole, "APPOINTMENTS_MANAGE");
  const debouncedSearch = useDebounce(search, 200);
  const archivePatient = useArchivePatient();
  const reactivatePatient = useReactivatePatient();

  const patientsQuery = usePatients({
    page,
    pageSize,
    search: debouncedSearch || undefined,
    status: status === "all" ? undefined : status as never,
    sex: sex === "all" ? undefined : sex as never,
    insured: insured === "all" ? undefined : insured as never,
    includeArchived: canManagePatients && status === "inactive" ? true : undefined,
  });

  useKeyboardShortcut("mod+n", (e) => {
    e.preventDefault();
    if (canManagePatients) router.push(routes.patients.new);
  });

  useEffect(() => {
    setPage(1);
  }, [debouncedSearch, status, sex, insured, pageSize]);

  async function archivePatientRecord(patient: { id: string; firstName: string; lastName: string }) {
    try {
      const archived = await archivePatient.mutateAsync(patient.id);
      toast.success(t("pages.patients.archivedToast"), {
        description: `${archived.firstName} ${archived.lastName}`,
      });
    } catch (error) {
      toast.error(t("pages.patients.archiveFailed"), {
        description: getApiErrorMessage(error),
      });
    }
  }

  async function reactivatePatientRecord(patient: { id: string; firstName: string; lastName: string }) {
    try {
      const reactivated = await reactivatePatient.mutateAsync(patient.id);
      toast.success(t("pages.patients.reactivatedToast"), {
        description: `${reactivated.firstName} ${reactivated.lastName}`,
      });
    } catch (error) {
      toast.error(t("pages.patients.reactivateFailed"), {
        description: getApiErrorMessage(error),
      });
    }
  }

  return (
    <>
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("pages.patients.title") }]} />
      <PageHeader
        title={t("pages.patients.title")}
        description={t("pages.patients.description")}
        actions={
          canManagePatients ? (
            <Button asChild>
              <Link href={routes.patients.new}>
                <UserPlus className="h-4 w-4" /> {t("pages.patients.new")}
                <span className="ml-1 hidden text-[10px] font-mono text-primary-foreground/70 sm:inline">
                  ⌘N
                </span>
              </Link>
            </Button>
          ) : null
        }
      />

      <FilterBar
        sticky
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder={t("pages.patients.search")}
        values={{ status, sex, insured }}
        onChange={(id, v) => {
          if (id === "status") setStatus(v);
          if (id === "sex") setSex(v);
          if (id === "insured") setInsured(v);
        }}
        onReset={() => {
          setSearch("");
          setStatus("all");
          setSex("all");
          setInsured("all");
        }}
        filters={[
          {
            id: "status",
            label: t("common.status"),
            options: [
              { value: "active", label: t("common.active") },
              { value: "inactive", label: t("common.inactive") },
              { value: "deceased", label: t("common.deceased") },
              { value: "merged", label: t("common.merged") },
            ],
          },
          {
            id: "sex",
            label: t("common.sex"),
            options: [
              { value: "female", label: t("common.female") },
              { value: "male", label: t("common.male") },
              { value: "other", label: t("common.other") },
              { value: "unknown", label: t("common.unknown") },
            ],
          },
          {
            id: "insured",
            label: t("common.insurance"),
            options: [
              { value: "insured", label: t("common.insured") },
              { value: "self_pay", label: t("common.selfPay") },
            ],
          },
        ]}
      />

      <PatientTable
        patients={patientsQuery.data?.data ?? []}
        isLoading={patientsQuery.isLoading}
        page={page}
        pageSize={pageSize}
        total={patientsQuery.data?.total ?? 0}
        onPageChange={setPage}
        onPageSizeChange={setPageSize}
        error={
          patientsQuery.isError
            ? { message: getApiErrorMessage(patientsQuery.error), onRetry: () => patientsQuery.refetch() }
            : null
        }
        emptyAction={
          canManagePatients ? (
            <Button size="sm" asChild>
              <Link href={routes.patients.new}>
                <UserPlus className="h-4 w-4" /> {t("pages.patients.new")}
              </Link>
            </Button>
          ) : null
        }
        onCheckIn={
          canManageAppointments
            ? (p) => router.push(`${routes.checkIn}?patientId=${p.id}`)
            : undefined
        }
        onScheduleAppointment={
          canManageAppointments
            ? (p) => router.push(`${routes.appointments.new}?patientId=${p.id}&patient=${encodeURIComponent(`${p.firstName} ${p.lastName}`)}`)
            : undefined
        }
        onEdit={canManagePatients ? (p) => router.push(routes.patients.detail(p.id)) : undefined}
        onArchive={
          canManagePatients
            ? archivePatientRecord
            : undefined
        }
        onReactivate={
          canManagePatients
            ? reactivatePatientRecord
            : undefined
        }
        lifecycleActionPending={archivePatient.isPending || reactivatePatient.isPending}
      />
    </>
  );
}
