"use client";

import { BrainCircuit, CheckCircle2, ClipboardCheck, FileText, Loader2, ShieldAlert, XCircle } from "lucide-react";
import * as React from "react";

import { AISuggestionCard } from "@/components/ai-assistant/ai-suggestion-card";
import { OperationalAISummaryCard } from "@/components/ai-assistant/operational-ai-summary-card";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { type TranslationKey } from "@/i18n/dictionaries";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import {
  useAcceptAISuggestion,
  useAIAuditEvents,
  useAISafetyRules,
  useAISuggestions,
  useGenerateAINoteDraft,
  useRejectAISuggestion,
} from "@/lib/hooks/use-ai-assistant";
import { usePatients } from "@/lib/hooks/use-patients";
import { formatRelative } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import { type AINoteDraftType, type AIOperationalSummaryType, type AISuggestion } from "@/types/ai-assistant";

const CLINICAL_DRAFT_TYPES: AINoteDraftType[] = [
  "soap_note_draft",
  "discharge_summary_draft",
  "progress_note_summary",
  "nursing_handoff_summary",
];

const ALL_OPERATIONAL_TYPES: AIOperationalSummaryType[] = [
  "inventory_shortage_warning",
  "bed_occupancy_summary",
  "ed_bottleneck_summary",
  "or_scheduling_conflict_summary",
  "critical_alert_summary",
  "billing_denial_trend_summary",
];

const SAFETY_RULE_TRANSLATIONS = {
  internal_only: {
    label: "ai.safetyRules.internalOnly.label",
    description: "ai.safetyRules.internalOnly.description",
  },
  draft_only: {
    label: "ai.safetyRules.draftOnly.label",
    description: "ai.safetyRules.draftOnly.description",
  },
  no_automation: {
    label: "ai.safetyRules.noAutomation.label",
    description: "ai.safetyRules.noAutomation.description",
  },
  scoped_context: {
    label: "ai.safetyRules.scopedContext.label",
    description: "ai.safetyRules.scopedContext.description",
  },
  audit_trail: {
    label: "ai.safetyRules.auditTrail.label",
    description: "ai.safetyRules.auditTrail.description",
  },
} as const satisfies Record<string, { label: TranslationKey; description: TranslationKey }>;

const AUDIT_ACTION_TRANSLATIONS = {
  ai_session_created: "ai.audit.action.sessionCreated",
  ai_message_created: "ai.audit.action.messageCreated",
  ai_draft_generated: "ai.audit.action.draftGenerated",
  ai_operational_summary_generated: "ai.audit.action.operationalSummaryGenerated",
  ai_suggestion_accepted: "ai.audit.action.suggestionAccepted",
  ai_suggestion_rejected: "ai.audit.action.suggestionRejected",
} as const satisfies Record<string, TranslationKey>;

const MODULE_CONTEXT_TRANSLATIONS = {
  clinical: "ai.module.clinical",
  inventory: "ai.module.inventory",
  inpatient: "ai.module.inpatient",
  emergency: "ai.module.emergency",
  surgery: "ai.module.surgery",
  notifications: "ai.module.notifications",
  billing: "ai.module.billing",
} as const satisfies Record<string, TranslationKey>;

