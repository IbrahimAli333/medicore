"use client";

import * as React from "react";

import { PatientSearchCombobox } from "@/components/patients/patient-search-combobox";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useI18n } from "@/i18n";
import { type Department } from "@/types/department";
import {
  type AdmissionSource,
  type BedStatus,
  type CareTeamAssignmentPayload,
  type CareTeamRole,
  type DischargePatientPayload,
  type InpatientAdmission,
  type InpatientAdmissionPayload,
  type InpatientBed,
  type InpatientTaskPayload,
  type InpatientTaskType,
  type InpatientSupplyUsagePayload,
  type InpatientVitalSignPayload,
  type OperationalPriority,
  type TransferPatientPayload,
} from "@/types/inpatient";
import { type InventoryItem } from "@/types/inventory";
import { type Patient } from "@/types/patient";
import { type Staff } from "@/types/staff";

const NONE = "none";

const ADMISSION_SOURCES: AdmissionSource[] = ["emergency", "ambulator", "transfer", "surgery"];
const PRIORITIES: OperationalPriority[] = ["routine", "urgent", "stat"];
const TASK_TYPES: InpatientTaskType[] = ["vitals", "medication", "assessment", "procedure", "discharge", "transfer", "rounding", "task"];
const CARE_ROLES: CareTeamRole[] = ["nurse", "charge_nurse", "care_team", "consulting", "attending"];
const BED_DISCHARGE_STATUSES: BedStatus[] = ["cleaning", "available", "maintenance"];

function optionalValue(value: string) {
  return value === NONE ? undefined : value;
}

function staffName(staff: Staff) {
  return [staff.firstName, staff.lastName].filter(Boolean).join(" ");
}

