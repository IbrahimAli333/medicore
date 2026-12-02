"use client";

import {
  AlertTriangle,
  ArrowLeft,
  Ban,
  CheckCircle2,
  ClipboardList,
  PackageCheck,
  RotateCcw,
  ShieldCheck,
  Stethoscope,
  Syringe,
} from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import * as React from "react";

import { AdministrationDialog } from "@/components/pharmacy/administration-dialog";
import { CancelOrderDialog } from "@/components/pharmacy/cancel-order-dialog";
import { DispenseDialog } from "@/components/pharmacy/dispense-dialog";
import { MedicationWarningPanel } from "@/components/pharmacy/medication-warning-panel";
import {
  AdministrationStatusBadge,
  AllergyChip,
  ControlledSubstanceBadge,
  HighAlertMedicationBadge,
  MedicationOrderStatusBadge,
  MedicationPriorityBadge,
  MedicationWarningBadge,
} from "@/components/pharmacy/pharmacy-badges";
import { PatientMedicationHistory } from "@/components/pharmacy/patient-medication-history";
import { PharmacyTimeline } from "@/components/pharmacy/pharmacy-timeline";
import { WarningAckDialog } from "@/components/pharmacy/warning-ack-dialog";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { PatientBanner } from "@/components/patients/patient-banner";
import { DataTable, type Column } from "@/components/shared/data-table";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import {
  useAcknowledgePharmacyWarning,
  useAdministerPharmacyOrder,
  useCancelPharmacyOrder,
  useDispensePharmacyOrder,
  usePharmacyOrder,
  useRefillPharmacyOrder,
  useStartPharmacyDispense,
  useVerifyPharmacyOrder,
} from "@/lib/hooks/use-pharmacy";
import { usePatient } from "@/lib/hooks/use-patients";
import { formatDateTime, formatRelative } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import {
  type MedicationAdministration,
  type MedicationDispense,
  type MedicationWarning,
  type PharmacyAdministrationPayload,
  type PharmacyDispensePayload,
  type PharmacyWarningAckPayload,
} from "@/types/pharmacy";

const dispenseColumns: Column<MedicationDispense>[] = [
  {
    key: "fill",
    header: "Fill",
    width: "70px",
    cell: (row) => <span className="font-mono text-sm tabular-nums">{row.fillNumber}</span>,
  },
  { key: "quantity", header: "Quantity", cell: (row) => <span className="text-sm">{row.quantityDispensed}</span> },
  {
    key: "days",
    header: "Days",
    responsive: "md",
    cell: (row) => <span className="text-sm tabular-nums">{row.daysSupply ?? "—"}</span>,
  },
  {
    key: "lot",
    header: "Lot · exp",
    responsive: "lg",
    cell: (row) => (
      <span className="text-sm">
        {row.lotNumber ?? "—"}
        {row.expirationDate ? ` · ${formatDateTime(row.expirationDate, "MMM yyyy")}` : ""}
      </span>
    ),
  },
  {
    key: "at",
    header: "Dispensed",
    cell: (row) => (
      <span className="text-xs" title={formatDateTime(row.dispensedAt)}>
        {formatRelative(row.dispensedAt)}
      </span>
    ),
  },
  {
    key: "by",
    header: "By",
    responsive: "lg",
    cell: (row) => <span className="text-sm">{row.dispensedByName ?? "—"}</span>,
  },
  {
    key: "notes",
    header: "Notes",
    responsive: "lg",
    cell: (row) => <span className="line-clamp-1 text-xs text-muted-foreground">{row.notes ?? "—"}</span>,
  },
];

const marColumns: Column<MedicationAdministration>[] = [
  {
    key: "status",
    header: "Status",
    width: "110px",
    cell: (row) => <AdministrationStatusBadge status={row.status} />,
  },
  { key: "dose", header: "Dose", cell: (row) => <span className="text-sm font-medium">{row.doseGiven}</span> },
  {
    key: "route",
    header: "Route · site",
    responsive: "md",
    cell: (row) => (
      <span className="text-sm">
        {row.route}
        {row.site ? ` · ${row.site}` : ""}
      </span>
    ),
  },
  {
    key: "at",
    header: "Administered",
    cell: (row) => (
      <span className="text-xs" title={formatDateTime(row.administeredAt)}>
        {formatRelative(row.administeredAt)}
      </span>
    ),
  },
  {
    key: "by",
    header: "By",
    responsive: "lg",
    cell: (row) => <span className="text-sm">{row.administeredByName ?? "—"}</span>,
  },
  {
    key: "response",
    header: "Response",
    responsive: "lg",
    cell: (row) => <span className="line-clamp-1 text-xs text-muted-foreground">{row.patientResponse ?? "—"}</span>,
  },
];

