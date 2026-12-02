"use client";

import { FileCheck2, NotebookPen, Pill, Plus, Send, Stethoscope, Trash2 } from "lucide-react";
import * as React from "react";

import { PatientAIHelper } from "@/components/ai-assistant/patient-ai-helper";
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
  CarePlanProgressDialog,
  ClinicalAddendumDialog,
  ClinicalAmendDialog,
  ClinicalNoteDialog,
  ClinicalOrderActionDialog,
  ClinicalOrderDialog,
  DischargeSummaryDialog,
} from "@/components/clinical/clinical-workflow-dialogs";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import {
  useAddCarePlanProgress,
  useAddClinicalNoteAddendum,
  useAmendClinicalNote,
  useArchiveClinicalNote,
  useClinicalOrderAction,
  useClinicalPatientChart,
  useCreateClinicalCarePlan,
  useCreateClinicalNote,
  useCreateClinicalOrder,
  useCreateDischargeSummary,
  useSignClinicalNote,
  useSignDischargeSummary,
} from "@/lib/hooks/use-clinical";
import { cn } from "@/lib/utils/cn";
import { formatDateTime, formatRelative } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { type Patient } from "@/types/patient";
import { type CarePlan, type ClinicalNote, type ClinicalOrder, type ClinicalOrderActionPayload, type DischargeSummary } from "@/types/clinical";

interface ClinicalChartPanelProps {
  patientId: string;
  patients: Patient[];
  canManage: boolean;
  canSign: boolean;
  compact?: boolean;
  initialTab?: "notes" | "orders" | "carePlans" | "discharge" | "timeline";
  defaultVisitId?: string;
}

