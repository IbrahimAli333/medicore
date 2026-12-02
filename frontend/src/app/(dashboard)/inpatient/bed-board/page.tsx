"use client";

import { ArrowLeftRight, RotateCcw } from "lucide-react";
import Link from "next/link";
import * as React from "react";

import { CapabilityGate } from "@/components/auth/capability-gate";
import { InpatientBedBoard } from "@/components/inpatient/bed-board";
import { TransferWorkflowDialog } from "@/components/inpatient/workflow-dialogs";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { ErrorState } from "@/components/shared/error-state";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import {
  useInpatientAdmissions,
  useInpatientBedBoard,
  useInpatientBeds,
  useInpatientWards,
  useTransferInpatientAdmission,
  useUpdateInpatientBed,
} from "@/lib/hooks/use-inpatient";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import { type BedBoardBed } from "@/types/inpatient";

export default function InpatientBedBoardPage() {
  const { t } = useI18n();
  const role = useAuthStore((state) => state.user?.role);
  const canManage = hasCapability(role, "INPATIENT_MANAGE");
  const [filters, setFilters, resetFilters] = useUrlState({ ward: "all" });
  const [selectedBed, setSelectedBed] = React.useState<BedBoardBed | null>(null);
  const [actionLoadingId, setActionLoadingId] = React.useState<string | null>(null);

  const wardId = filters.ward === "all" ? undefined : filters.ward;
  const boardQuery = useInpatientBedBoard({ wardId });
  const wardsQuery = useInpatientWards({ pageSize: 200, isActive: true });
  const bedsQuery = useInpatientBeds({ pageSize: 200, availableOnly: true });
  const admissionsQuery = useInpatientAdmissions({ pageSize: 200 });
  const transferAdmission = useTransferInpatientAdmission();
  const updateBed = useUpdateInpatientBed();

  async function transferToBed(admissionId: string, payload: Parameters<typeof transferAdmission.mutateAsync>[0]["payload"]) {
    try {
      await transferAdmission.mutateAsync({ id: admissionId, payload });
      toastSaved(t("pages.inpatient.transferCompleted"));
      setSelectedBed(null);
    } catch (error) {
      toastError(t("pages.inpatient.transferError"), getApiErrorMessage(error));
    }
  }

  async function updateBedStatus(bed: BedBoardBed, status: "available" | "out_of_service") {
    setActionLoadingId(bed.id);
    try {
      await updateBed.mutateAsync({
        id: bed.id,
        payload: {
          status,
          lastCleanedAt: status === "available" ? new Date().toISOString() : undefined,
          outOfServiceReason: status === "out_of_service" ? t("pages.inpatient.outOfServiceFromBoard") : undefined,
        },
      });
      toastSaved(status === "available" ? t("pages.inpatient.bedAvailable") : t("pages.inpatient.bedOutOfService"));
      boardQuery.refetch();
    } catch (error) {
      toastError(t("pages.inpatient.bedUpdateError"), getApiErrorMessage(error));
    } finally {
      setActionLoadingId(null);
    }
  }

  const activeAdmissions = (admissionsQuery.data?.data ?? []).filter((admission) =>
    ["pending", "admitted", "transferred"].includes(admission.status),
  );

  return (
    <CapabilityGate capability="INPATIENT_VIEW">
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("pages.inpatient.title"), href: routes.inpatient.list }, { label: t("pages.inpatient.bedBoard") }]} />
      <PageHeader
        title={t("pages.inpatient.bedBoard")}
        description={t("pages.inpatient.bedBoardDesc")}
        actions={
          <>
            <Button asChild variant="outline"><Link href={routes.inpatient.list}><RotateCcw className="h-4 w-4" /> {t("pages.inpatient.dashboard")}</Link></Button>
            <Button asChild><Link href={routes.inpatient.list}><ArrowLeftRight className="h-4 w-4" /> {t("pages.inpatient.transferQueue")}</Link></Button>
          </>
        }
      />

      <FilterBar
        filters={[{ id: "ward", label: t("pages.inpatient.ward"), options: (wardsQuery.data?.data ?? []).map((ward) => ({ value: ward.id, label: ward.name })) }]}
        values={filters}
        onChange={(id, value) => setFilters({ [id]: value } as never)}
        onReset={resetFilters}
      />

      {boardQuery.isError ? (
        <ErrorState title={t("pages.inpatient.loadError")} description={getApiErrorMessage(boardQuery.error)} onRetry={() => boardQuery.refetch()} />
      ) : (
        <InpatientBedBoard
          wards={boardQuery.data ?? []}
          onTransfer={canManage ? setSelectedBed : undefined}
          onMarkAvailable={canManage ? (bed) => updateBedStatus(bed, "available") : undefined}
          onOutOfService={canManage ? (bed) => updateBedStatus(bed, "out_of_service") : undefined}
          actionLoadingId={actionLoadingId}
        />
      )}

      <TransferWorkflowDialog
        open={Boolean(selectedBed)}
        onOpenChange={(open) => !open && setSelectedBed(null)}
        admissions={activeAdmissions}
        beds={bedsQuery.data?.data ?? []}
        fixedBedId={selectedBed?.id}
        loading={transferAdmission.isPending}
        onConfirm={transferToBed}
      />
    </CapabilityGate>
  );
}
