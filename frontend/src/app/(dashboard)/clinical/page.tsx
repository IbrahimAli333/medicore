"use client";

import { ClipboardCheck, FileSignature, NotebookPen, Pill, Stethoscope } from "lucide-react";
import Link from "next/link";
import * as React from "react";

import {
  CarePlanStatusBadge,
  ClinicalCriticalBadge,
  ClinicalNoteStatusBadge,
  ClinicalNoteTypeBadge,
  ClinicalOrderStatusBadge,
  ClinicalOrderTypeBadge,
  ClinicalPriorityBadge,
  DischargeDispositionBadge,
} from "@/components/clinical/clinical-badges";
import {
  CarePlanDialog,
  ClinicalNoteDialog,
  ClinicalOrderActionDialog,
  ClinicalOrderDialog,
  DischargeSummaryDialog,
} from "@/components/clinical/clinical-workflow-dialogs";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { StatCard } from "@/components/dashboard/stat-card";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import {
  useClinicalCarePlans,
  useClinicalConsultationQueue,
  useClinicalDashboard,
  useClinicalDischargeSummaries,
  useClinicalNotes,
  useClinicalOrderAction,
  useClinicalOrderQueue,
  useCreateClinicalCarePlan,
  useCreateClinicalNote,
  useCreateClinicalOrder,
  useCreateDischargeSummary,
  useSignClinicalNote,
  useSignDischargeSummary,
} from "@/lib/hooks/use-clinical";
import { usePatients } from "@/lib/hooks/use-patients";
import { formatRelative } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import { type CarePlan, type ClinicalNote, type ClinicalOrder, type DischargeSummary } from "@/types/clinical";