export function ClinicalChartPanel({ patientId, patients, canManage, canSign, compact, initialTab = "notes", defaultVisitId }: ClinicalChartPanelProps) {
  const { t } = useI18n();
  const chartQuery = useClinicalPatientChart(patientId);
  const chart = chartQuery.data;
  const patientPool = patients.length > 0 ? patients : [];

  const [noteDialogOpen, setNoteDialogOpen] = React.useState(false);
  const [orderDialogOpen, setOrderDialogOpen] = React.useState(false);
  const [carePlanDialogOpen, setCarePlanDialogOpen] = React.useState(false);
  const [dischargeDialogOpen, setDischargeDialogOpen] = React.useState(false);
  const [addendumNote, setAddendumNote] = React.useState<ClinicalNote | null>(null);
  const [amendNote, setAmendNote] = React.useState<ClinicalNote | null>(null);
  const [orderAction, setOrderAction] = React.useState<{ order: ClinicalOrder; action: "acknowledge" | "start" | "complete" | "cancel" } | null>(null);
  const [progressCarePlan, setProgressCarePlan] = React.useState<CarePlan | null>(null);

  const createNote = useCreateClinicalNote();
  const signNote = useSignClinicalNote();
  const amendNoteMutation = useAmendClinicalNote();
  const addendumMutation = useAddClinicalNoteAddendum();
  const archiveNote = useArchiveClinicalNote();
  const createOrder = useCreateClinicalOrder();
  const orderActionMutation = useClinicalOrderAction();
  const createCarePlan = useCreateClinicalCarePlan();
  const addProgress = useAddCarePlanProgress();
  const createDischarge = useCreateDischargeSummary();
  const signDischarge = useSignDischargeSummary();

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

  if (chartQuery.isLoading) {
    return (
      <div className={cn("grid gap-3", compact ? "md:grid-cols-2" : "lg:grid-cols-3")}>
        {Array.from({ length: 3 }).map((_, index) => (
          <Card key={index}>
            <CardContent className="h-36 animate-pulse bg-muted/40" />
          </Card>
        ))}
      </div>
    );
  }

  if (chartQuery.isError || !chart) {
    return <ErrorState description={getApiErrorMessage(chartQuery.error)} onRetry={() => chartQuery.refetch()} />;
  }

  const notes = chart.notes;
  const orders = chart.orders;
  const carePlans = chart.carePlans;
  const dischargeSummaries = chart.dischargeSummaries;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold">{t("clinical.chart.title")}</h2>
          <p className="text-xs text-muted-foreground">
            {chart.patient.firstName} {chart.patient.lastName} · MRN {chart.patient.mrn}
          </p>
        </div>
        {canManage ? (
          <div className="flex flex-wrap gap-2">
            <PatientAIHelper patientId={patientId} />
            <Button size="sm" variant="outline" onClick={() => setNoteDialogOpen(true)}>
              <NotebookPen className="h-4 w-4" /> {t("clinical.actions.newNote")}
            </Button>
            <Button size="sm" variant="outline" onClick={() => setOrderDialogOpen(true)}>
              <Pill className="h-4 w-4" /> {t("clinical.actions.newOrder")}
            </Button>
            <Button size="sm" variant="outline" onClick={() => setCarePlanDialogOpen(true)}>
              <Stethoscope className="h-4 w-4" /> {t("clinical.actions.newCarePlan")}
            </Button>
            <Button size="sm" onClick={() => setDischargeDialogOpen(true)}>
              <Send className="h-4 w-4" /> {t("clinical.actions.dischargePlan")}
            </Button>
          </div>
        ) : null}
      </div>

      <Tabs defaultValue={initialTab}>
        <TabsList>
          <TabsTrigger value="notes">{t("clinical.tabs.notes")}</TabsTrigger>
          <TabsTrigger value="orders">{t("clinical.tabs.orders")}</TabsTrigger>
          <TabsTrigger value="carePlans">{t("clinical.tabs.carePlans")}</TabsTrigger>
          <TabsTrigger value="discharge">{t("clinical.tabs.discharge")}</TabsTrigger>
          <TabsTrigger value="timeline">{t("clinical.tabs.timeline")}</TabsTrigger>
        </TabsList>

        <TabsContent value="notes" className="space-y-3">
          {notes.length === 0 ? (
            <EmptyState title={t("clinical.empty.notes")} description={t("clinical.empty.notesDesc")} />
          ) : (
            notes.map((note) => (
              <ClinicalNoteCard
                key={note.id}
                note={note}
                canManage={canManage}
                canSign={canSign}
                onSign={() => runMutation(() => signNote.mutateAsync(note.id), "clinical.toast.noteSigned", "clinical.toast.noteError")}
                onAddendum={() => setAddendumNote(note)}
                onAmend={() => setAmendNote(note)}
                onArchive={() => runMutation(() => archiveNote.mutateAsync(note.id), "clinical.toast.noteArchived", "clinical.toast.noteError")}
              />
            ))
          )}
        </TabsContent>

        <TabsContent value="orders" className="space-y-3">
          {orders.length === 0 ? (
            <EmptyState title={t("clinical.empty.orders")} description={t("clinical.empty.ordersDesc")} />
          ) : (
            orders.map((order) => (
              <ClinicalOrderCard key={order.id} order={order} canManage={canManage} onAction={(action) => setOrderAction({ order, action })} />
            ))
          )}
        </TabsContent>

        <TabsContent value="carePlans" className="space-y-3">
          {carePlans.length === 0 ? (
            <EmptyState title={t("clinical.empty.carePlans")} description={t("clinical.empty.carePlansDesc")} />
          ) : (
            carePlans.map((carePlan) => (
              <CarePlanCard key={carePlan.id} carePlan={carePlan} canManage={canManage} onProgress={() => setProgressCarePlan(carePlan)} />
            ))
          )}
        </TabsContent>

        <TabsContent value="discharge" className="space-y-3">
          {dischargeSummaries.length === 0 ? (
            <EmptyState title={t("clinical.empty.discharge")} description={t("clinical.empty.dischargeDesc")} />
          ) : (
            dischargeSummaries.map((summary) => (
              <DischargeSummaryCard
                key={summary.id}
                summary={summary}
                canSign={canSign}
                onSign={() => runMutation(() => signDischarge.mutateAsync(summary.id), "clinical.toast.dischargeSigned", "clinical.toast.dischargeError")}
              />
            ))
          )}
        </TabsContent>

        <TabsContent value="timeline">
          {chart.timeline.length === 0 ? (
            <EmptyState title={t("clinical.empty.timeline")} description={t("clinical.empty.timelineDesc")} />
          ) : (
            <div className="rounded-md border border-border">
              {chart.timeline.map((item) => (
                <div key={`${item.itemType}-${item.id}`} className="flex gap-3 border-b border-border p-3 last:border-b-0">
                  <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-primary" />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="truncate text-sm font-medium">{item.title}</p>
                      <span className="text-[11px] uppercase text-muted-foreground">{item.itemType}</span>
                    </div>
                    <p className="text-xs text-muted-foreground">
                      {formatDateTime(item.occurredAt)} {item.authorName ? `· ${item.authorName}` : ""}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </TabsContent>
      </Tabs>

      <ClinicalNoteDialog
        open={noteDialogOpen}
        onOpenChange={setNoteDialogOpen}
        patients={patientPool}
        defaultPatientId={patientId}
        defaultVisitId={defaultVisitId}
        loading={createNote.isPending}
        onConfirm={async (payload) => {
          const ok = await runMutation(() => createNote.mutateAsync(payload), "clinical.toast.noteSaved", "clinical.toast.noteError");
          if (ok) setNoteDialogOpen(false);
        }}
      />
      <ClinicalOrderDialog
        open={orderDialogOpen}
        onOpenChange={setOrderDialogOpen}
        patients={patientPool}
        defaultPatientId={patientId}
        defaultVisitId={defaultVisitId}
        loading={createOrder.isPending}
        onConfirm={async (payload) => {
          const ok = await runMutation(() => createOrder.mutateAsync(payload), "clinical.toast.orderPlaced", "clinical.toast.orderError");
          if (ok) setOrderDialogOpen(false);
        }}
      />
      <CarePlanDialog
        open={carePlanDialogOpen}
        onOpenChange={setCarePlanDialogOpen}
        patients={patientPool}
        defaultPatientId={patientId}
        loading={createCarePlan.isPending}
        onConfirm={async (payload) => {
          const ok = await runMutation(() => createCarePlan.mutateAsync(payload), "clinical.toast.carePlanSaved", "clinical.toast.carePlanError");
          if (ok) setCarePlanDialogOpen(false);
        }}
      />
      <DischargeSummaryDialog
        open={dischargeDialogOpen}
        onOpenChange={setDischargeDialogOpen}
        patients={patientPool}
        defaultPatientId={patientId}
        loading={createDischarge.isPending}
        onConfirm={async (payload) => {
          const ok = await runMutation(() => createDischarge.mutateAsync(payload), "clinical.toast.dischargeSaved", "clinical.toast.dischargeError");
          if (ok) setDischargeDialogOpen(false);
        }}
      />
      <ClinicalAddendumDialog
        open={Boolean(addendumNote)}
        onOpenChange={(open) => !open && setAddendumNote(null)}
        loading={addendumMutation.isPending}
        onConfirm={async (payload) => {
          if (!addendumNote) return;
          const ok = await runMutation(() => addendumMutation.mutateAsync({ id: addendumNote.id, payload }), "clinical.toast.addendumSaved", "clinical.toast.noteError");
          if (ok) setAddendumNote(null);
        }}
      />
      <ClinicalAmendDialog
        open={Boolean(amendNote)}
        onOpenChange={(open) => !open && setAmendNote(null)}
        loading={amendNoteMutation.isPending}
        onConfirm={async (payload) => {
          if (!amendNote) return;
          const ok = await runMutation(() => amendNoteMutation.mutateAsync({ id: amendNote.id, payload }), "clinical.toast.noteAmended", "clinical.toast.noteError");
          if (ok) setAmendNote(null);
        }}
      />
      <ClinicalOrderActionDialog
        open={Boolean(orderAction)}
        onOpenChange={(open) => !open && setOrderAction(null)}
        action={orderAction?.action ?? "acknowledge"}
        loading={orderActionMutation.isPending}
        onConfirm={async (payload: ClinicalOrderActionPayload) => {
          if (!orderAction) return;
          const ok = await runMutation(
            () => orderActionMutation.mutateAsync({ id: orderAction.order.id, action: orderAction.action, payload }),
            "clinical.toast.orderUpdated",
            "clinical.toast.orderError",
          );
          if (ok) setOrderAction(null);
        }}
      />
      <CarePlanProgressDialog
        open={Boolean(progressCarePlan)}
        onOpenChange={(open) => !open && setProgressCarePlan(null)}
        loading={addProgress.isPending}
        onConfirm={async (payload) => {
          if (!progressCarePlan) return;
          const ok = await runMutation(() => addProgress.mutateAsync({ id: progressCarePlan.id, payload }), "clinical.toast.progressSaved", "clinical.toast.carePlanError");
          if (ok) setProgressCarePlan(null);
        }}
      />
    </div>
  );
}

function ClinicalNoteCard({
  note,
  canManage,
  canSign,
  onSign,
  onAddendum,
  onAmend,
  onArchive,
}: {
  note: ClinicalNote;
  canManage: boolean;
  canSign: boolean;
  onSign: () => void;
  onAddendum: () => void;
  onAmend: () => void;
  onArchive: () => void;
}) {
  const { t } = useI18n();
  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <ClinicalNoteTypeBadge type={note.noteType} />
              <ClinicalNoteStatusBadge status={note.status} />
              {note.isCritical ? <ClinicalCriticalBadge /> : null}
            </div>
            <CardTitle className="mt-2 text-base">{note.title}</CardTitle>
            <p className="text-xs text-muted-foreground">
              {note.noteNumber} · {note.author?.fullName ?? "-"} · {formatRelative(note.createdAt)}
            </p>
          </div>
          {canManage || canSign ? (
            <div className="flex flex-wrap gap-1">
              {canSign && note.status === "draft" ? (
                <Button size="sm" variant="outline" onClick={onSign}><FileCheck2 className="h-4 w-4" /> {t("clinical.actions.sign")}</Button>
              ) : null}
              {canSign && note.status !== "archived" ? (
                <Button size="sm" variant="outline" onClick={onAddendum}><Plus className="h-4 w-4" /> {t("clinical.actions.addendumShort")}</Button>
              ) : null}
              {canSign && (note.status === "signed" || note.status === "amended") ? (
                <Button size="sm" variant="outline" onClick={onAmend}>{t("clinical.actions.amend")}</Button>
              ) : null}
              {canManage && note.status !== "archived" ? (
                <Button size="sm" variant="ghost" onClick={onArchive}><Trash2 className="h-4 w-4" /> {t("clinical.actions.archive")}</Button>
              ) : null}
            </div>
          ) : null}
        </div>
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        {note.limitedView ? <p className="rounded-md border border-border bg-muted/30 p-3 text-xs text-muted-foreground">{t("clinical.limitedView")}</p> : null}
        {note.body ? <p className="whitespace-pre-wrap">{note.body}</p> : null}
        {["subjective", "objective", "assessment", "plan"].map((field) => {
          const value = note[field as "subjective" | "objective" | "assessment" | "plan"];
          return value ? (
            <div key={field} className="rounded-md border border-border p-3">
              <p className="mb-1 text-[11px] font-semibold uppercase text-muted-foreground">{t(`clinical.soap.${field}` as never)}</p>
              <p className="whitespace-pre-wrap">{value}</p>
            </div>
          ) : null;
        })}
        {note.addenda.length > 0 ? (
          <div className="space-y-2 border-t border-border pt-3">
            <p className="text-xs font-semibold uppercase text-muted-foreground">{t("clinical.sections.addenda")}</p>
            {note.addenda.map((addendum) => (
              <div key={addendum.id} className="rounded-md bg-muted/30 p-2 text-xs">
                <p className="whitespace-pre-wrap">{addendum.content}</p>
                <p className="mt-1 text-muted-foreground">{addendum.author?.fullName ?? "-"} · {formatRelative(addendum.createdAt)}</p>
              </div>
            ))}
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}

function ClinicalOrderCard({ order, canManage, onAction }: { order: ClinicalOrder; canManage: boolean; onAction: (action: "acknowledge" | "start" | "complete" | "cancel") => void }) {
  const { t } = useI18n();
  const active = !["completed", "cancelled"].includes(order.status);
  return (
    <Card>
      <CardContent className="space-y-3 p-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <ClinicalPriorityBadge priority={order.priority} />
              <ClinicalOrderTypeBadge type={order.orderType} />
              <ClinicalOrderStatusBadge status={order.status} />
            </div>
            <p className="mt-2 font-semibold">{order.title}</p>
            <p className="text-xs text-muted-foreground">{order.orderNumber} · {order.orderingProvider?.fullName ?? "-"} · {formatRelative(order.createdAt)}</p>
          </div>
          {canManage && active ? (
            <div className="flex flex-wrap gap-1">
              {order.status === "ordered" ? <Button size="sm" variant="outline" onClick={() => onAction("acknowledge")}>{t("clinical.actions.order.acknowledge")}</Button> : null}
              {order.status === "acknowledged" ? <Button size="sm" variant="outline" onClick={() => onAction("start")}>{t("clinical.actions.order.start")}</Button> : null}
              {order.status === "in_progress" || order.status === "acknowledged" ? <Button size="sm" onClick={() => onAction("complete")}>{t("clinical.actions.order.complete")}</Button> : null}
              <Button size="sm" variant="ghost" onClick={() => onAction("cancel")}>{t("common.cancel")}</Button>
            </div>
          ) : null}
        </div>
        {order.limitedView ? <p className="rounded-md border border-border bg-muted/30 p-3 text-xs text-muted-foreground">{t("clinical.limitedView")}</p> : null}
        {order.instructions ? <p className="whitespace-pre-wrap text-sm">{order.instructions}</p> : null}
        {order.clinicalIndication ? <p className="text-xs text-muted-foreground">{t("clinical.fields.indication")}: {order.clinicalIndication}</p> : null}
      </CardContent>
    </Card>
  );
}

function CarePlanCard({ carePlan, canManage, onProgress }: { carePlan: CarePlan; canManage: boolean; onProgress: () => void }) {
  const { t } = useI18n();
  return (
    <Card>
      <CardContent className="space-y-3 p-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <CarePlanStatusBadge status={carePlan.status} />
              {carePlan.nextReassessmentAt ? <span className="text-xs text-muted-foreground">{t("clinical.fields.reassessment")}: {formatRelative(carePlan.nextReassessmentAt)}</span> : null}
            </div>
            <p className="mt-2 font-semibold">{carePlan.title}</p>
            {carePlan.diagnosis ? <p className="text-xs text-muted-foreground">{carePlan.diagnosis}</p> : null}
          </div>
          {canManage ? <Button size="sm" variant="outline" onClick={onProgress}><Plus className="h-4 w-4" /> {t("clinical.actions.addProgress")}</Button> : null}
        </div>
        {carePlan.limitedView ? <p className="rounded-md border border-border bg-muted/30 p-3 text-xs text-muted-foreground">{t("clinical.limitedView")}</p> : null}
        {carePlan.summary ? <p className="text-sm">{carePlan.summary}</p> : null}
        <div className="grid gap-2 md:grid-cols-2">
          <div className="rounded-md border border-border p-3">
            <p className="text-xs font-semibold uppercase text-muted-foreground">{t("clinical.sections.goals")}</p>
            {carePlan.goals.length === 0 ? <p className="mt-2 text-xs text-muted-foreground">{t("clinical.empty.goals")}</p> : null}
            {carePlan.goals.map((goal) => <p key={goal.id} className="mt-2 text-sm">{goal.description}</p>)}
          </div>
          <div className="rounded-md border border-border p-3">
            <p className="text-xs font-semibold uppercase text-muted-foreground">{t("clinical.sections.interventions")}</p>
            {carePlan.interventions.length === 0 ? <p className="mt-2 text-xs text-muted-foreground">{t("clinical.empty.interventions")}</p> : null}
            {carePlan.interventions.map((intervention) => <p key={intervention.id} className="mt-2 text-sm">{intervention.description}</p>)}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

function DischargeSummaryCard({ summary, canSign, onSign }: { summary: DischargeSummary; canSign: boolean; onSign: () => void }) {
  const { t } = useI18n();
  return (
    <Card>
      <CardContent className="space-y-3 p-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <ClinicalNoteStatusBadge status={summary.status} />
              <DischargeDispositionBadge disposition={summary.disposition} />
            </div>
            <p className="mt-2 text-sm font-semibold">{t("clinical.sections.dischargeSummary")}</p>
            <p className="text-xs text-muted-foreground">{summary.preparedBy?.fullName ?? "-"} · {formatRelative(summary.createdAt)}</p>
          </div>
          {canSign && summary.status === "draft" ? <Button size="sm" onClick={onSign}><FileCheck2 className="h-4 w-4" /> {t("clinical.actions.sign")}</Button> : null}
        </div>
        {summary.limitedView ? <p className="rounded-md border border-border bg-muted/30 p-3 text-xs text-muted-foreground">{t("clinical.limitedView")}</p> : null}
        {summary.summary ? <p className="whitespace-pre-wrap text-sm">{summary.summary}</p> : null}
        {summary.dischargeInstructions ? <p className="text-xs text-muted-foreground">{t("clinical.fields.dischargeInstructions")}: {summary.dischargeInstructions}</p> : null}
        {summary.followUpPlan ? <p className="text-xs text-muted-foreground">{t("clinical.fields.followUp")}: {summary.followUpPlan}</p> : null}
      </CardContent>
    </Card>
  );
}
