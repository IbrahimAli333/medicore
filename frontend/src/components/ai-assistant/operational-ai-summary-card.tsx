"use client";

import { BrainCircuit, Loader2 } from "lucide-react";
import * as React from "react";

import { AISuggestionCard } from "@/components/ai-assistant/ai-suggestion-card";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import {
  useAcceptAISuggestion,
  useGenerateAIOperationalSummary,
  useRejectAISuggestion,
} from "@/lib/hooks/use-ai-assistant";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { type AIOperationalSummaryType, type AISuggestion } from "@/types/ai-assistant";
import { type ID } from "@/types/common";

const SUMMARY_TYPES: AIOperationalSummaryType[] = [
  "inventory_shortage_warning",
  "bed_occupancy_summary",
  "ed_bottleneck_summary",
  "or_scheduling_conflict_summary",
  "critical_alert_summary",
  "billing_denial_trend_summary",
];

interface OperationalAISummaryCardProps {
  departmentId?: ID;
  summaryTypes?: AIOperationalSummaryType[];
  compact?: boolean;
}

export function OperationalAISummaryCard({ departmentId, summaryTypes = SUMMARY_TYPES, compact }: OperationalAISummaryCardProps) {
  const { t } = useI18n();
  const [summaryType, setSummaryType] = React.useState<AIOperationalSummaryType>(summaryTypes[0] ?? "critical_alert_summary");
  const [prompt, setPrompt] = React.useState("");
  const [suggestion, setSuggestion] = React.useState<AISuggestion | null>(null);
  const generateSummary = useGenerateAIOperationalSummary();
  const acceptSuggestion = useAcceptAISuggestion();
  const rejectSuggestion = useRejectAISuggestion();

  React.useEffect(() => {
    if (!summaryTypes.includes(summaryType) && summaryTypes[0]) {
      setSummaryType(summaryTypes[0]);
    }
  }, [summaryType, summaryTypes]);

  async function handleGenerate() {
    try {
      const result = await generateSummary.mutateAsync({
        summaryType,
        departmentId,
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
    <Card className="h-full">
      <CardHeader className="pb-3">
        <CardTitle className="inline-flex items-center gap-2">
          <BrainCircuit className="h-4 w-4 text-primary" />
          {t("ai.operationalCard.title")}
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <p className="text-xs text-muted-foreground">{t("ai.operationalCard.description")}</p>
        <Select value={summaryType} onValueChange={(value) => setSummaryType(value as AIOperationalSummaryType)}>
          <SelectTrigger aria-label={t("ai.fields.summaryType")}>
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {summaryTypes.map((type) => (
              <SelectItem key={type} value={type}>
                {t(`ai.type.${type}` as never)}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Textarea
          value={prompt}
          onChange={(event) => setPrompt(event.target.value)}
          rows={compact ? 3 : 4}
          placeholder={t("ai.placeholders.operationalPrompt")}
        />
        <Button onClick={handleGenerate} disabled={generateSummary.isPending}>
          {generateSummary.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <BrainCircuit className="h-4 w-4" />}
          {t("ai.actions.generateSummary")}
        </Button>
        {suggestion ? (
          <AISuggestionCard
            suggestion={suggestion}
            onAccept={(item) => decide("accept", item)}
            onReject={(item) => decide("reject", item)}
            compact={compact}
          />
        ) : null}
      </CardContent>
    </Card>
  );
}
