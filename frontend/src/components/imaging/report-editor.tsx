"use client";

import * as React from "react";
import { FileCheck, Save } from "lucide-react";

import { ReportStatusBadge } from "@/components/imaging/imaging-badges";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { type ImagingReportPayload, type RadiologyReport } from "@/types/imaging";

interface ReportEditorProps {
  report?: RadiologyReport;
  readOnly?: boolean;
  saving?: boolean;
  finalizing?: boolean;
  onSave?: (payload: ImagingReportPayload) => Promise<void> | void;
  onFinalize?: (payload: ImagingReportPayload) => Promise<void> | void;
}

export function ReportEditor({
  report,
  readOnly,
  saving,
  finalizing,
  onSave,
  onFinalize,
}: ReportEditorProps) {
  const [technique, setTechnique] = React.useState(report?.technique ?? "");
  const [findings, setFindings] = React.useState(report?.findings ?? "");
  const [impression, setImpression] = React.useState(report?.impression ?? "");
  const [recommendation, setRecommendation] = React.useState(report?.recommendation ?? "");

  React.useEffect(() => {
    setTechnique(report?.technique ?? "");
    setFindings(report?.findings ?? "");
    setImpression(report?.impression ?? "");
    setRecommendation(report?.recommendation ?? "");
  }, [report]);

  const payload = React.useMemo<ImagingReportPayload>(
    () => ({
      technique: technique.trim() || undefined,
      findings: findings.trim(),
      impression: impression.trim(),
      recommendation: recommendation.trim() || undefined,
    }),
    [findings, impression, recommendation, technique],
  );
  const complete = payload.findings.length > 0 && payload.impression.length > 0;

  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle>Radiologist interpretation</CardTitle>
            <CardDescription>Structured report text stored through the radiology API.</CardDescription>
          </div>
          <ReportStatusBadge status={report?.status} />
        </div>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="grid gap-3 lg:grid-cols-2">
          <div className="space-y-1">
            <Label htmlFor="report-technique">Technique</Label>
            <Textarea
              id="report-technique"
              value={technique}
              onChange={(event) => setTechnique(event.target.value)}
              rows={3}
              readOnly={readOnly}
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="report-recommendation">Recommendation</Label>
            <Textarea
              id="report-recommendation"
              value={recommendation}
              onChange={(event) => setRecommendation(event.target.value)}
              rows={3}
              readOnly={readOnly}
            />
          </div>
          <div className="space-y-1 lg:col-span-2">
            <Label htmlFor="report-findings">Findings</Label>
            <Textarea
              id="report-findings"
              value={findings}
              onChange={(event) => setFindings(event.target.value)}
              rows={6}
              readOnly={readOnly}
              required
            />
          </div>
          <div className="space-y-1 lg:col-span-2">
            <Label htmlFor="report-impression">Impression</Label>
            <Textarea
              id="report-impression"
              value={impression}
              onChange={(event) => setImpression(event.target.value)}
              rows={4}
              readOnly={readOnly}
              required
            />
          </div>
        </div>
        {!readOnly ? (
          <div className="flex justify-end gap-2 border-t border-border pt-3">
            {onSave ? (
              <Button
                variant="outline"
                onClick={() => onSave(payload)}
                disabled={!complete || saving}
                loading={saving}
              >
                <Save className="h-4 w-4" />
                Save draft
              </Button>
            ) : null}
            {onFinalize ? (
              <Button
                onClick={() => onFinalize(payload)}
                disabled={!complete || finalizing}
                loading={finalizing}
              >
                <FileCheck className="h-4 w-4" />
                Finalize report
              </Button>
            ) : null}
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
