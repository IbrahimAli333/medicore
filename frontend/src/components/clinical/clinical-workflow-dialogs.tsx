"use client";

import * as React from "react";

import { PatientSearchCombobox } from "@/components/patients/patient-search-combobox";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useI18n } from "@/i18n";
import { type Patient } from "@/types/patient";
import {
  type CarePlanPayload,
  type CarePlanProgressPayload,
  type ClinicalNoteAddendumPayload,
  type ClinicalNoteAmendPayload,
  type ClinicalNotePayload,
  type ClinicalNoteType,
  type ClinicalOrderActionPayload,
  type ClinicalOrderPayload,
  type ClinicalOrderType,
  type ClinicalPriority,
  type DischargeDisposition,
  type DischargeSummaryPayload,
} from "@/types/clinical";
import { type ImagingModality } from "@/types/imaging";

const NOTE_TYPES: ClinicalNoteType[] = [
  "doctor_note",
  "nurse_note",
  "soap",
  "progress",
  "admission",
  "discharge_summary",
  "operative_procedure",
  "consultation",
  "care_plan",
];
const ORDER_TYPES: ClinicalOrderType[] = ["medication", "laboratory", "imaging", "nursing", "diet_activity", "consultation"];
const PRIORITIES: ClinicalPriority[] = ["routine", "urgent", "stat"];
const IMAGING_MODALITIES: ImagingModality[] = ["XRAY", "CT", "MRI", "Ultrasound", "Mammography", "Nuclear medicine"];
const DISPOSITIONS: DischargeDisposition[] = ["home", "transfer", "deceased", "rehab", "nursing_facility"];

function firstPatientId(defaultPatientId?: string) {
  return defaultPatientId ?? "";
}