export default function PharmacyOrderDetailPage() {
  const { t } = useI18n();
  const params = useParams<{ id: string }>();
  const userRole = useAuthStore((state) => state.user?.role);
  const canManage = hasCapability(userRole, "PHARMACY_MANAGE");
  const orderQuery = usePharmacyOrder(params.id);
  const order = orderQuery.data;
  const patientQuery = usePatient(order?.patientId ?? "");
  const verifyOrder = useVerifyPharmacyOrder();
  const startDispense = useStartPharmacyDispense();
  const dispenseOrder = useDispensePharmacyOrder();
  const refillOrder = useRefillPharmacyOrder();
  const administerOrder = useAdministerPharmacyOrder();
  const acknowledgeWarning = useAcknowledgePharmacyWarning();
  const cancelOrder = useCancelPharmacyOrder();
  const [dispenseOpen, setDispenseOpen] = React.useState(false);
  const [refillOpen, setRefillOpen] = React.useState(false);
  const [adminOpen, setAdminOpen] = React.useState(false);
  const [cancelOpen, setCancelOpen] = React.useState(false);
  const [ackTarget, setAckTarget] = React.useState<MedicationWarning | null>(null);

  if (orderQuery.isError) {
    return (
      <ErrorState
        title="Medication order not found"
        description={getApiErrorMessage(orderQuery.error)}
        onRetry={() => orderQuery.refetch()}
      />
    );
  }
  if (orderQuery.isLoading || !order) return <Skeleton className="h-96" />;

  // Snapshot the narrowed order so async callbacks below keep the type.
  const current = order;
  const openWarnings = current.warnings.filter((warning) => !warning.acknowledgedAt);
  const criticalOpenWarnings = openWarnings.filter((warning) => warning.severity === "critical");

  async function runWorkflow(action: "verify" | "start_dispense") {
    try {
      if (action === "verify") await verifyOrder.mutateAsync({ id: current.id });
      if (action === "start_dispense") await startDispense.mutateAsync({ id: current.id });
      toastSaved(`Updated ${current.orderNumber}`);
    } catch (error) {
      toastError("Couldn't update pharmacy workflow", getApiErrorMessage(error));
    }
  }

  async function submitDispense(payload: PharmacyDispensePayload, refill = false) {
    try {
      if (refill) {
        await refillOrder.mutateAsync({ id: current.id, payload });
      } else {
        await dispenseOrder.mutateAsync({ id: current.id, payload });
      }
      toastSaved(`${refill ? "Refilled" : "Dispensed"} ${current.orderNumber}`);
      setDispenseOpen(false);
      setRefillOpen(false);
    } catch (error) {
      toastError("Couldn't record dispense", getApiErrorMessage(error));
    }
  }

  async function submitAdministration(payload: PharmacyAdministrationPayload) {
    try {
      await administerOrder.mutateAsync({ id: current.id, payload });
      toastSaved(
        `Recorded ${payload.status === "administered" ? "MAR" : `as ${payload.status}`} · ${current.orderNumber}`,
      );
      setAdminOpen(false);
    } catch (error) {
      toastError("Couldn't record MAR", getApiErrorMessage(error));
    }
  }

  async function submitAck(payload: PharmacyWarningAckPayload) {
    if (!ackTarget) return;
    try {
      await acknowledgeWarning.mutateAsync({ id: ackTarget.id, payload });
      toastSaved("Warning acknowledged");
      setAckTarget(null);
    } catch (error) {
      toastError("Couldn't acknowledge warning", getApiErrorMessage(error));
    }
  }

  async function confirmCancel(reason: string) {
    try {
      await cancelOrder.mutateAsync({ id: current.id, reason });
      toastSaved(`Cancelled ${current.orderNumber}`);
      setCancelOpen(false);
    } catch (error) {
      toastError("Couldn't cancel medication order", getApiErrorMessage(error));
    }
  }

  return (
    <>
      <Breadcrumbs
        items={[
          { label: "Home", href: routes.dashboard },
          { label: "Pharmacy", href: routes.pharmacy.list },
          { label: "Orders", href: routes.pharmacy.orders },
          { label: current.orderNumber },
        ]}
      />
      <PageHeader
        title={`${current.orderNumber} · ${current.medicationName}`}
        description={`${current.dose}${current.doseUnit ? ` ${current.doseUnit}` : ""} · ${current.frequency} · ${current.route}`}
        actions={
          <div className="flex flex-wrap gap-2">
            <MedicationPriorityBadge priority={current.priority} />
            <MedicationOrderStatusBadge status={current.status} />
            <Button asChild variant="outline" size="sm">
              <Link href={routes.pharmacy.orders}>
                <ArrowLeft className="h-4 w-4" /> Back
              </Link>
            </Button>
            {canManage && current.status === "ordered" ? (
              <Button onClick={() => runWorkflow("verify")} loading={verifyOrder.isPending}>
                <ShieldCheck className="h-4 w-4" /> Verify
              </Button>
            ) : null}
            {canManage && current.status === "verified" ? (
              <Button onClick={() => runWorkflow("start_dispense")} loading={startDispense.isPending}>
                <PackageCheck className="h-4 w-4" /> Start dispense
              </Button>
            ) : null}
            {canManage && (current.status === "verified" || current.status === "dispensing") ? (
              <Button onClick={() => setDispenseOpen(true)}>
                <CheckCircle2 className="h-4 w-4" /> Dispense
              </Button>
            ) : null}
            {canManage && current.refillsRemaining > 0 && current.status !== "cancelled" && current.status !== "expired" ? (
              <Button variant="outline" onClick={() => setRefillOpen(true)}>
                <RotateCcw className="h-4 w-4" /> Refill
              </Button>
            ) : null}
            {canManage && current.status === "dispensed" ? (
              <Button onClick={() => setAdminOpen(true)}>
                <Syringe className="h-4 w-4" /> Record MAR
              </Button>
            ) : null}
            {canManage && !["administered", "cancelled", "expired"].includes(current.status) ? (
              <Button
                variant="outline"
                size="sm"
                className="text-destructive hover:text-destructive"
                onClick={() => setCancelOpen(true)}
              >
                <Ban className="h-4 w-4" /> Cancel
              </Button>
            ) : null}
          </div>
        }
      />

      {patientQuery.data ? (
        <PatientBanner
          patient={patientQuery.data}
          status={
            criticalOpenWarnings.length > 0
              ? { label: "Critical warning", tone: "destructive" }
              : current.priority === "stat"
              ? { label: "STAT order", tone: "warning" }
              : undefined
          }
        />
      ) : null}

      {criticalOpenWarnings.length > 0 ? (
        <Card className="border-2 border-destructive/50 bg-destructive/5">
          <CardContent className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center">
            <div className="flex items-start gap-3">
              <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-destructive/15 text-destructive ring-2 ring-destructive/30">
                <AlertTriangle className="h-4 w-4" />
              </span>
              <div>
                <p className="text-sm font-semibold text-destructive">
                  {criticalOpenWarnings.length} critical warning
                  {criticalOpenWarnings.length === 1 ? "" : "s"} on this order
                </p>
                <p className="text-xs text-muted-foreground">
                  Acknowledge with a written note before continuing dispense or administration.
                </p>
              </div>
            </div>
            <div className="ml-auto flex flex-wrap gap-2">
              {criticalOpenWarnings.map((warning) => (
                <Button
                  key={warning.id}
                  size="sm"
                  variant="outline"
                  className="border-destructive/40 text-destructive hover:bg-destructive/10"
                  onClick={() => setAckTarget(warning)}
                >
                  <MedicationWarningBadge severity="critical" type={warning.warningType} compact />
                  <span className="ml-1 max-w-[260px] truncate">{warning.message}</span>
                </Button>
              ))}
            </div>
          </CardContent>
        </Card>
      ) : null}

      <PharmacyTimeline order={current} />

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <div className="space-y-4">
          <Card>
            <CardHeader className="pb-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <ClipboardList className="h-4 w-4 text-muted-foreground" />
                    Order detail
                  </CardTitle>
                  <CardDescription>Prescribed by {current.prescribingProviderName}</CardDescription>
                </div>
                <div className="flex flex-wrap items-center gap-1.5">
                  <AllergyChip allergies={current.patientAllergies} />
                  {current.controlledSubstance ? (
                    <ControlledSubstanceBadge schedule={current.controlledSchedule} />
                  ) : null}
                  {current.highAlert ? <HighAlertMedicationBadge /> : null}
                </div>
              </div>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              <Info label="Ordered" value={formatDateTime(current.orderedAt)} />
              <Info label="Start" value={current.startAt ? formatDateTime(current.startAt) : "—"} />
              <Info label="Next due" value={current.nextDueAt ? formatDateTime(current.nextDueAt) : "—"} />
              <Info label="Expires" value={current.expiresAt ? formatDateTime(current.expiresAt) : "—"} />
              <Info label="Quantity" value={current.quantity ?? "—"} />
              <Info
                label="Refills"
                value={`${current.refillsRemaining} of ${current.refillsAllowed} remaining`}
              />
              {current.diagnosis ? <Info label="Indication" value={current.diagnosis} /> : null}
              <Info
                label="Visit"
                value={
                  current.visitId ? (
                    <Link
                      href={routes.visits.detail(current.visitId)}
                      className="font-mono text-xs hover:underline"
                    >
                      {current.encounterNumber ?? current.visitId}
                    </Link>
                  ) : (
                    "—"
                  )
                }
              />
              <Info label="Department" value={current.departmentName ?? "—"} />
              <div className="sm:col-span-2 xl:col-span-3">
                <p className="text-[10px] uppercase tracking-widest text-muted-foreground">Instructions</p>
                <p className="mt-1 text-sm">{current.instructions ?? "—"}</p>
              </div>
            </CardContent>
          </Card>

          <MedicationWarningPanel
            warnings={current.warnings}
            canManage={canManage}
            loadingId={acknowledgeWarning.isPending ? acknowledgeWarning.variables?.id : undefined}
            onAcknowledge={(warning) => setAckTarget(warning)}
          />

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-base">Dispense history</CardTitle>
              <CardDescription>Every fill with lot, expiration, and dispensing pharmacist.</CardDescription>
            </CardHeader>
            <CardContent>
              <DataTable
                columns={dispenseColumns}
                rows={current.dispenses}
                rowKey={(row) => row.id}
                density="compact"
                emptyTitle="No dispenses recorded"
                emptyDescription="A dispense entry is created the first time the medication is filled."
              />
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-base">MAR administrations</CardTitle>
              <CardDescription>Every dose given, held, refused, or missed.</CardDescription>
            </CardHeader>
            <CardContent>
              <DataTable
                columns={marColumns}
                rows={current.administrations}
                rowKey={(row) => row.id}
                density="compact"
                emptyTitle="No administrations recorded"
                emptyDescription="Nurses log every dose here through the MAR or the order detail."
              />
            </CardContent>
          </Card>
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2 text-base">
                <Stethoscope className="h-4 w-4 text-muted-foreground" />
                Quick actions
              </CardTitle>
              <CardDescription>Open chart, prior encounter, or full medication history.</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-2">
              <Button asChild variant="outline" size="sm">
                <Link href={routes.patients.chart(current.patientId, { tab: "medications", returnTo: routes.pharmacy.orders })}>
                  {t("patientChart.actions.openChart")}
                </Link>
              </Button>
              {current.visitId ? (
                <Button asChild variant="outline" size="sm">
                  <Link href={routes.visits.detail(current.visitId)}>
                    Open encounter {current.encounterNumber ?? ""}
                  </Link>
                </Button>
              ) : null}
              <Button asChild variant="outline" size="sm">
                <Link href={`${routes.pharmacy.orders}?patientId=${current.patientId}`}>
                  Filter queue to this patient
                </Link>
              </Button>
            </CardContent>
          </Card>

          <PatientMedicationHistory patientId={current.patientId} currentOrderId={current.id} />
        </div>
      </div>

      <DispenseDialog
        open={dispenseOpen}
        onOpenChange={setDispenseOpen}
        order={current}
        loading={dispenseOrder.isPending}
        onConfirm={(payload) => submitDispense(payload)}
      />
      <DispenseDialog
        open={refillOpen}
        onOpenChange={setRefillOpen}
        order={current}
        refill
        loading={refillOrder.isPending}
        onConfirm={(payload) => submitDispense(payload, true)}
      />
      <AdministrationDialog
        open={adminOpen}
        onOpenChange={setAdminOpen}
        order={current}
        loading={administerOrder.isPending}
        onConfirm={submitAdministration}
      />
      <CancelOrderDialog
        open={cancelOpen}
        onOpenChange={setCancelOpen}
        order={current}
        loading={cancelOrder.isPending}
        onConfirm={confirmCancel}
      />
      <WarningAckDialog
        open={Boolean(ackTarget)}
        onOpenChange={(open) => !open && setAckTarget(null)}
        warning={ackTarget}
        patientName={current.patientName}
        medicationName={current.medicationName}
        loading={acknowledgeWarning.isPending}
        onConfirm={submitAck}
      />
    </>
  );
}

function Info({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div>
      <p className="text-[10px] uppercase tracking-widest text-muted-foreground">{label}</p>
      <div className="mt-1 text-sm">{value}</div>
    </div>
  );
}