export default function ClinicalPage() {
  const { t } = useI18n();
  const role = useAuthStore((state) => state.user?.role);
  const canManage = hasCapability(role, "CLINICAL_MANAGE");
  const canSign = hasCapability(role, "CLINICAL_SIGN");
  const canViewPatients = hasCapability(role, "PATIENTS_VIEW");

  const [noteDialogOpen, setNoteDialogOpen] = React.useState(false);
  const [orderDialogOpen, setOrderDialogOpen] = React.useState(false);
  const [carePlanDialogOpen, setCarePlanDialogOpen] = React.useState(false);
  const [dischargeDialogOpen, setDischargeDialogOpen] = React.useState(false);
  const [orderAction, setOrderAction] = React.useState<{ order: ClinicalOrder; action: "acknowledge" | "start" | "complete" | "cancel" } | null>(null);

  const patientPickerOpen = noteDialogOpen || orderDialogOpen || carePlanDialogOpen || dischargeDialogOpen;
  const shouldLoadPatientPicker = canViewPatients || (canManage && patientPickerOpen);

  const dashboardQuery = useClinicalDashboard();
  const unsignedNotesQuery = useClinicalNotes({ pageSize: 20, unsignedOnly: true });
  const orderQueueQuery = useClinicalOrderQueue({ pageSize: 20 });
  const consultQueueQuery = useClinicalConsultationQueue({ pageSize: 20 });
  const carePlansQuery = useClinicalCarePlans({ pageSize: 20, status: "active" });
  const dischargeQuery = useClinicalDischargeSummaries({ pageSize: 20, status: "draft" });
  const patientsQuery = usePatients(
    { pageSize: 200, status: "active" },
    { enabled: shouldLoadPatientPicker },
  );

  const createNote = useCreateClinicalNote();
  const signNote = useSignClinicalNote();
  const createOrder = useCreateClinicalOrder();
  const orderActionMutation = useClinicalOrderAction();
  const createCarePlan = useCreateClinicalCarePlan();
  const createDischarge = useCreateDischargeSummary();
  const signDischarge = useSignDischargeSummary();

  const patients = patientsQuery.data?.data ?? [];
  const dashboard = dashboardQuery.data;

  async function runMutation<T>(action: () => Promise<T>, successKey: string, errorKey: string) {
    try {
      await action();
      toastSaved(t(successKey as never));
      return true;
    } catch (error) {
      toastError(t(errorKey as never), getApiErrorMessage(error));
      return false;
    }
  }

  return (
    <>
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("pages.clinical.title") }]} />
      <PageHeader
        title={t("pages.clinical.title")}
        description={t("pages.clinical.description")}
        actions={
          canManage ? (
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" onClick={() => setNoteDialogOpen(true)}>
                <NotebookPen className="h-4 w-4" /> {t("clinical.actions.newNote")}
              </Button>
              <Button variant="outline" onClick={() => setOrderDialogOpen(true)}>
                <Pill className="h-4 w-4" /> {t("clinical.actions.newOrder")}
              </Button>
              <Button variant="outline" onClick={() => setCarePlanDialogOpen(true)}>
                <Stethoscope className="h-4 w-4" /> {t("clinical.actions.newCarePlan")}
              </Button>
              <Button onClick={() => setDischargeDialogOpen(true)}>
                <FileSignature className="h-4 w-4" /> {t("clinical.actions.dischargePlan")}
              </Button>
            </div>
          ) : null
        }
      />

      {dashboardQuery.isError ? (
        <ErrorState description={getApiErrorMessage(dashboardQuery.error)} onRetry={() => dashboardQuery.refetch()} />
      ) : (
        <section className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-6">
          <StatCard label={t("clinical.metrics.unsignedNotes")} value={String(dashboard?.unsignedNotes ?? 0)} icon={NotebookPen} hint={t("clinical.metrics.unsignedHint")} />
          <StatCard label={t("clinical.metrics.activeOrders")} value={String(dashboard?.activeOrders ?? 0)} icon={Pill} hint={t("clinical.metrics.activeOrdersHint")} />
          <StatCard label={t("clinical.metrics.consults")} value={String(dashboard?.consultRequests ?? 0)} icon={Stethoscope} hint={t("clinical.metrics.consultsHint")} />
          <StatCard label={t("clinical.metrics.dischargePlanning")} value={String(dashboard?.dischargePlanning ?? 0)} icon={ClipboardCheck} hint={t("clinical.metrics.dischargeHint")} />
          <StatCard label={t("clinical.metrics.amendedNotes")} value={String(dashboard?.amendedNotes ?? 0)} icon={FileSignature} hint={t("clinical.metrics.amendedHint")} />
          <StatCard label={t("clinical.metrics.overdueCarePlans")} value={String(dashboard?.overdueCarePlans ?? 0)} icon={Stethoscope} hint={t("clinical.metrics.overdueHint")} />
        </section>
      )}

      <Tabs defaultValue="orders">
        <div data-testid="clinical-tabs-scroll" className="max-w-full overflow-x-auto pb-1">
          <TabsList className="w-max min-w-full justify-start">
            <TabsTrigger value="orders">{t("clinical.tabs.orders")}</TabsTrigger>
            <TabsTrigger value="consults">{t("clinical.tabs.consults")}</TabsTrigger>
            <TabsTrigger value="unsigned">{t("clinical.tabs.unsigned")}</TabsTrigger>
            <TabsTrigger value="carePlans">{t("clinical.tabs.carePlans")}</TabsTrigger>
            <TabsTrigger value="discharge">{t("clinical.tabs.discharge")}</TabsTrigger>
          </TabsList>
        </div>
        <TabsContent value="orders">
          <ClinicalOrderQueue
            orders={orderQueueQuery.data ?? []}
            loading={orderQueueQuery.isLoading}
            error={orderQueueQuery.isError ? getApiErrorMessage(orderQueueQuery.error) : undefined}
            onRetry={() => orderQueueQuery.refetch()}
            canManage={canManage}
            onAction={(order, action) => setOrderAction({ order, action })}
          />
        </TabsContent>
        <TabsContent value="consults">
          <ClinicalOrderQueue
            orders={consultQueueQuery.data ?? []}
            loading={consultQueueQuery.isLoading}
            error={consultQueueQuery.isError ? getApiErrorMessage(consultQueueQuery.error) : undefined}
            onRetry={() => consultQueueQuery.refetch()}
            canManage={canManage}
            onAction={(order, action) => setOrderAction({ order, action })}
          />
        </TabsContent>
        <TabsContent value="unsigned">
          <UnsignedNotesQueue
            notes={unsignedNotesQuery.data ?? []}
            loading={unsignedNotesQuery.isLoading}
            error={unsignedNotesQuery.isError ? getApiErrorMessage(unsignedNotesQuery.error) : undefined}
            onRetry={() => unsignedNotesQuery.refetch()}
            canSign={canSign}
            onSign={(note) => runMutation(() => signNote.mutateAsync(note.id), "clinical.toast.noteSigned", "clinical.toast.noteError")}
          />
        </TabsContent>
        <TabsContent value="carePlans">
          <CarePlanQueue
            carePlans={carePlansQuery.data ?? []}
            loading={carePlansQuery.isLoading}
            error={carePlansQuery.isError ? getApiErrorMessage(carePlansQuery.error) : undefined}
            onRetry={() => carePlansQuery.refetch()}
          />
        </TabsContent>
        <TabsContent value="discharge">
          <DischargeQueue
            summaries={dischargeQuery.data ?? []}
            loading={dischargeQuery.isLoading}
            error={dischargeQuery.isError ? getApiErrorMessage(dischargeQuery.error) : undefined}
            onRetry={() => dischargeQuery.refetch()}
            canSign={canSign}
            onSign={(summary) => runMutation(() => signDischarge.mutateAsync(summary.id), "clinical.toast.dischargeSigned", "clinical.toast.dischargeError")}
          />
        </TabsContent>
      </Tabs>

      <ClinicalNoteDialog
        open={noteDialogOpen}
        onOpenChange={setNoteDialogOpen}
        patients={patients}
        loading={createNote.isPending}
        onConfirm={async (payload) => {
          const ok = await runMutation(() => createNote.mutateAsync(payload), "clinical.toast.noteSaved", "clinical.toast.noteError");
          if (ok) setNoteDialogOpen(false);
        }}
      />
      <ClinicalOrderDialog
        open={orderDialogOpen}
        onOpenChange={setOrderDialogOpen}
        patients={patients}
        loading={createOrder.isPending}
        onConfirm={async (payload) => {
          const ok = await runMutation(() => createOrder.mutateAsync(payload), "clinical.toast.orderPlaced", "clinical.toast.orderError");
          if (ok) setOrderDialogOpen(false);
        }}
      />
      <CarePlanDialog
        open={carePlanDialogOpen}
        onOpenChange={setCarePlanDialogOpen}
        patients={patients}
        loading={createCarePlan.isPending}
        onConfirm={async (payload) => {
          const ok = await runMutation(() => createCarePlan.mutateAsync(payload), "clinical.toast.carePlanSaved", "clinical.toast.carePlanError");
          if (ok) setCarePlanDialogOpen(false);
        }}
      />
      <DischargeSummaryDialog
        open={dischargeDialogOpen}
        onOpenChange={setDischargeDialogOpen}
        patients={patients}
        loading={createDischarge.isPending}
        onConfirm={async (payload) => {
          const ok = await runMutation(() => createDischarge.mutateAsync(payload), "clinical.toast.dischargeSaved", "clinical.toast.dischargeError");
          if (ok) setDischargeDialogOpen(false);
        }}
      />
      <ClinicalOrderActionDialog
        open={Boolean(orderAction)}
        onOpenChange={(open) => !open && setOrderAction(null)}
        action={orderAction?.action ?? "acknowledge"}
        loading={orderActionMutation.isPending}
        onConfirm={async (payload) => {
          if (!orderAction) return;
          const ok = await runMutation(
            () => orderActionMutation.mutateAsync({ id: orderAction.order.id, action: orderAction.action, payload }),
            "clinical.toast.orderUpdated",
            "clinical.toast.orderError",
          );
          if (ok) setOrderAction(null);
        }}
      />
    </>
  );
}