export function AdmissionWorkflowDialog({
  open,
  onOpenChange,
  patients,
  departments,
  doctors,
  nurses,
  wards,
  beds,
  onConfirm,
  loading,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  patients: Patient[];
  departments: Department[];
  doctors: Staff[];
  nurses: Staff[];
  wards: Array<{ id: string; name: string; code: string }>;
  beds: InpatientBed[];
  onConfirm: (payload: InpatientAdmissionPayload) => void | Promise<void>;
  loading?: boolean;
}) {
  const { t } = useI18n();
  const [patientId, setPatientId] = React.useState("");
  const [departmentId, setDepartmentId] = React.useState(NONE);
  const [attendingId, setAttendingId] = React.useState("");
  const [nurseId, setNurseId] = React.useState(NONE);
  const [source, setSource] = React.useState<AdmissionSource>("emergency");
  const [reason, setReason] = React.useState("");
  const [wardId, setWardId] = React.useState(NONE);
  const [bedId, setBedId] = React.useState(NONE);
  const [expectedDischargeAt, setExpectedDischargeAt] = React.useState("");
  const [notes, setNotes] = React.useState("");
  const [admitNow, setAdmitNow] = React.useState(true);
  const [isolation, setIsolation] = React.useState(false);
  const [icu, setIcu] = React.useState(false);

  React.useEffect(() => {
    if (!open) return;
    setPatientId("");
    setDepartmentId(NONE);
    setAttendingId("");
    setNurseId(NONE);
    setSource("emergency");
    setReason("");
    setWardId(NONE);
    setBedId(NONE);
    setExpectedDischargeAt("");
    setNotes("");
    setAdmitNow(true);
    setIsolation(false);
    setIcu(false);
  }, [open]);

  const availableBeds = beds.filter((bed) => {
    if (bed.status !== "available") return false;
    if (wardId !== NONE && bed.wardId !== wardId) return false;
    if (icu && !bed.isIcu) return false;
    if (isolation && !bed.isolation) return false;
    return true;
  });
  const selectedBed = beds.find((bed) => bed.id === bedId);
  const canSubmit = patientId && attendingId && reason.trim() && (!admitNow || bedId !== NONE);

  async function submit() {
    if (!canSubmit) return;
    await onConfirm({
      patientId,
      departmentId: optionalValue(departmentId),
      currentWardId: selectedBed?.wardId ?? optionalValue(wardId),
      currentRoomId: selectedBed?.roomId,
      currentBedId: optionalValue(bedId),
      attendingPhysicianId: attendingId,
      primaryNurseId: optionalValue(nurseId),
      admissionReason: reason.trim(),
      admissionSource: source,
      status: admitNow && bedId !== NONE ? "admitted" : "pending",
      admittedAt: admitNow && bedId !== NONE ? new Date().toISOString() : undefined,
      expectedDischargeAt: expectedDischargeAt || undefined,
      isolationRequired: isolation,
      isIcu: icu,
      notes,
    });
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-3xl">
        <DialogHeader>
          <DialogTitle>{t("pages.inpatient.admitPatient")}</DialogTitle>
        </DialogHeader>
        <div className="grid gap-3 md:grid-cols-2">
          <FormField label={t("pages.inpatient.patient")} required className="md:col-span-2">
            <PatientSearchCombobox patients={patients} value={patientId} onSelect={(patient) => setPatientId(patient.id)} onClear={() => setPatientId("")} placeholder={t("pages.inpatient.patientSearch")} />
          </FormField>
          <FormField label={t("common.department")}>
            <Select value={departmentId} onValueChange={setDepartmentId}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value={NONE}>{t("common.none")}</SelectItem>
                {departments.map((department) => <SelectItem key={department.id} value={department.id}>{department.name}</SelectItem>)}
              </SelectContent>
            </Select>
          </FormField>
          <FormField label={t("pages.inpatient.source")} required>
            <Select value={source} onValueChange={(value) => setSource(value as AdmissionSource)}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                {ADMISSION_SOURCES.map((item) => <SelectItem key={item} value={item}>{t(`inpatient.source.${item}` as never)}</SelectItem>)}
              </SelectContent>
            </Select>
          </FormField>
          <FormField label={t("pages.inpatient.attending")} required>
            <Select value={attendingId || NONE} onValueChange={(value) => setAttendingId(optionalValue(value) ?? "")}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value={NONE}>{t("pages.inpatient.selectPhysician")}</SelectItem>
                {doctors.map((doctor) => <SelectItem key={doctor.userId} value={doctor.userId}>{staffName(doctor)}</SelectItem>)}
              </SelectContent>
            </Select>
          </FormField>
          <FormField label={t("pages.inpatient.primaryNurse")}>
            <Select value={nurseId} onValueChange={setNurseId}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value={NONE}>{t("common.none")}</SelectItem>
                {nurses.map((nurse) => <SelectItem key={nurse.userId} value={nurse.userId}>{staffName(nurse)}</SelectItem>)}
              </SelectContent>
            </Select>
          </FormField>
          <FormField label={t("pages.inpatient.ward")}>
            <Select value={wardId} onValueChange={(value) => { setWardId(value); setBedId(NONE); }}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value={NONE}>{t("common.none")}</SelectItem>
                {wards.map((ward) => <SelectItem key={ward.id} value={ward.id}>{ward.name} - {ward.code}</SelectItem>)}
              </SelectContent>
            </Select>
          </FormField>
          <FormField label={t("pages.inpatient.bed")} required={admitNow}>
            <Select value={bedId} onValueChange={setBedId}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value={NONE}>{t("pages.inpatient.pendingBed")}</SelectItem>
                {availableBeds.map((bed) => (
                  <SelectItem key={bed.id} value={bed.id}>
                    {bed.ward?.name ?? bed.wardId.slice(0, 8)} / {bed.room?.roomNumber ?? bed.roomId.slice(0, 8)} / {bed.label ?? bed.bedNumber}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </FormField>
          <FormField label={t("pages.inpatient.expectedDischarge")}>
            <Input type="datetime-local" value={expectedDischargeAt} onChange={(event) => setExpectedDischargeAt(event.target.value)} />
          </FormField>
          <div className="grid gap-2 rounded-md border border-border p-3">
            <label className="flex items-center gap-2 text-sm">
              <Checkbox checked={admitNow} onCheckedChange={(checked) => setAdmitNow(checked === true)} />
              {t("pages.inpatient.admitNow")}
            </label>
            <label className="flex items-center gap-2 text-sm">
              <Checkbox checked={isolation} onCheckedChange={(checked) => setIsolation(checked === true)} />
              {t("pages.inpatient.isolationRequired")}
            </label>
            <label className="flex items-center gap-2 text-sm">
              <Checkbox checked={icu} onCheckedChange={(checked) => setIcu(checked === true)} />
              {t("pages.inpatient.icuRequired")}
            </label>
          </div>
          <FormField label={t("pages.inpatient.reason")} required className="md:col-span-2">
            <Textarea value={reason} onChange={(event) => setReason(event.target.value)} />
          </FormField>
          <FormField label={t("pages.inpatient.notes")} className="md:col-span-2">
            <Textarea value={notes} onChange={(event) => setNotes(event.target.value)} />
          </FormField>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>{t("common.cancel")}</Button>
          <Button loading={loading} disabled={!canSubmit || loading} onClick={submit}>{t("pages.inpatient.createAdmission")}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function TransferWorkflowDialog({
  open,
  onOpenChange,
  admission,
  admissions = [],
  beds,
  fixedBedId,
  icuOnly,
  onConfirm,
  loading,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  admission?: InpatientAdmission;
  admissions?: InpatientAdmission[];
  beds: InpatientBed[];
  fixedBedId?: string;
  icuOnly?: boolean;
  onConfirm: (admissionId: string, payload: TransferPatientPayload) => void | Promise<void>;
  loading?: boolean;
}) {
  const { t } = useI18n();
  const [admissionId, setAdmissionId] = React.useState(admission?.id ?? NONE);
  const [bedId, setBedId] = React.useState(fixedBedId ?? NONE);
  const [reason, setReason] = React.useState("");

  React.useEffect(() => {
    if (open) {
      setAdmissionId(admission?.id ?? NONE);
      setBedId(fixedBedId ?? NONE);
      setReason("");
    }
  }, [admission?.id, fixedBedId, open]);

  const availableBeds = beds.filter((bed) => bed.status === "available" && (!icuOnly || bed.isIcu));
  const selectedBed = beds.find((bed) => bed.id === bedId);
  const targetAdmissionId = admission?.id ?? optionalValue(admissionId);
  const canSubmit = Boolean(targetAdmissionId && bedId !== NONE && reason.trim());

  async function submit() {
    if (!canSubmit || !targetAdmissionId || !selectedBed) return;
    await onConfirm(targetAdmissionId, {
      bedId,
      wardId: selectedBed.wardId,
      roomId: selectedBed.roomId,
      reason: reason.trim(),
      occurredAt: new Date().toISOString(),
    });
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{icuOnly ? t("pages.inpatient.icuEscalation") : t("pages.inpatient.transferPatient")}</DialogTitle>
        </DialogHeader>
        <div className="grid gap-3">
          {!admission ? (
            <FormField label={t("pages.inpatient.admission")} required>
              <Select value={admissionId} onValueChange={setAdmissionId}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value={NONE}>{t("pages.inpatient.selectAdmission")}</SelectItem>
                  {admissions.map((item) => (
                    <SelectItem key={item.id} value={item.id}>
                      {item.admissionNumber} - {item.patient ? `${item.patient.firstName} ${item.patient.lastName}` : item.patientId.slice(0, 8)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </FormField>
          ) : null}
          <FormField label={t("pages.inpatient.targetBed")} required>
            <Select value={bedId} onValueChange={setBedId} disabled={Boolean(fixedBedId)}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value={NONE}>{t("pages.inpatient.selectBed")}</SelectItem>
                {availableBeds.map((bed) => (
                  <SelectItem key={bed.id} value={bed.id}>
                    {bed.ward?.name ?? bed.wardId.slice(0, 8)} / {bed.room?.roomNumber ?? bed.roomId.slice(0, 8)} / {bed.label ?? bed.bedNumber}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </FormField>
          <FormField label={t("pages.inpatient.reason")} required>
            <Textarea value={reason} onChange={(event) => setReason(event.target.value)} />
          </FormField>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>{t("common.cancel")}</Button>
          <Button loading={loading} disabled={!canSubmit || loading} onClick={submit}>{t("common.confirm")}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function DischargeWorkflowDialog({
  open,
  onOpenChange,
  deceased,
  onConfirm,
  loading,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  deceased?: boolean;
  onConfirm: (payload: DischargePatientPayload) => void | Promise<void>;
  loading?: boolean;
}) {
  const { t } = useI18n();
  const [disposition, setDisposition] = React.useState("");
  const [notes, setNotes] = React.useState("");
  const [bedStatus, setBedStatus] = React.useState<BedStatus>("cleaning");

  React.useEffect(() => {
    if (open) {
      setDisposition("");
      setNotes("");
      setBedStatus("cleaning");
    }
  }, [open]);

  async function submit() {
    await onConfirm({
      disposition,
      notes,
      bedStatus,
      dischargedAt: new Date().toISOString(),
    });
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{deceased ? t("pages.inpatient.markDeceased") : t("pages.inpatient.dischargePatient")}</DialogTitle>
        </DialogHeader>
        <div className="grid gap-3">
          <FormField label={t("pages.inpatient.disposition")}>
            <Input value={disposition} onChange={(event) => setDisposition(event.target.value)} />
          </FormField>
          <FormField label={t("pages.inpatient.bedAfterDischarge")}>
            <Select value={bedStatus} onValueChange={(value) => setBedStatus(value as BedStatus)}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                {BED_DISCHARGE_STATUSES.map((status) => <SelectItem key={status} value={status}>{t(`inpatient.bedStatus.${status}` as never)}</SelectItem>)}
              </SelectContent>
            </Select>
          </FormField>
          <FormField label={t("pages.inpatient.notes")}>
            <Textarea value={notes} onChange={(event) => setNotes(event.target.value)} />
          </FormField>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>{t("common.cancel")}</Button>
          <Button variant={deceased ? "destructive" : "default"} loading={loading} onClick={submit}>{t("common.confirm")}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function CareTeamAssignmentDialog({
  open,
  onOpenChange,
  staff,
  onConfirm,
  loading,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  staff: Staff[];
  onConfirm: (payload: CareTeamAssignmentPayload) => void | Promise<void>;
  loading?: boolean;
}) {
  const { t } = useI18n();
  const [staffProfileId, setStaffProfileId] = React.useState(NONE);
  const [role, setRole] = React.useState<CareTeamRole>("nurse");
  const [shiftStartAt, setShiftStartAt] = React.useState("");
  const [shiftEndAt, setShiftEndAt] = React.useState("");

  React.useEffect(() => {
    if (open) {
      setStaffProfileId(NONE);
      setRole("nurse");
      setShiftStartAt("");
      setShiftEndAt("");
    }
  }, [open]);

  async function submit() {
    if (staffProfileId === NONE) return;
    await onConfirm({
      staffProfileId,
      role,
      shiftStartAt: shiftStartAt || undefined,
      shiftEndAt: shiftEndAt || undefined,
      isActive: true,
    });
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader><DialogTitle>{t("pages.inpatient.assignCareTeam")}</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <FormField label={t("pages.inpatient.staff")} required>
            <Select value={staffProfileId} onValueChange={setStaffProfileId}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value={NONE}>{t("pages.inpatient.selectStaff")}</SelectItem>
                {staff.map((item) => <SelectItem key={item.id} value={item.id}>{staffName(item)}</SelectItem>)}
              </SelectContent>
            </Select>
          </FormField>
          <FormField label={t("pages.inpatient.careRole")} required>
            <Select value={role} onValueChange={(value) => setRole(value as CareTeamRole)}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                {CARE_ROLES.map((item) => <SelectItem key={item} value={item}>{t(`inpatient.careRole.${item}` as never)}</SelectItem>)}
              </SelectContent>
            </Select>
          </FormField>
          <div className="grid gap-3 sm:grid-cols-2">
            <FormField label={t("pages.inpatient.shiftStart")}>
              <Input type="datetime-local" value={shiftStartAt} onChange={(event) => setShiftStartAt(event.target.value)} />
            </FormField>
            <FormField label={t("pages.inpatient.shiftEnd")}>
              <Input type="datetime-local" value={shiftEndAt} onChange={(event) => setShiftEndAt(event.target.value)} />
            </FormField>
          </div>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>{t("common.cancel")}</Button>
          <Button loading={loading} disabled={staffProfileId === NONE || loading} onClick={submit}>{t("common.save")}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function VitalSignDialog({
  open,
  onOpenChange,
  admissionId,
  onConfirm,
  loading,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  admissionId: string;
  onConfirm: (payload: InpatientVitalSignPayload) => void | Promise<void>;
  loading?: boolean;
}) {
  const { t } = useI18n();
  const [values, setValues] = React.useState({
    temperatureC: "",
    heartRate: "",
    systolicBp: "",
    diastolicBp: "",
    respiratoryRate: "",
    oxygenSaturation: "",
    painScore: "",
    notes: "",
    isCritical: false,
  });

  React.useEffect(() => {
    if (open) {
      setValues({ temperatureC: "", heartRate: "", systolicBp: "", diastolicBp: "", respiratoryRate: "", oxygenSaturation: "", painScore: "", notes: "", isCritical: false });
    }
  }, [open]);

  async function submit() {
    await onConfirm({
      admissionId,
      recordedAt: new Date().toISOString(),
      temperatureC: values.temperatureC || undefined,
      heartRate: values.heartRate ? Number(values.heartRate) : undefined,
      systolicBp: values.systolicBp ? Number(values.systolicBp) : undefined,
      diastolicBp: values.diastolicBp ? Number(values.diastolicBp) : undefined,
      respiratoryRate: values.respiratoryRate ? Number(values.respiratoryRate) : undefined,
      oxygenSaturation: values.oxygenSaturation || undefined,
      painScore: values.painScore ? Number(values.painScore) : undefined,
      isCritical: values.isCritical,
      notes: values.notes,
    });
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader><DialogTitle>{t("pages.inpatient.recordVitals")}</DialogTitle></DialogHeader>
        <div className="grid gap-3 sm:grid-cols-3">
          <FormField label={t("pages.inpatient.temperature")}><Input value={values.temperatureC} onChange={(event) => setValues((current) => ({ ...current, temperatureC: event.target.value }))} /></FormField>
          <FormField label={t("pages.inpatient.heartRate")}><Input type="number" value={values.heartRate} onChange={(event) => setValues((current) => ({ ...current, heartRate: event.target.value }))} /></FormField>
          <FormField label={t("pages.inpatient.bp")}><div className="flex gap-2"><Input type="number" value={values.systolicBp} onChange={(event) => setValues((current) => ({ ...current, systolicBp: event.target.value }))} /><Input type="number" value={values.diastolicBp} onChange={(event) => setValues((current) => ({ ...current, diastolicBp: event.target.value }))} /></div></FormField>
          <FormField label={t("pages.inpatient.respiratoryRate")}><Input type="number" value={values.respiratoryRate} onChange={(event) => setValues((current) => ({ ...current, respiratoryRate: event.target.value }))} /></FormField>
          <FormField label={t("pages.inpatient.oxygen")}><Input value={values.oxygenSaturation} onChange={(event) => setValues((current) => ({ ...current, oxygenSaturation: event.target.value }))} /></FormField>
          <FormField label={t("pages.inpatient.pain")}><Input type="number" min={0} max={10} value={values.painScore} onChange={(event) => setValues((current) => ({ ...current, painScore: event.target.value }))} /></FormField>
          <label className="flex items-center gap-2 rounded-md border border-border p-3 text-sm sm:col-span-3">
            <Checkbox checked={values.isCritical} onCheckedChange={(checked) => setValues((current) => ({ ...current, isCritical: checked === true }))} />
            {t("pages.inpatient.criticalVitals")}
          </label>
          <FormField label={t("pages.inpatient.notes")} className="sm:col-span-3">
            <Textarea value={values.notes} onChange={(event) => setValues((current) => ({ ...current, notes: event.target.value }))} />
          </FormField>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>{t("common.cancel")}</Button>
          <Button loading={loading} onClick={submit}>{t("common.save")}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function InpatientTaskDialog({
  open,
  onOpenChange,
  admissionId,
  staff,
  onConfirm,
  loading,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  admissionId: string;
  staff: Staff[];
  onConfirm: (payload: InpatientTaskPayload) => void | Promise<void>;
  loading?: boolean;
}) {
  const { t } = useI18n();
  const [title, setTitle] = React.useState("");
  const [description, setDescription] = React.useState("");
  const [type, setType] = React.useState<InpatientTaskType>("task");
  const [priority, setPriority] = React.useState<OperationalPriority>("routine");
  const [assignedToId, setAssignedToId] = React.useState(NONE);
  const [dueAt, setDueAt] = React.useState("");

  React.useEffect(() => {
    if (open) {
      setTitle("");
      setDescription("");
      setType("task");
      setPriority("routine");
      setAssignedToId(NONE);
      setDueAt("");
    }
  }, [open]);

  async function submit() {
    if (!title.trim()) return;
    await onConfirm({
      admissionId,
      title: title.trim(),
      description,
      taskType: type,
      priority,
      assignedToId: optionalValue(assignedToId),
      dueAt: dueAt || undefined,
    });
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader><DialogTitle>{t("pages.inpatient.createTask")}</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <FormField label={t("pages.inpatient.taskTitle")} required><Input value={title} onChange={(event) => setTitle(event.target.value)} /></FormField>
          <div className="grid gap-3 sm:grid-cols-2">
            <FormField label={t("pages.inpatient.taskType")}>
              <Select value={type} onValueChange={(value) => setType(value as InpatientTaskType)}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>{TASK_TYPES.map((item) => <SelectItem key={item} value={item}>{t(`inpatient.taskType.${item}` as never)}</SelectItem>)}</SelectContent>
              </Select>
            </FormField>
            <FormField label={t("common.priority")}>
              <Select value={priority} onValueChange={(value) => setPriority(value as OperationalPriority)}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>{PRIORITIES.map((item) => <SelectItem key={item} value={item}>{t(`inpatient.priority.${item}` as never)}</SelectItem>)}</SelectContent>
              </Select>
            </FormField>
          </div>
          <FormField label={t("pages.inpatient.assignedTo")}>
            <Select value={assignedToId} onValueChange={setAssignedToId}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value={NONE}>{t("common.none")}</SelectItem>
                {staff.map((item) => <SelectItem key={item.userId} value={item.userId}>{staffName(item)}</SelectItem>)}
              </SelectContent>
            </Select>
          </FormField>
          <FormField label={t("pages.inpatient.dueAt")}><Input type="datetime-local" value={dueAt} onChange={(event) => setDueAt(event.target.value)} /></FormField>
          <FormField label={t("pages.inpatient.taskDescription")}><Textarea value={description} onChange={(event) => setDescription(event.target.value)} /></FormField>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>{t("common.cancel")}</Button>
          <Button loading={loading} disabled={!title.trim() || loading} onClick={submit}>{t("common.save")}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function SupplyUsageDialog({
  open,
  onOpenChange,
  items,
  onConfirm,
  loading,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  items: InventoryItem[];
  onConfirm: (payload: InpatientSupplyUsagePayload) => void | Promise<void>;
  loading?: boolean;
}) {
  const { t } = useI18n();
  const [itemId, setItemId] = React.useState(NONE);
  const [quantity, setQuantity] = React.useState("1");
  const [reason, setReason] = React.useState("");
  const [notes, setNotes] = React.useState("");

  React.useEffect(() => {
    if (open) {
      setItemId(NONE);
      setQuantity("1");
      setReason("");
      setNotes("");
    }
  }, [open]);

  async function submit() {
    if (itemId === NONE || Number(quantity) <= 0) return;
    await onConfirm({
      itemId,
      quantity,
      reason,
      notes,
    });
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader><DialogTitle>{t("pages.inpatient.consumeSupply")}</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <FormField label={t("pages.inventory.item")} required>
            <Select value={itemId} onValueChange={setItemId}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value={NONE}>{t("pages.inventory.selectItem")}</SelectItem>
                {items.map((item) => (
                  <SelectItem key={item.id} value={item.id}>{item.name} - {item.itemCode}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </FormField>
          <FormField label={t("pages.inventory.quantity")} required>
            <Input type="number" min={0.01} step="0.01" value={quantity} onChange={(event) => setQuantity(event.target.value)} />
          </FormField>
          <FormField label={t("pages.inventory.reason")}>
            <Input value={reason} onChange={(event) => setReason(event.target.value)} />
          </FormField>
          <FormField label={t("pages.inpatient.notes")}>
            <Textarea value={notes} onChange={(event) => setNotes(event.target.value)} />
          </FormField>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>{t("common.cancel")}</Button>
          <Button loading={loading} disabled={itemId === NONE || Number(quantity) <= 0 || loading} onClick={submit}>{t("common.save")}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