export default function AIAssistantPage() {
  const { t } = useI18n();
  const role = useAuthStore((state) => state.user?.role);
  const canUseAI = hasCapability(role, "AI_USE");
  const canManageAI = hasCapability(role, "AI_MANAGE");
  const canClinicalDraft = hasCapability(role, "CLINICAL_MANAGE");
  const operationalTypes = React.useMemo(
    () =>
      role === "finance_staff" || role === "billing_officer" || role === "insurance_officer"
        ? (["billing_denial_trend_summary"] as AIOperationalSummaryType[])
        : ALL_OPERATIONAL_TYPES,
    [role],
  );

  const safetyRules = useAISafetyRules();
  const suggestions = useAISuggestions({ pageSize: 20 });
  const patientsQuery = usePatients({ pageSize: 200, status: "active" });

  return (
    <>
      <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("nav.aiAssistant") }]} />
      <PageHeader
        title={t("pages.ai.title")}
        description={t("pages.ai.description")}
        actions={
          <div className="flex flex-wrap gap-2">
            <Badge variant="warning"><ShieldAlert className="h-3.5 w-3.5" /> {t("ai.label.generatedDraft")}</Badge>
            <Badge variant="outline">{t("ai.label.internalOnly")}</Badge>
            <Badge variant="outline">{t("ai.label.noOrders")}</Badge>
          </div>
        }
      />

      <section className="grid gap-3 md:grid-cols-2 xl:grid-cols-5">
        {(safetyRules.data ?? []).map((rule) => {
          const translation = SAFETY_RULE_TRANSLATIONS[rule.key as keyof typeof SAFETY_RULE_TRANSLATIONS];
          return (
            <Card key={rule.key}>
              <CardContent className="min-h-[116px] p-4">
                <p className="text-sm font-semibold">{translation ? t(translation.label) : rule.label}</p>
                <p className="mt-2 text-xs text-muted-foreground">
                  {translation ? t(translation.description) : rule.description}
                </p>
              </CardContent>
            </Card>
          );
        })}
      </section>

      <Tabs defaultValue={canClinicalDraft ? "clinical" : "operational"}>
        <TabsList>
          {canClinicalDraft ? <TabsTrigger value="clinical">{t("ai.tabs.clinicalDrafts")}</TabsTrigger> : null}
          <TabsTrigger value="operational">{t("ai.tabs.operationalSummaries")}</TabsTrigger>
          <TabsTrigger value="suggestions">{t("ai.tabs.suggestions")}</TabsTrigger>
          {canManageAI ? <TabsTrigger value="audit">{t("ai.tabs.audit")}</TabsTrigger> : null}
        </TabsList>

        {canClinicalDraft ? (
          <TabsContent value="clinical">
            <ClinicalDraftWorkspace
              patients={patientsQuery.data?.data ?? []}
              patientsLoading={patientsQuery.isLoading}
              canUseAI={canUseAI}
            />
          </TabsContent>
        ) : null}

        <TabsContent value="operational">
          <OperationalAISummaryCard summaryTypes={operationalTypes} />
        </TabsContent>

        <TabsContent value="suggestions">
          <SuggestionQueue
            suggestions={suggestions.data ?? []}
            loading={suggestions.isLoading}
            error={suggestions.isError ? getApiErrorMessage(suggestions.error) : undefined}
            onRetry={() => suggestions.refetch()}
          />
        </TabsContent>

        {canManageAI ? (
          <TabsContent value="audit">
            <AIAuditOverview />
          </TabsContent>
        ) : null}
      </Tabs>
    </>
  );
}