function ClinicalOrderQueue({
  orders,
  loading,
  error,
  onRetry,
  canManage,
  onAction,
}: {
  orders: ClinicalOrder[];
  loading: boolean;
  error?: string;
  onRetry: () => void;
  canManage: boolean;
  onAction: (order: ClinicalOrder, action: "acknowledge" | "start" | "complete" | "cancel") => void;
}) {
  const { t } = useI18n();
  if (error) return <ErrorState description={error} onRetry={onRetry} />;
  if (loading) return <QueueSkeleton />;
  if (orders.length === 0) return <EmptyState title={t("clinical.empty.orders")} description={t("clinical.empty.ordersDesc")} />;
  return (
    <div className="grid gap-3">
      {orders.map((order) => (
        <Card key={order.id}>
          <CardContent className="flex flex-col gap-3 p-4 md:flex-row md:items-center">
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <ClinicalPriorityBadge priority={order.priority} />
                <ClinicalOrderTypeBadge type={order.orderType} />
                <ClinicalOrderStatusBadge status={order.status} />
              </div>
              <Link href={routes.patients.detail(order.patientId)} className="mt-2 block font-medium hover:underline">{order.title}</Link>
              <p className="text-xs text-muted-foreground">{order.orderNumber} · {order.orderingProvider?.fullName ?? "-"} · {formatRelative(order.createdAt)}</p>
            </div>
            {canManage && !["completed", "cancelled"].includes(order.status) ? (
              <div className="flex flex-wrap gap-1">
                {order.status === "ordered" ? <Button size="sm" variant="outline" onClick={() => onAction(order, "acknowledge")}>{t("clinical.actions.order.acknowledge")}</Button> : null}
                {order.status === "acknowledged" ? <Button size="sm" variant="outline" onClick={() => onAction(order, "start")}>{t("clinical.actions.order.start")}</Button> : null}
                {order.status === "acknowledged" || order.status === "in_progress" ? <Button size="sm" onClick={() => onAction(order, "complete")}>{t("clinical.actions.order.complete")}</Button> : null}
                <Button size="sm" variant="ghost" onClick={() => onAction(order, "cancel")}>{t("common.cancel")}</Button>
              </div>
            ) : null}
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

function UnsignedNotesQueue({ notes, loading, error, onRetry, canSign, onSign }: { notes: ClinicalNote[]; loading: boolean; error?: string; onRetry: () => void; canSign: boolean; onSign: (note: ClinicalNote) => void }) {
  const { t } = useI18n();
  if (error) return <ErrorState description={error} onRetry={onRetry} />;
  if (loading) return <QueueSkeleton />;
  if (notes.length === 0) return <EmptyState title={t("clinical.empty.unsigned")} description={t("clinical.empty.unsignedDesc")} />;
  return (
    <div className="grid gap-3">
      {notes.map((note) => (
        <Card key={note.id}>
          <CardContent className="flex flex-col gap-3 p-4 md:flex-row md:items-center">
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <ClinicalNoteTypeBadge type={note.noteType} />
                <ClinicalNoteStatusBadge status={note.status} />
                {note.isCritical ? <ClinicalCriticalBadge /> : null}
              </div>
              <Link href={routes.patients.detail(note.patientId)} className="mt-2 block font-medium hover:underline">{note.title}</Link>
              <p className="text-xs text-muted-foreground">{note.noteNumber} · {note.author?.fullName ?? "-"} · {formatRelative(note.createdAt)}</p>
            </div>
            {canSign ? <Button size="sm" onClick={() => onSign(note)}><FileSignature className="h-4 w-4" /> {t("clinical.actions.sign")}</Button> : null}
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

function CarePlanQueue({ carePlans, loading, error, onRetry }: { carePlans: CarePlan[]; loading: boolean; error?: string; onRetry: () => void }) {
  const { t } = useI18n();
  if (error) return <ErrorState description={error} onRetry={onRetry} />;
  if (loading) return <QueueSkeleton />;
  if (carePlans.length === 0) return <EmptyState title={t("clinical.empty.carePlans")} description={t("clinical.empty.carePlansDesc")} />;
  return (
    <div className="grid gap-3 md:grid-cols-2">
      {carePlans.map((carePlan) => (
        <Card key={carePlan.id}>
          <CardHeader className="pb-2">
            <div className="flex flex-wrap items-center gap-2"><CarePlanStatusBadge status={carePlan.status} /></div>
            <CardTitle className="text-base">{carePlan.title}</CardTitle>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            {carePlan.diagnosis ? <p>{carePlan.diagnosis}</p> : null}
            <p>{carePlan.goals.length} {t("clinical.sections.goals")} · {carePlan.interventions.length} {t("clinical.sections.interventions")}</p>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

function DischargeQueue({ summaries, loading, error, onRetry, canSign, onSign }: { summaries: DischargeSummary[]; loading: boolean; error?: string; onRetry: () => void; canSign: boolean; onSign: (summary: DischargeSummary) => void }) {
  const { t } = useI18n();
  if (error) return <ErrorState description={error} onRetry={onRetry} />;
  if (loading) return <QueueSkeleton />;
  if (summaries.length === 0) return <EmptyState title={t("clinical.empty.discharge")} description={t("clinical.empty.dischargeDesc")} />;
  return (
    <div className="grid gap-3">
      {summaries.map((summary) => (
        <Card key={summary.id}>
          <CardContent className="flex flex-col gap-3 p-4 md:flex-row md:items-center">
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <ClinicalNoteStatusBadge status={summary.status} />
                <DischargeDispositionBadge disposition={summary.disposition} />
              </div>
              <Link href={routes.patients.detail(summary.patientId)} className="mt-2 block font-medium hover:underline">{t("clinical.sections.dischargeSummary")}</Link>
              <p className="text-xs text-muted-foreground">{summary.preparedBy?.fullName ?? "-"} · {formatRelative(summary.createdAt)}</p>
            </div>
            {canSign && summary.status === "draft" ? <Button size="sm" onClick={() => onSign(summary)}><FileSignature className="h-4 w-4" /> {t("clinical.actions.sign")}</Button> : null}
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

function QueueSkeleton() {
  return (
    <div className="grid gap-3">
      {Array.from({ length: 4 }).map((_, index) => (
        <Card key={index}>
          <CardContent className="h-24 animate-pulse bg-muted/40" />
        </Card>
      ))}
    </div>
  );
}