export function ClinicalNoteDialog({
  open,
  onOpenChange,
  patients,
  defaultPatientId,
  defaultVisitId,
  onConfirm,
  loading,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  patients: Patient[];
  defaultPatientId?: string;
  defaultVisitId?: string;
  onConfirm: (payload: ClinicalNotePayload) => void | Promise<void>;
  loading?: boolean;
}) {
  const { t } = useI18n();
  const [patientId, setPatientId] = React.useState(firstPatientId(defaultPatientId));
  const [noteType, setNoteType] = React.useState<ClinicalNoteType>("soap");
  const [title, setTitle] = React.useState("");
  const [body, setBody] = React.useState("");
  const [subjective, setSubjective] = React.useState("");
  const [objective, setObjective] = React.useState("");
  const [assessment, setAssessment] = React.useState("");
  const [plan, setPlan] = React.useState("");
  const [critical, setCritical] = React.useState(false);

  React.useEffect(() => {
    if (!open) return;
    setPatientId(firstPatientId(defaultPatientId));
    setNoteType("soap");
    setTitle("");
    setBody("");
    setSubjective("");
    setObjective("");
    setAssessment("");
    setPlan("");
    setCritical(false);
  }, [defaultPatientId, open]);

  const isSoap = noteType === "soap";
  const hasStructuredContent = [subjective, objective, assessment, plan].some((value) => value.trim().length > 0);
  const canSubmit = patientId && title.trim().length > 0 && (isSoap ? hasStructuredContent : body.trim().length > 0 || hasStructuredContent);

  async function submit() {
    if (!canSubmit) return;
    await onConfirm({
      patientId,
      visitId: defaultVisitId || undefined,
      noteType,
      title: title.trim(),
      body: body.trim() || undefined,
      subjective: subjective.trim() || undefined,
      objective: objective.trim() || undefined,
      assessment: assessment.trim() || undefined,
      plan: plan.trim() || undefined,
      isCritical: critical,
    });
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-4xl">
        <DialogHeader>
          <DialogTitle>{t("clinical.actions.newNote")}</DialogTitle>
        </DialogHeader>
        <div className="grid gap-3 md:grid-cols-2">
          <FormField label={t("pages.inpatient.patient")} required className="md:col-span-2">
            <PatientSearchCombobox
              patients={patients}
              value={patientId}
              onSelect={(patient) => setPatientId(patient.id)}
              onClear={() => setPatientId("")}
              placeholder={t("pages.inpatient.patientSearch")}
            />
          </FormField>
          <FormField label={t("clinical.fields.noteType")} required>
            <Select value={noteType} onValueChange={(value) => setNoteType(value as ClinicalNoteType)}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                {NOTE_TYPES.map((type) => <SelectItem key={type} value={type}>{t(`clinical.noteType.${type}` as never)}</SelectItem>)}
              </SelectContent>
            </Select>
          </FormField>
          <FormField label={t("clinical.fields.title")} required>
            <Input value={title} onChange={(event) => setTitle(event.target.value)} />
          </FormField>
          {isSoap ? null : (
            <FormField label={t("clinical.fields.body")} className="md:col-span-2">
              <Textarea value={body} onChange={(event) => setBody(event.target.value)} rows={5} />
            </FormField>
          )}
          <FormField label={t("clinical.soap.subjective")}>
            <Textarea value={subjective} onChange={(event) => setSubjective(event.target.value)} rows={4} />
          </FormField>
          <FormField label={t("clinical.soap.objective")}>
            <Textarea value={objective} onChange={(event) => setObjective(event.target.value)} rows={4} />
          </FormField>
          <FormField label={t("clinical.soap.assessment")}>
            <Textarea value={assessment} onChange={(event) => setAssessment(event.target.value)} rows={4} />
          </FormField>
          <FormField label={t("clinical.soap.plan")}>
            <Textarea value={plan} onChange={(event) => setPlan(event.target.value)} rows={4} />
          </FormField>
          <label className="flex items-center gap-2 rounded-md border border-border p-3 text-sm md:col-span-2">
            <Checkbox checked={critical} onCheckedChange={(checked) => setCritical(checked === true)} />
            {t("clinical.fields.critical")}
          </label>
        </div>
        <DialogFooter className="gap-2 sm:gap-2">
          <Button variant="ghost" onClick={() => onOpenChange(false)} disabled={loading}>{t("common.cancel")}</Button>
          <Button loading={loading} disabled={!canSubmit || loading} onClick={submit}>{t("common.save")}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function ClinicalOrderDialog({
  open,
  onOpenChange,
  patients,
  defaultPatientId,
  defaultVisitId,
  onConfirm,
  loading,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  patients: Patient[];
  defaultPatientId?: string;
  defaultVisitId?: string;
  onConfirm: (payload: ClinicalOrderPayload) => void | Promise<void>;
  loading?: boolean;
}) {
  const { t } = useI18n();
  const [patientId, setPatientId] = React.useState(firstPatientId(defaultPatientId));
  const [orderType, setOrderType] = React.useState<ClinicalOrderType>("laboratory");
  const [priority, setPriority] = React.useState<ClinicalPriority>("routine");
  const [title, setTitle] = React.useState("");
  const [instructions, setInstructions] = React.useState("");
  const [indication, setIndication] = React.useState("");
  const [dueAt, setDueAt] = React.useState("");
  const [modality, setModality] = React.useState<ImagingModality>("XRAY");
  const [bodyPart, setBodyPart] = React.useState("");
  const [studyDescription, setStudyDescription] = React.useState("");

  React.useEffect(() => {
    if (!open) return;
    setPatientId(firstPatientId(defaultPatientId));
    setOrderType("laboratory");
    setPriority("routine");
    setTitle("");
    setInstructions("");
    setIndication("");
    setDueAt("");
    setModality("XRAY");
    setBodyPart("");
    setStudyDescription("");
  }, [defaultPatientId, open]);

  const isImagingOrder = orderType === "imaging";
  const trimmedIndication = indication.trim();
  const trimmedBodyPart = bodyPart.trim();
  const trimmedStudyDescription = studyDescription.trim();
  const canSubmit = Boolean(
    patientId &&
    title.trim().length > 0 &&
    (!isImagingOrder || (trimmedBodyPart.length > 0 && trimmedStudyDescription.length > 0 && trimmedIndication.length > 0)),
  );
  async function submit() {
    if (!canSubmit) return;
    await onConfirm({
      patientId,
      visitId: defaultVisitId || undefined,
      orderType,
      priority,
      title: title.trim(),
      instructions: instructions.trim() || undefined,
      clinicalIndication: trimmedIndication || undefined,
      dueAt: dueAt || undefined,
      imagingOrder: isImagingOrder
        ? {
            modality,
            priority,
            bodyPart: trimmedBodyPart,
            studyDescription: trimmedStudyDescription,
            clinicalIndication: trimmedIndication,
          }
        : undefined,
    });
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-3xl">
        <DialogHeader>
          <DialogTitle>{t("clinical.actions.newOrder")}</DialogTitle>
        </DialogHeader>
        <div className="grid gap-3 md:grid-cols-2">
          <FormField label={t("pages.inpatient.patient")} required className="md:col-span-2">
            <PatientSearchCombobox
              patients={patients}
              value={patientId}
              onSelect={(patient) => setPatientId(patient.id)}
              onClear={() => setPatientId("")}
              placeholder={t("pages.inpatient.patientSearch")}
            />
          </FormField>
          <FormField label={t("clinical.fields.orderType")} htmlFor="clinical-order-type" required>
            <Select value={orderType} onValueChange={(value) => setOrderType(value as ClinicalOrderType)}>
              <SelectTrigger id="clinical-order-type"><SelectValue /></SelectTrigger>
              <SelectContent>
                {ORDER_TYPES.map((type) => <SelectItem key={type} value={type}>{t(`clinical.orderType.${type}` as never)}</SelectItem>)}
              </SelectContent>
            </Select>
          </FormField>
          <FormField label={t("common.priority")} htmlFor="clinical-order-priority" required>
            <Select value={priority} onValueChange={(value) => setPriority(value as ClinicalPriority)}>
              <SelectTrigger id="clinical-order-priority"><SelectValue /></SelectTrigger>
              <SelectContent>
                {PRIORITIES.map((item) => <SelectItem key={item} value={item}>{t(`clinical.priority.${item}` as never)}</SelectItem>)}
              </SelectContent>
            </Select>
          </FormField>
          <FormField label={t("clinical.fields.title")} htmlFor="clinical-order-title" required className="md:col-span-2">
            <Input id="clinical-order-title" value={title} onChange={(event) => setTitle(event.target.value)} />
          </FormField>
          {isImagingOrder ? (
            <>
              <FormField label={t("clinical.fields.modality")} htmlFor="clinical-order-modality" required>
                <Select value={modality} onValueChange={(value) => setModality(value as ImagingModality)}>
                  <SelectTrigger id="clinical-order-modality"><SelectValue /></SelectTrigger>
                  <SelectContent>
                    {IMAGING_MODALITIES.map((item) => <SelectItem key={item} value={item}>{item}</SelectItem>)}
                  </SelectContent>
                </Select>
              </FormField>
              <FormField label={t("clinical.fields.bodyPart")} htmlFor="clinical-order-body-part" required>
                <Input id="clinical-order-body-part" value={bodyPart} onChange={(event) => setBodyPart(event.target.value)} />
              </FormField>
              <FormField label={t("clinical.fields.studyDescription")} htmlFor="clinical-order-study-description" required className="md:col-span-2">
                <Textarea id="clinical-order-study-description" value={studyDescription} onChange={(event) => setStudyDescription(event.target.value)} rows={3} />
              </FormField>
            </>
          ) : null}
          <FormField label={t("clinical.fields.instructions")} htmlFor="clinical-order-instructions" className="md:col-span-2">
            <Textarea id="clinical-order-instructions" value={instructions} onChange={(event) => setInstructions(event.target.value)} rows={4} />
          </FormField>
          <FormField label={t("clinical.fields.indication")} htmlFor="clinical-order-indication" required={isImagingOrder}>
            <Textarea id="clinical-order-indication" value={indication} onChange={(event) => setIndication(event.target.value)} rows={3} />
          </FormField>
          <FormField label={t("clinical.fields.dueAt")} htmlFor="clinical-order-due-at">
            <Input id="clinical-order-due-at" type="datetime-local" value={dueAt} onChange={(event) => setDueAt(event.target.value)} />
          </FormField>
        </div>
        <DialogFooter className="gap-2 sm:gap-2">
          <Button variant="ghost" onClick={() => onOpenChange(false)} disabled={loading}>{t("common.cancel")}</Button>
          <Button loading={loading} disabled={!canSubmit || loading} onClick={submit}>{t("clinical.actions.placeOrder")}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function CarePlanDialog({
  open,
  onOpenChange,
  patients,
  defaultPatientId,
  onConfirm,
  loading,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  patients: Patient[];
  defaultPatientId?: string;
  onConfirm: (payload: CarePlanPayload) => void | Promise<void>;
  loading?: boolean;
}) {
  const { t } = useI18n();
  const [patientId, setPatientId] = React.useState(firstPatientId(defaultPatientId));
  const [title, setTitle] = React.useState("");
  const [diagnosis, setDiagnosis] = React.useState("");
  const [summary, setSummary] = React.useState("");
  const [goal, setGoal] = React.useState("");
  const [intervention, setIntervention] = React.useState("");
  const [reassessment, setReassessment] = React.useState("");

  React.useEffect(() => {
    if (!open) return;
    setPatientId(firstPatientId(defaultPatientId));
    setTitle("");
    setDiagnosis("");
    setSummary("");
    setGoal("");
    setIntervention("");
    setReassessment("");
  }, [defaultPatientId, open]);

  const canSubmit = patientId && title.trim().length > 0 && goal.trim().length > 0;
  async function submit() {
    if (!canSubmit) return;
    await onConfirm({
      patientId,
      title: title.trim(),
      diagnosis: diagnosis.trim() || undefined,
      summary: summary.trim() || undefined,
      nextReassessmentAt: reassessment || undefined,
      goals: [{ description: goal.trim(), status: "active" }],
      interventions: intervention.trim() ? [{ description: intervention.trim(), status: "active" }] : [],
    });
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-3xl">
        <DialogHeader>
          <DialogTitle>{t("clinical.actions.newCarePlan")}</DialogTitle>
        </DialogHeader>
        <div className="grid gap-3 md:grid-cols-2">
          <FormField label={t("pages.inpatient.patient")} required className="md:col-span-2">
            <PatientSearchCombobox patients={patients} value={patientId} onSelect={(patient) => setPatientId(patient.id)} onClear={() => setPatientId("")} placeholder={t("pages.inpatient.patientSearch")} />
          </FormField>
          <FormField label={t("clinical.fields.title")} required>
            <Input value={title} onChange={(event) => setTitle(event.target.value)} />
          </FormField>
          <FormField label={t("clinical.fields.diagnosis")}>
            <Input value={diagnosis} onChange={(event) => setDiagnosis(event.target.value)} />
          </FormField>
          <FormField label={t("clinical.fields.summary")} className="md:col-span-2">
            <Textarea value={summary} onChange={(event) => setSummary(event.target.value)} rows={3} />
          </FormField>
          <FormField label={t("clinical.fields.goal")} required>
            <Textarea value={goal} onChange={(event) => setGoal(event.target.value)} rows={3} />
          </FormField>
          <FormField label={t("clinical.fields.intervention")}>
            <Textarea value={intervention} onChange={(event) => setIntervention(event.target.value)} rows={3} />
          </FormField>
          <FormField label={t("clinical.fields.reassessment")}>
            <Input type="datetime-local" value={reassessment} onChange={(event) => setReassessment(event.target.value)} />
          </FormField>
        </div>
        <DialogFooter className="gap-2 sm:gap-2">
          <Button variant="ghost" onClick={() => onOpenChange(false)} disabled={loading}>{t("common.cancel")}</Button>
          <Button loading={loading} disabled={!canSubmit || loading} onClick={submit}>{t("common.save")}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function DischargeSummaryDialog({
  open,
  onOpenChange,
  patients,
  defaultPatientId,
  onConfirm,
  loading,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  patients: Patient[];
  defaultPatientId?: string;
  onConfirm: (payload: DischargeSummaryPayload) => void | Promise<void>;
  loading?: boolean;
}) {
  const { t } = useI18n();
  const [patientId, setPatientId] = React.useState(firstPatientId(defaultPatientId));
  const [disposition, setDisposition] = React.useState<DischargeDisposition>("home");
  const [summary, setSummary] = React.useState("");
  const [instructions, setInstructions] = React.useState("");
  const [followUp, setFollowUp] = React.useState("");

  React.useEffect(() => {
    if (!open) return;
    setPatientId(firstPatientId(defaultPatientId));
    setDisposition("home");
    setSummary("");
    setInstructions("");
    setFollowUp("");
  }, [defaultPatientId, open]);

  const canSubmit = patientId && summary.trim().length > 0;
  async function submit() {
    if (!canSubmit) return;
    await onConfirm({
      patientId,
      disposition,
      summary: summary.trim(),
      dischargeInstructions: instructions.trim() || undefined,
      followUpPlan: followUp.trim() || undefined,
    });
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-3xl">
        <DialogHeader>
          <DialogTitle>{t("clinical.actions.newDischargeSummary")}</DialogTitle>
        </DialogHeader>
        <div className="grid gap-3 md:grid-cols-2">
          <FormField label={t("pages.inpatient.patient")} required className="md:col-span-2">
            <PatientSearchCombobox patients={patients} value={patientId} onSelect={(patient) => setPatientId(patient.id)} onClear={() => setPatientId("")} placeholder={t("pages.inpatient.patientSearch")} />
          </FormField>
          <FormField label={t("clinical.fields.disposition")} required>
            <Select value={disposition} onValueChange={(value) => setDisposition(value as DischargeDisposition)}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                {DISPOSITIONS.map((item) => <SelectItem key={item} value={item}>{t(`clinical.disposition.${item}` as never)}</SelectItem>)}
              </SelectContent>
            </Select>
          </FormField>
          <FormField label={t("clinical.fields.summary")} required className="md:col-span-2">
            <Textarea value={summary} onChange={(event) => setSummary(event.target.value)} rows={4} />
          </FormField>
          <FormField label={t("clinical.fields.dischargeInstructions")}>
            <Textarea value={instructions} onChange={(event) => setInstructions(event.target.value)} rows={4} />
          </FormField>
          <FormField label={t("clinical.fields.followUp")}>
            <Textarea value={followUp} onChange={(event) => setFollowUp(event.target.value)} rows={4} />
          </FormField>
        </div>
        <DialogFooter className="gap-2 sm:gap-2">
          <Button variant="ghost" onClick={() => onOpenChange(false)} disabled={loading}>{t("common.cancel")}</Button>
          <Button loading={loading} disabled={!canSubmit || loading} onClick={submit}>{t("common.save")}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function ClinicalAddendumDialog({
  open,
  onOpenChange,
  onConfirm,
  loading,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: (payload: ClinicalNoteAddendumPayload) => void | Promise<void>;
  loading?: boolean;
}) {
  const { t } = useI18n();
  const [content, setContent] = React.useState("");
  const [signImmediately, setSignImmediately] = React.useState(true);
  React.useEffect(() => {
    if (!open) return;
    setContent("");
    setSignImmediately(true);
  }, [open]);
  const canSubmit = content.trim().length > 0;
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader><DialogTitle>{t("clinical.actions.addAddendum")}</DialogTitle></DialogHeader>
        <div className="space-y-3">
          <FormField label={t("clinical.fields.addendum")} required>
            <Textarea value={content} onChange={(event) => setContent(event.target.value)} rows={5} />
          </FormField>
          <label className="flex items-center gap-2 text-sm">
            <Checkbox checked={signImmediately} onCheckedChange={(checked) => setSignImmediately(checked === true)} />
            {t("clinical.fields.signImmediately")}
          </label>
        </div>
        <DialogFooter className="gap-2 sm:gap-2">
          <Button variant="ghost" onClick={() => onOpenChange(false)} disabled={loading}>{t("common.cancel")}</Button>
          <Button loading={loading} disabled={!canSubmit || loading} onClick={() => onConfirm({ content: content.trim(), signImmediately })}>{t("common.save")}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function ClinicalAmendDialog({
  open,
  onOpenChange,
  onConfirm,
  loading,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: (payload: ClinicalNoteAmendPayload) => void | Promise<void>;
  loading?: boolean;
}) {
  const { t } = useI18n();
  const [reason, setReason] = React.useState("");
  const [body, setBody] = React.useState("");
  React.useEffect(() => {
    if (!open) return;
    setReason("");
    setBody("");
  }, [open]);
  const canSubmit = reason.trim().length >= 3 && body.trim().length > 0;
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader><DialogTitle>{t("clinical.actions.amendNote")}</DialogTitle></DialogHeader>
        <div className="space-y-3">
          <FormField label={t("clinical.fields.reason")} required>
            <Input value={reason} onChange={(event) => setReason(event.target.value)} />
          </FormField>
          <FormField label={t("clinical.fields.amendedText")} required>
            <Textarea value={body} onChange={(event) => setBody(event.target.value)} rows={5} />
          </FormField>
        </div>
        <DialogFooter className="gap-2 sm:gap-2">
          <Button variant="ghost" onClick={() => onOpenChange(false)} disabled={loading}>{t("common.cancel")}</Button>
          <Button loading={loading} disabled={!canSubmit || loading} onClick={() => onConfirm({ reason: reason.trim(), body: body.trim() })}>{t("clinical.actions.amendNote")}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function ClinicalOrderActionDialog({
  open,
  onOpenChange,
  action,
  onConfirm,
  loading,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  action: "acknowledge" | "start" | "complete" | "cancel";
  onConfirm: (payload: ClinicalOrderActionPayload) => void | Promise<void>;
  loading?: boolean;
}) {
  const { t } = useI18n();
  const [notes, setNotes] = React.useState("");
  React.useEffect(() => {
    if (!open) return;
    setNotes("");
  }, [open]);
  const cancelling = action === "cancel";
  const canSubmit = !cancelling || notes.trim().length > 0;
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader><DialogTitle>{t(`clinical.actions.order.${action}` as never)}</DialogTitle></DialogHeader>
        <FormField label={cancelling ? t("clinical.fields.cancelReason") : t("clinical.fields.notes")} required={cancelling}>
          <Textarea value={notes} onChange={(event) => setNotes(event.target.value)} rows={4} />
        </FormField>
        <DialogFooter className="gap-2 sm:gap-2">
          <Button variant="ghost" onClick={() => onOpenChange(false)} disabled={loading}>{t("common.cancel")}</Button>
          <Button variant={cancelling ? "destructive" : "default"} loading={loading} disabled={!canSubmit || loading} onClick={() => onConfirm(cancelling ? { cancelReason: notes.trim() } : { notes: notes.trim() || undefined })}>
            {t("common.confirm")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function CarePlanProgressDialog({
  open,
  onOpenChange,
  onConfirm,
  loading,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onConfirm: (payload: CarePlanProgressPayload) => void | Promise<void>;
  loading?: boolean;
}) {
  const { t } = useI18n();
  const [progressNote, setProgressNote] = React.useState("");
  const [status, setStatus] = React.useState("");
  React.useEffect(() => {
    if (!open) return;
    setProgressNote("");
    setStatus("");
  }, [open]);
  const canSubmit = progressNote.trim().length > 0;
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader><DialogTitle>{t("clinical.actions.addProgress")}</DialogTitle></DialogHeader>
        <div className="space-y-3">
          <FormField label={t("clinical.fields.progress")} required>
            <Textarea value={progressNote} onChange={(event) => setProgressNote(event.target.value)} rows={5} />
          </FormField>
          <FormField label={t("common.status")}>
            <Input value={status} onChange={(event) => setStatus(event.target.value)} />
          </FormField>
        </div>
        <DialogFooter className="gap-2 sm:gap-2">
          <Button variant="ghost" onClick={() => onOpenChange(false)} disabled={loading}>{t("common.cancel")}</Button>
          <Button loading={loading} disabled={!canSubmit || loading} onClick={() => onConfirm({ progressNote: progressNote.trim(), status: status.trim() || undefined })}>{t("common.save")}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
