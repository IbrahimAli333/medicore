"use client";

import { BrainCircuit, Loader2 } from "lucide-react";
import * as React from "react";

import { AISuggestionCard } from "@/components/ai-assistant/ai-suggestion-card";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Sheet,
  SheetBody,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { Textarea } from "@/components/ui/textarea";
import { useI18n } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import {
  useAcceptAISuggestion,
  useGenerateAINoteDraft,
  useRejectAISuggestion,
} from "@/lib/hooks/use-ai-assistant";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { type AINoteDraftType, type AISuggestion } from "@/types/ai-assistant";
import { type ID } from "@/types/common";

const DRAFT_TYPES: AINoteDraftType[] = [
  "soap_note_draft",
  "discharge_summary_draft",
  "operative_note_draft",
  "progress_note_summary",
  "nursing_handoff_summary",
];

interface PatientAIHelperProps {
  patientId: ID;
  surgicalCaseId?: ID;
  admissionId?: ID;
}

export function PatientAIHelper({ patientId, surgicalCaseId, admissionId }: PatientAIHelperProps) {
  const { t } = useI18n();
  const [open, setOpen] = React.useState(false);
  const [draftType, setDraftType] = React.useState<AINoteDraftType>("soap_note_draft");
  const [prompt, setPrompt] = React.useState("");
  const [suggestion, setSuggestion] = React.useState<AISuggestion | null>(null);
  const generateDraft = useGenerateAINoteDraft();
  const acceptSuggestion = useAcceptAISuggestion();
  const rejectSuggestion = useRejectAISuggestion();

  async function handleGenerate() {
    try {
      const result = await generateDraft.mutateAsync({
        patientId,
        draftType,
        moduleContext: draftType === "operative_note_draft" ? "surgery" : "clinical",
        surgicalCaseId: draftType === "operative_note_draft" ? surgicalCaseId : undefined,
        admissionId,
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
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger asChild>
        <Button size="sm" variant="outline">
          <BrainCircuit className="h-4 w-4" /> {t("ai.actions.openHelper")}
        </Button>
      </SheetTrigger>
      <SheetContent className="sm:max-w-xl">
        <SheetHeader>
          <SheetTitle>{t("ai.patientHelper.title")}</SheetTitle>
          <SheetDescription>{t("ai.patientHelper.description")}</SheetDescription>
        </SheetHeader>
        <SheetBody className="space-y-4">
          <div className="rounded-md border border-warning/40 bg-warning/10 p-3 text-xs text-muted-foreground">
            {t("ai.safety.reviewRequired")}
          </div>
          <div className="grid gap-2">
            <Label>{t("ai.fields.draftType")}</Label>
            <Select value={draftType} onValueChange={(value) => setDraftType(value as AINoteDraftType)}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {DRAFT_TYPES.map((type) => (
                  <SelectItem key={type} value={type} disabled={type === "operative_note_draft" && !surgicalCaseId}>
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
              rows={5}
              placeholder={t("ai.placeholders.clinicalPrompt")}
            />
          </div>
          <Button onClick={handleGenerate} disabled={generateDraft.isPending || (draftType === "operative_note_draft" && !surgicalCaseId)}>
            {generateDraft.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <BrainCircuit className="h-4 w-4" />}
            {t("ai.actions.generateDraft")}
          </Button>
          {suggestion ? (
            <AISuggestionCard
              suggestion={suggestion}
              onAccept={(item) => decide("accept", item)}
              onReject={(item) => decide("reject", item)}
              compact
            />
          ) : null}
        </SheetBody>
      </SheetContent>
    </Sheet>
  );
}