function ClinicalDraftWorkspace({
  patients,
  patientsLoading,
  canUseAI,
}: {
  patients: Array<{ id: string; firstName: string; lastName: string; mrn?: string }>;
  patientsLoading: boolean;
  canUseAI: boolean;
}) {
  const { t } = useI18n();
  const [patientId, setPatientId] = React.useState("");
  const [draftType, setDraftType] = React.useState<AINoteDraftType>("soap_note_draft");
  const [prompt, setPrompt] = React.useState("");
  const [suggestion, setSuggestion] = React.useState<AISuggestion | null>(null);
  const generateDraft = useGenerateAINoteDraft();
  const acceptSuggestion = useAcceptAISuggestion();
  const rejectSuggestion = useRejectAISuggestion();

  async function handleGenerate() {
    if (!patientId) return;
    try {
      const result = await generateDraft.mutateAsync({
        patientId,
        draftType,
        moduleContext: "clinical",
        prompt,
      });
      setSuggestion(result);
      toastSaved(t("ai.toast.generated"));
    } catch (error) {
      toastError(t("ai.toast.generateError"), getApiErrorMessage(error));
    }
  }

  async function decide(action: "accept" | "reject", item: AISuggestion) {
    try {
      const result =
        action === "accept"
          ? await acceptSuggestion.mutateAsync({ id: item.id, payload: { reviewNote: t("ai.defaultReviewNote") } })
          : await rejectSuggestion.mutateAsync({ id: item.id, payload: { reviewNote: t("ai.defaultRejectNote") } });
      setSuggestion(result);
      toastSaved(action === "accept" ? t("ai.toast.accepted") : t("ai.toast.rejected"));
    } catch (error) {
      toastError(t("ai.toast.decisionError"), getApiErrorMessage(error));
    }
  }

  return (
    <section className="grid gap-4 xl:grid-cols-[minmax(340px,0.45fr)_minmax(0,0.55fr)]">
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="inline-flex items-center gap-2">
            <FileText className="h-4 w-4" />
            {t("ai.clinicalDraft.title")}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="rounded-md border border-warning/40 bg-warning/10 p-3 text-xs text-muted-foreground">
            {t("ai.safety.reviewRequired")}
          </div>
          <div className="grid gap-2">
            <Label>{t("ai.fields.patient")}</Label>
            <Select value={patientId} onValueChange={setPatientId} disabled={patientsLoading}>
              <SelectTrigger>
                <SelectValue placeholder={t("ai.placeholders.patient")} />
              </SelectTrigger>
              <SelectContent>
                {patients.map((patient) => (
                  <SelectItem key={patient.id} value={patient.id}>
                    {patient.firstName} {patient.lastName} · MRN {patient.mrn ?? patient.id}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="grid gap-2">
            <Label>{t("ai.fields.draftType")}</Label>
            <Select value={draftType} onValueChange={(value) => setDraftType(value as AINoteDraftType)}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {CLINICAL_DRAFT_TYPES.map((type) => (
                  <SelectItem key={type} value={type}>
                    {t(`ai.type.${type}` as never)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="grid gap-2">
            <Label>{t("ai.fields.prompt")}</Label>
            <Textarea
              value={prompt}
              onChange={(event) => setPrompt(event.target.value)}
              rows={7}
              placeholder={t("ai.placeholders.clinicalPrompt")}
            />
          </div>
          <Button onClick={handleGenerate} disabled={!canUseAI || !patientId || generateDraft.isPending}>
            {generateDraft.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <BrainCircuit className="h-4 w-4" />}
            {t("ai.actions.generateDraft")}
          </Button>
        </CardContent>
      </Card>

      {suggestion ? (
        <AISuggestionCard
          suggestion={suggestion}
          onAccept={(item) => decide("accept", item)}
          onReject={(item) => decide("reject", item)}
        />
      ) : (
        <EmptyState icon={ClipboardCheck} title={t("ai.empty.noDraft")} description={t("ai.empty.noDraftDesc")} />
      )}
    </section>
  );
}

function SuggestionQueue({
  suggestions,
  loading,
  error,
  onRetry,
}: {
  suggestions: AISuggestion[];
  loading: boolean;
  error?: string;
  onRetry: () => void;
}) {
  const { t } = useI18n();
  const acceptSuggestion = useAcceptAISuggestion();
  const rejectSuggestion = useRejectAISuggestion();

  async function decide(action: "accept" | "reject", item: AISuggestion) {
    try {
      if (action === "accept") {
        await acceptSuggestion.mutateAsync({ id: item.id, payload: { reviewNote: t("ai.defaultReviewNote") } });
      } else {
        await rejectSuggestion.mutateAsync({ id: item.id, payload: { reviewNote: t("ai.defaultRejectNote") } });
      }
      toastSaved(action === "accept" ? t("ai.toast.accepted") : t("ai.toast.rejected"));
    } catch (err) {
      toastError(t("ai.toast.decisionError"), getApiErrorMessage(err));
    }
  }

  if (loading) {
    return (
      <div className="grid gap-3">
        {Array.from({ length: 3 }).map((_, index) => (
          <Card key={index}>
            <CardContent className="h-40 animate-pulse bg-muted/40" />
          </Card>
        ))}
      </div>
    );
  }

  if (error) {
    return <ErrorState description={error} onRetry={onRetry} />;
  }

  if (suggestions.length === 0) {
    return <EmptyState icon={BrainCircuit} title={t("ai.empty.noSuggestions")} description={t("ai.empty.noSuggestionsDesc")} />;
  }

  return (
    <div className="grid gap-3 xl:grid-cols-2">
      {suggestions.map((suggestion) => (
        <AISuggestionCard
          key={suggestion.id}
          suggestion={suggestion}
          onAccept={(item) => decide("accept", item)}
          onReject={(item) => decide("reject", item)}
          compact
        />
      ))}
    </div>
  );
}

function AIAuditOverview() {
  const { locale, t } = useI18n();
  const auditEvents = useAIAuditEvents({ pageSize: 20 });
  if (auditEvents.isLoading) {
    return (
      <Card>
        <CardContent className="h-48 animate-pulse bg-muted/40" />
      </Card>
    );
  }
  if (auditEvents.isError) {
    return <ErrorState description={getApiErrorMessage(auditEvents.error)} onRetry={() => auditEvents.refetch()} />;
  }
  const events = auditEvents.data ?? [];
  return (
    <div className="space-y-4">
      <Card>
        <CardHeader className="pb-3">
          <CardTitle>{t("ai.audit.title")}</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3 md:grid-cols-3">
          <div className="rounded-md border border-border p-4">
            <CheckCircle2 className="mb-2 h-4 w-4 text-success" />
            <p className="text-sm font-semibold">{t("ai.audit.accepted")}</p>
            <p className="text-xs text-muted-foreground">{t("ai.audit.acceptedDesc")}</p>
          </div>
          <div className="rounded-md border border-border p-4">
            <XCircle className="mb-2 h-4 w-4 text-destructive" />
            <p className="text-sm font-semibold">{t("ai.audit.rejected")}</p>
            <p className="text-xs text-muted-foreground">{t("ai.audit.rejectedDesc")}</p>
          </div>
          <div className="rounded-md border border-border p-4">
            <ShieldAlert className="mb-2 h-4 w-4 text-warning" />
            <p className="text-sm font-semibold">{t("ai.audit.scope")}</p>
            <p className="text-xs text-muted-foreground">{t("ai.audit.scopeDesc")}</p>
          </div>
        </CardContent>
      </Card>
      {events.length === 0 ? (
        <EmptyState icon={ShieldAlert} title={t("ai.empty.noAudit")} description={t("ai.empty.noAuditDesc")} />
      ) : (
        <Card>
          <CardContent className="divide-y divide-border p-0">
            {events.map((event) => (
              <div key={event.id} className="grid gap-1 p-3 text-sm md:grid-cols-[minmax(160px,0.3fr)_minmax(0,1fr)_140px] md:items-center">
                <p className="font-medium">
                  {translateKnownCode(t, AUDIT_ACTION_TRANSLATIONS, event.action)}
                </p>
                <p className="text-muted-foreground">
                  {event.patient
                    ? `${event.patient.firstName} ${event.patient.lastName} · MRN ${event.patient.mrn}`
                    : translateKnownCode(t, MODULE_CONTEXT_TRANSLATIONS, event.moduleContext)}
                </p>
                <p className="text-xs text-muted-foreground md:text-right">{formatRelative(event.createdAt, locale)}</p>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}

function translateKnownCode(
  t: (key: TranslationKey) => string,
  translations: Record<string, TranslationKey>,
  value: string,
): string {
  const key = translations[value];
  return key ? t(key) : value;
}
