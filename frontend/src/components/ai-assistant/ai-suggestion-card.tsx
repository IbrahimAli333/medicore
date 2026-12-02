"use client";

import { CheckCircle2, FileText, ShieldAlert, XCircle } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useI18n } from "@/i18n";
import { formatRelative } from "@/lib/utils/format";
import { type AISuggestion } from "@/types/ai-assistant";

interface AISuggestionCardProps {
  suggestion: AISuggestion;
  onAccept?: (suggestion: AISuggestion) => void;
  onReject?: (suggestion: AISuggestion) => void;
  compact?: boolean;
}

export function AISuggestionCard({ suggestion, onAccept, onReject, compact }: AISuggestionCardProps) {
  const { locale, t } = useI18n();
  const pending = suggestion.status === "pending";
  return (
    <Card className="border-primary/25">
      <CardHeader className="pb-3">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="warning" className="inline-flex items-center gap-1">
                <ShieldAlert className="h-3.5 w-3.5" />
                {t("ai.label.generatedDraft")}
              </Badge>
              <Badge variant={suggestion.status === "accepted" ? "success" : suggestion.status === "rejected" ? "destructive" : "outline"}>
                {t(`ai.status.${suggestion.status}` as never)}
              </Badge>
              <Badge variant="outline">{t(`ai.type.${suggestion.suggestionType}` as never)}</Badge>
            </div>
            <CardTitle className="mt-2 text-base">{suggestion.title}</CardTitle>
            <p className="text-xs text-muted-foreground">
              {suggestion.patient ? `${suggestion.patient.firstName} ${suggestion.patient.lastName} · MRN ${suggestion.patient.mrn} · ` : ""}
              {formatRelative(suggestion.createdAt, locale)}
            </p>
          </div>
          {pending && (onAccept || onReject) ? (
            <div className="flex flex-wrap gap-1">
              {onAccept ? (
                <Button size="sm" variant="outline" onClick={() => onAccept(suggestion)}>
                  <CheckCircle2 className="h-4 w-4" /> {t("ai.actions.accept")}
                </Button>
              ) : null}
              {onReject ? (
                <Button size="sm" variant="ghost" onClick={() => onReject(suggestion)}>
                  <XCircle className="h-4 w-4" /> {t("ai.actions.reject")}
                </Button>
              ) : null}
            </div>
          ) : null}
        </div>
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        <p className="rounded-md border border-warning/40 bg-warning/10 p-3 text-xs text-muted-foreground">
          {t("ai.safety.reviewRequired")}
        </p>
        <div className={compact ? "max-h-64 overflow-y-auto rounded-md border border-border p-3" : "rounded-md border border-border p-3"}>
          <pre className="whitespace-pre-wrap break-words font-sans text-sm leading-6">{suggestion.content}</pre>
        </div>
        {suggestion.reviewNote ? (
          <p className="inline-flex items-center gap-2 text-xs text-muted-foreground">
            <FileText className="h-3.5 w-3.5" />
            {suggestion.reviewNote}
          </p>
        ) : null}
      </CardContent>
    </Card>
  );
}
