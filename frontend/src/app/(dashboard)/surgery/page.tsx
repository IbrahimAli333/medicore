"use client";

import {
  Activity,
  AlertTriangle,
  Bed,
  CalendarClock,
  ClipboardCheck,
  FilePlus2,
  PackageCheck,
  RefreshCcw,
  Scissors,
  ShieldAlert,
  Stethoscope,
  Syringe,
  Timer,
  UserCheck,
  XCircle,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import * as React from "react";

import { CapabilityGate } from "@/components/auth/capability-gate";
import { StatCard } from "@/components/dashboard/stat-card";
import { Breadcrumbs } from "@/components/layout/breadcrumbs";
import { DataTable, type Column } from "@/components/shared/data-table";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { FilterBar } from "@/components/shared/filter-bar";
import { PageHeader } from "@/components/shared/page-header";
import { RowActions, type RowAction } from "@/components/shared/row-actions";
import {
  ImplantBadge,
  ORRoomStatusBadge,
  ORRoomTypeBadge,
  PACUStatusBadge,
  PostOpStatusBadge,
  PreOpStatusBadge,
  SurgicalCaseStatusBadge,
  SurgicalCaseTypeBadge,
  SurgicalPriorityBadge,
} from "@/components/surgery/surgery-badges";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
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
import { useI18n, type TranslationKey } from "@/i18n";
import { getApiErrorMessage } from "@/lib/api/errors";
import { hasCapability } from "@/lib/auth/permissions";
import { ROLES } from "@/lib/constants/roles";
import { useDepartments } from "@/lib/hooks/use-departments";
import { usePatients } from "@/lib/hooks/use-patients";
import {
  useCancelSurgicalCase,
  useConsumeSurgicalSupply,
  useCreateSurgicalCase,
  useDischargeFromPacu,
  useEndSurgicalCase,
  useORRooms,
  useRecordAnesthesiaEvent,
  useRecordSurgicalComplication,
  useScheduleSurgicalCase,
  useStartSurgicalCase,
  useSurgeryCalendar,
  useSurgeryDashboard,
  useSurgeryOptions,
  useSurgicalCases,
  useTransferSurgicalCaseToPacu,
  useUpdateORRoomStatus,
  useUpdatePacuStatus,
  useUpdateSurgicalChecklist,
} from "@/lib/hooks/use-surgery";
import { useUrlState } from "@/lib/hooks/use-url-state";
import { surgeryInitialTab } from "@/lib/utils/surgery-route";
import { cn } from "@/lib/utils/cn";
import { formatRelative } from "@/lib/utils/format";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { useAuthStore } from "@/store/auth-store";
import { type Patient } from "@/types/patient";
import {
  type ORRoom,
  type ORRoomStatus,
  type PACUStatus,
  type SurgicalCase,
  type SurgicalCasePayload,
  type SurgicalCaseStatus,
  type SurgicalCaseType,
  type SurgicalChecklistPayload,
  type SurgicalComplicationSeverity,
  type SurgicalPriority,
  type SurgicalSupplyUsagePayload,
  type SurgeryInventoryItemOption,
  type SurgeryStockLocationOption,
  type SurgeryUserSummary,
} from "@/types/surgery";

const NONE = "__none__";

const CASE_STATUSES: SurgicalCaseStatus[] = [
  "requested",
  "scheduled",
  "pre_op",
  "patient_arriving",
  "in_operation",
  "closing",
  "pacu",
  "completed",
  "cancelled",
];
const CASE_TYPES: SurgicalCaseType[] = ["elective", "emergency"];
const PRIORITIES: SurgicalPriority[] = ["routine", "urgent", "emergent", "stat"];
const ROOM_STATUSES: ORRoomStatus[] = [
  "available",
  "preparing",
  "patient_arriving",
  "in_operation",
  "closing",
  "cleaning",
  "out_of_service",
];
const PACU_STATUSES: PACUStatus[] = [
  "assigned",
  "recovering",
  "ready_for_transfer",
  "transferred_inpatient",
  "discharged",
];
const COMPLICATION_SEVERITIES: SurgicalComplicationSeverity[] = ["minor", "moderate", "major", "critical"];

const ROLE_BOARD_KEYS: Record<string, TranslationKey> = {
  surgeon: "surgery.roleBoard.surgeon",
  surgeon_board: "surgery.roleBoard.surgeon",
  anesthesia: "surgery.roleBoard.anesthesia",
  anesthesia_board: "surgery.roleBoard.anesthesia",
  or_nurse: "surgery.roleBoard.or_nurse",
  charge_nurse: "surgery.roleBoard.charge_nurse",
  or_charge_nurse: "surgery.roleBoard.charge_nurse",
  or_operations: "surgery.roleBoard.or_operations",
  or_inventory: "surgery.roleBoard.or_inventory",
};

const CHECKLIST_FIELDS: Array<{ key: Exclude<keyof SurgicalChecklistPayload, "notes">; label: TranslationKey }> = [
  { key: "consentSigned", label: "surgery.checklist.consentSigned" },
  { key: "labsComplete", label: "surgery.checklist.labsComplete" },
  { key: "imagingComplete", label: "surgery.checklist.imagingComplete" },
  { key: "anesthesiaClearance", label: "surgery.checklist.anesthesiaClearance" },
  { key: "bloodAvailability", label: "surgery.checklist.bloodAvailability" },
  { key: "allergiesReviewed", label: "surgery.checklist.allergiesReviewed" },
  { key: "medicationHolds", label: "surgery.checklist.medicationHolds" },
  { key: "npoConfirmed", label: "surgery.checklist.npoConfirmed" },
];

type ChecklistForm = Record<Exclude<keyof SurgicalChecklistPayload, "notes">, boolean> & { notes: string };

type CreateForm = {
  patientId: string;
  departmentId: string;
  roomId: string;
  caseType: SurgicalCaseType;
  procedureType: string;
  surgicalSpecialty: string;
  priority: SurgicalPriority;
  diagnosis: string;
  scheduledStartAt: string;
  estimatedDurationMinutes: string;
  turnoverMinutes: string;
  surgeonId: string;
  assistantSurgeonId: string;
  anesthesiologistId: string;
  scrubNurseId: string;
  circulatingNurseId: string;
  orTechnicianId: string;
};

type SupplyForm = {
  itemId: string;
  locationId: string;
  quantity: string;
  stockLotId: string;
  surgicalKitCode: string;
  isImplant: boolean;
  implantName: string;
  implantSerialNumber: string;
  implantLotNumber: string;
  implantManufacturer: string;
  deviceIssue: string;
  reason: string;
  notes: string;
};

const EMPTY_CREATE_FORM: CreateForm = {
  patientId: "",
  departmentId: "",
  roomId: "",
  caseType: "elective",
  procedureType: "",
  surgicalSpecialty: "",
  priority: "routine",
  diagnosis: "",
  scheduledStartAt: "",
  estimatedDurationMinutes: "90",
  turnoverMinutes: "30",
  surgeonId: "",
  assistantSurgeonId: "",
  anesthesiologistId: "",
  scrubNurseId: "",
  circulatingNurseId: "",
  orTechnicianId: "",
};

const EMPTY_CHECKLIST_FORM: ChecklistForm = {
  consentSigned: false,
  labsComplete: false,
  imagingComplete: false,
  anesthesiaClearance: false,
  bloodAvailability: false,
  allergiesReviewed: false,
  medicationHolds: false,
  npoConfirmed: false,
  notes: "",
};

const EMPTY_SUPPLY_FORM: SupplyForm = {
  itemId: "",
  locationId: "",
  quantity: "1",
  stockLotId: "",
  surgicalKitCode: "",
  isImplant: false,
  implantName: "",
  implantSerialNumber: "",
  implantLotNumber: "",
  implantManufacturer: "",
  deviceIssue: "",
  reason: "",
  notes: "",
};

function optional(value: string | undefined) {
  const trimmed = value?.trim();
  return trimmed && trimmed !== NONE ? trimmed : undefined;
}

function toIso(value: string) {
  return value ? new Date(value).toISOString() : undefined;
}

function toLocalInput(value?: string) {
  if (!value) return "";
  const date = new Date(value);
  const offset = date.getTimezoneOffset() * 60_000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 16);
}

function patientName(surgicalCase: SurgicalCase) {
  if (!surgicalCase.patient) return surgicalCase.patientId.slice(0, 8);
  return `${surgicalCase.patient.firstName} ${surgicalCase.patient.lastName}`;
}

function patientOptionLabel(patient: Patient) {
  return `${patient.lastName}, ${patient.firstName} - ${patient.mrn}`;
}

function staffName(staff: SurgeryUserSummary) {
  return staff.fullName;
}

function roomLabel(room?: ORRoom) {
  if (!room) return "-";
  return [room.roomNumber, room.name].filter(Boolean).join(" / ");
}

function checklistProgress(surgicalCase: SurgicalCase) {
  const checklist = surgicalCase.checklist;
  if (!checklist) return { complete: 0, total: CHECKLIST_FIELDS.length };
  const complete = CHECKLIST_FIELDS.filter(({ key }) => Boolean(checklist[key])).length;
  return { complete, total: CHECKLIST_FIELDS.length };
}

function calendarWindow() {
  const start = new Date();
  start.setHours(0, 0, 0, 0);
  const end = new Date(start);
  end.setDate(end.getDate() + 7);
  return { startAt: start.toISOString(), endAt: end.toISOString() };
}

export default function SurgeryPage() {
  const pathname = usePathname();
  const { t, formatDate, formatNumber } = useI18n();
  const role = useAuthStore((state) => state.user?.role);
  const canManage = hasCapability(role, "SURGERY_MANAGE");
  const [filters, setFilters, resetFilters] = useUrlState({
    search: "",
    status: "all",
    priority: "all",
    type: "all",
    room: "all",
    department: "all",
  });
  const [page, setPage] = React.useState(1);
  const [createOpen, setCreateOpen] = React.useState(false);
  const [createForm, setCreateForm] = React.useState<CreateForm>(EMPTY_CREATE_FORM);
  const [selectedCase, setSelectedCase] = React.useState<SurgicalCase | null>(null);
  const [scheduleCase, setScheduleCase] = React.useState<SurgicalCase | null>(null);
  const [checklistCase, setChecklistCase] = React.useState<SurgicalCase | null>(null);
  const [checklistForm, setChecklistForm] = React.useState<ChecklistForm>(EMPTY_CHECKLIST_FORM);
  const [finishCase, setFinishCase] = React.useState<SurgicalCase | null>(null);
  const [cancelCase, setCancelCase] = React.useState<SurgicalCase | null>(null);
  const [pacuCase, setPacuCase] = React.useState<SurgicalCase | null>(null);
  const [supplyCase, setSupplyCase] = React.useState<SurgicalCase | null>(null);
  const [anesthesiaCase, setAnesthesiaCase] = React.useState<SurgicalCase | null>(null);
  const [complicationCase, setComplicationCase] = React.useState<SurgicalCase | null>(null);
  const [cancelReason, setCancelReason] = React.useState("");
  const [finishForm, setFinishForm] = React.useState({ intraOpNotes: "", procedureSummary: "", anesthesiaNotes: "", postOpInstructions: "", pacuBay: "" });
  const [pacuForm, setPacuForm] = React.useState({ pacuBay: "", pacuStatus: "recovering" as PACUStatus, destination: "", destinationDepartmentId: "", createInpatientAdmission: false, postOpInstructions: "" });
  const [supplyForm, setSupplyForm] = React.useState<SupplyForm>(EMPTY_SUPPLY_FORM);
  const [anesthesiaForm, setAnesthesiaForm] = React.useState({ eventType: "", eventTime: "", medication: "", notes: "" });
  const [complicationForm, setComplicationForm] = React.useState({ complicationType: "", severity: "minor" as SurgicalComplicationSeverity, description: "", occurredAt: "", resolved: false, resolutionNotes: "" });

  const selectedDepartmentId = filters.department === "all" ? undefined : filters.department;
  const selectedRoomId = filters.room === "all" ? undefined : filters.room;
  const windowRange = React.useMemo(calendarWindow, []);

  const dashboardQuery = useSurgeryDashboard({ departmentId: selectedDepartmentId });
  const casesQuery = useSurgicalCases({
    page,
    pageSize: 25,
    search: filters.search,
    departmentId: selectedDepartmentId,
    roomId: selectedRoomId,
    status: filters.status === "all" ? undefined : (filters.status as SurgicalCaseStatus),
    priority: filters.priority === "all" ? undefined : (filters.priority as SurgicalPriority),
    caseType: filters.type === "all" ? undefined : (filters.type as SurgicalCaseType),
  });
  const calendarQuery = useSurgeryCalendar({ ...windowRange, departmentId: selectedDepartmentId, roomId: selectedRoomId });
  const roomsQuery = useORRooms({ pageSize: 200, departmentId: selectedDepartmentId });
  const departmentsQuery = useDepartments({ pageSize: 200, status: "active" });
  const patientsQuery = usePatients({ pageSize: 200, status: "active" });
  const optionsQuery = useSurgeryOptions();

  const createMutation = useCreateSurgicalCase();
  const scheduleMutation = useScheduleSurgicalCase();
  const checklistMutation = useUpdateSurgicalChecklist();
  const startMutation = useStartSurgicalCase();
  const finishMutation = useEndSurgicalCase();
  const cancelMutation = useCancelSurgicalCase();
  const pacuTransferMutation = useTransferSurgicalCaseToPacu();
  const pacuStatusMutation = useUpdatePacuStatus();
  const pacuDischargeMutation = useDischargeFromPacu();
  const supplyMutation = useConsumeSurgicalSupply();
  const roomStatusMutation = useUpdateORRoomStatus();
  const anesthesiaMutation = useRecordAnesthesiaEvent();
  const complicationMutation = useRecordSurgicalComplication();

  const dashboard = dashboardQuery.data;
  const cases = casesQuery.data?.data ?? [];
  const rooms = roomsQuery.data?.data ?? dashboard?.rooms ?? [];
  const scheduledCases = calendarQuery.data ?? dashboard?.scheduledCases ?? [];
  const patients = patientsQuery.data?.data ?? [];
  const staff = optionsQuery.data?.staff ?? [];
  const doctors = staff.filter((member) => member.role === ROLES.DOCTOR);
  const nurses = staff.filter((member) => member.role === ROLES.NURSE);
  const departments = departmentsQuery.data?.data ?? [];
  const orDepartments = departments.filter((department) => department.careSetting === "operating_room");
  const departmentOptions = orDepartments.length > 0 ? orDepartments : departments;
  const inventoryItems = optionsQuery.data?.inventoryItems ?? [];
  const orLocations = optionsQuery.data?.stockLocations ?? [];
  const roleBoardKey = ROLE_BOARD_KEYS[dashboard?.roleBoard ?? ""] ?? "surgery.roleBoard.or_operations";
  const delayedCount = dashboard?.delayedCases.length ?? 0;
  const preOpIncomplete = dashboard?.metrics.preOpIncomplete ?? 0;
  const criticalSignalCount = delayedCount + preOpIncomplete;
  const activeIntraOp = (dashboard?.activeCases ?? cases).filter((row) => row.status === "in_operation" || row.status === "closing");
  const preOpRows = (dashboard?.activeCases ?? cases).filter((row) => row.status !== "cancelled" && row.status !== "completed" && row.preOpStatus !== "ready");
  const pacuRows = dashboard?.pacuQueue ?? cases.filter((row) => row.status === "pacu");

  React.useEffect(() => {
    setPage(1);
  }, [filters.search, filters.status, filters.priority, filters.type, filters.room, filters.department]);

  React.useEffect(() => {
    if (!checklistCase) return;
    const checklist = checklistCase.checklist;
    setChecklistForm(
      checklist
        ? {
            consentSigned: checklist.consentSigned,
            labsComplete: checklist.labsComplete,
            imagingComplete: checklist.imagingComplete,
            anesthesiaClearance: checklist.anesthesiaClearance,
            bloodAvailability: checklist.bloodAvailability,
            allergiesReviewed: checklist.allergiesReviewed,
            medicationHolds: checklist.medicationHolds,
            npoConfirmed: checklist.npoConfirmed,
            notes: checklist.notes ?? "",
          }
        : EMPTY_CHECKLIST_FORM,
    );
  }, [checklistCase]);

  React.useEffect(() => {
    if (!scheduleCase) return;
    setCreateForm({
      patientId: scheduleCase.patientId,
      departmentId: scheduleCase.departmentId ?? "",
      roomId: scheduleCase.roomId ?? "",
      caseType: scheduleCase.caseType,
      procedureType: scheduleCase.procedureType,
      surgicalSpecialty: scheduleCase.surgicalSpecialty,
      priority: scheduleCase.priority,
      diagnosis: scheduleCase.diagnosis,
      scheduledStartAt: toLocalInput(scheduleCase.scheduledStartAt),
      estimatedDurationMinutes: String(scheduleCase.estimatedDurationMinutes),
      turnoverMinutes: String(scheduleCase.turnoverMinutes),
      surgeonId: scheduleCase.surgeonId ?? "",
      assistantSurgeonId: scheduleCase.assistantSurgeonId ?? "",
      anesthesiologistId: scheduleCase.anesthesiologistId ?? "",
      scrubNurseId: scheduleCase.scrubNurseId ?? "",
      circulatingNurseId: scheduleCase.circulatingNurseId ?? "",
      orTechnicianId: scheduleCase.orTechnicianId ?? "",
    });
  }, [scheduleCase]);

  function resetCreateForm() {
    setCreateForm({
      ...EMPTY_CREATE_FORM,
      departmentId: selectedDepartmentId ?? "",
      roomId: selectedRoomId ?? "",
    });
  }

  async function createSurgicalCase() {
    const payload: SurgicalCasePayload = {
      patientId: createForm.patientId,
      departmentId: optional(createForm.departmentId),
      roomId: optional(createForm.roomId),
      caseType: createForm.caseType,
      procedureType: createForm.procedureType.trim(),
      surgicalSpecialty: createForm.surgicalSpecialty.trim(),
      priority: createForm.priority,
      diagnosis: createForm.diagnosis.trim(),
      scheduledStartAt: toIso(createForm.scheduledStartAt),
      estimatedDurationMinutes: Number(createForm.estimatedDurationMinutes || 90),
      turnoverMinutes: Number(createForm.turnoverMinutes || 30),
      surgeonId: optional(createForm.surgeonId),
      assistantSurgeonId: optional(createForm.assistantSurgeonId),
      anesthesiologistId: optional(createForm.anesthesiologistId),
      scrubNurseId: optional(createForm.scrubNurseId),
      circulatingNurseId: optional(createForm.circulatingNurseId),
      orTechnicianId: optional(createForm.orTechnicianId),
    };
    try {
      const created = await createMutation.mutateAsync(payload);
      setCreateOpen(false);
      resetCreateForm();
      setSelectedCase(created);
      toastSaved(t("pages.surgery.caseCreated"));
    } catch (error) {
      toastError(t("pages.surgery.caseCreateError"), getApiErrorMessage(error));
    }
  }

  async function scheduleSelectedCase() {
    if (!scheduleCase || !createForm.roomId || !createForm.scheduledStartAt) return;
    try {
      const updated = await scheduleMutation.mutateAsync({
        id: scheduleCase.id,
        payload: {
          roomId: createForm.roomId,
          scheduledStartAt: new Date(createForm.scheduledStartAt).toISOString(),
          estimatedDurationMinutes: Number(createForm.estimatedDurationMinutes || 90),
          turnoverMinutes: Number(createForm.turnoverMinutes || 30),
          surgeonId: optional(createForm.surgeonId),
          assistantSurgeonId: optional(createForm.assistantSurgeonId),
          anesthesiologistId: optional(createForm.anesthesiologistId),
          scrubNurseId: optional(createForm.scrubNurseId),
          circulatingNurseId: optional(createForm.circulatingNurseId),
          orTechnicianId: optional(createForm.orTechnicianId),
        },
      });
      setScheduleCase(null);
      setSelectedCase(updated);
      toastSaved(t("pages.surgery.scheduleSaved"));
    } catch (error) {
      toastError(t("pages.surgery.scheduleError"), getApiErrorMessage(error));
    }
  }

  async function saveChecklist() {
    if (!checklistCase) return;
    try {
      const updated = await checklistMutation.mutateAsync({ id: checklistCase.id, payload: checklistForm });
      setChecklistCase(null);
      setSelectedCase(updated);
      toastSaved(t("pages.surgery.checklistSaved"));
    } catch (error) {
      toastError(t("pages.surgery.checklistError"), getApiErrorMessage(error));
    }
  }

  async function startSurgery(row: SurgicalCase) {
    try {
      const updated = await startMutation.mutateAsync(row.id);
      setSelectedCase(updated);
      toastSaved(t("pages.surgery.caseStarted"));
    } catch (error) {
      toastError(t("pages.surgery.caseStartError"), getApiErrorMessage(error));
    }
  }

  async function finishSurgery() {
    if (!finishCase) return;
    try {
      const updated = await finishMutation.mutateAsync({
        id: finishCase.id,
        payload: {
          intraOpNotes: optional(finishForm.intraOpNotes),
          procedureSummary: optional(finishForm.procedureSummary),
          anesthesiaNotes: optional(finishForm.anesthesiaNotes),
          postOpInstructions: optional(finishForm.postOpInstructions),
          sendToPacu: true,
          pacuBay: optional(finishForm.pacuBay),
        },
      });
      setFinishCase(null);
      setFinishForm({ intraOpNotes: "", procedureSummary: "", anesthesiaNotes: "", postOpInstructions: "", pacuBay: "" });
      setSelectedCase(updated);
      toastSaved(t("pages.surgery.caseFinished"));
    } catch (error) {
      toastError(t("pages.surgery.caseFinishError"), getApiErrorMessage(error));
    }
  }

  async function cancelSurgery() {
    if (!cancelCase || !cancelReason.trim()) return;
    try {
      const updated = await cancelMutation.mutateAsync({ id: cancelCase.id, reason: cancelReason.trim() });
      setCancelCase(null);
      setCancelReason("");
      setSelectedCase(updated);
      toastSaved(t("pages.surgery.caseCancelled"));
    } catch (error) {
      toastError(t("pages.surgery.caseCancelError"), getApiErrorMessage(error));
    }
  }

  async function savePacu() {
    if (!pacuCase) return;
    try {
      let updated: SurgicalCase;
      if (pacuForm.pacuStatus === "discharged" || pacuForm.pacuStatus === "transferred_inpatient") {
        updated = await pacuDischargeMutation.mutateAsync({
          id: pacuCase.id,
          payload: {
            destination: optional(pacuForm.destination),
            destinationDepartmentId: optional(pacuForm.destinationDepartmentId),
            createInpatientAdmission: pacuForm.createInpatientAdmission,
            postOpInstructions: optional(pacuForm.postOpInstructions),
          },
        });
      } else if (pacuCase.status !== "pacu") {
        updated = await pacuTransferMutation.mutateAsync({
          id: pacuCase.id,
          payload: {
            pacuBay: pacuForm.pacuBay.trim(),
            recoveryStatus: pacuForm.pacuStatus,
            notes: optional(pacuForm.postOpInstructions),
          },
        });
      } else {
        updated = await pacuStatusMutation.mutateAsync({
          id: pacuCase.id,
          payload: { pacuStatus: pacuForm.pacuStatus, notes: optional(pacuForm.postOpInstructions) },
        });
      }
      setPacuCase(null);
      setPacuForm({ pacuBay: "", pacuStatus: "recovering", destination: "", destinationDepartmentId: "", createInpatientAdmission: false, postOpInstructions: "" });
      setSelectedCase(updated);
      toastSaved(t("pages.surgery.pacuSaved"));
    } catch (error) {
      toastError(t("pages.surgery.pacuError"), getApiErrorMessage(error));
    }
  }

  async function saveSupplyUsage() {
    if (!supplyCase || !supplyForm.itemId) return;
    const payload: SurgicalSupplyUsagePayload = {
      itemId: supplyForm.itemId,
      quantity: Number(supplyForm.quantity || 1),
      locationId: optional(supplyForm.locationId),
      stockLotId: optional(supplyForm.stockLotId),
      surgicalKitCode: optional(supplyForm.surgicalKitCode),
      isImplant: supplyForm.isImplant,
      implantName: optional(supplyForm.implantName),
      implantSerialNumber: optional(supplyForm.implantSerialNumber),
      implantLotNumber: optional(supplyForm.implantLotNumber),
      implantManufacturer: optional(supplyForm.implantManufacturer),
      deviceIssue: optional(supplyForm.deviceIssue),
      reason: optional(supplyForm.reason),
      notes: optional(supplyForm.notes),
    };
    try {
      await supplyMutation.mutateAsync({ id: supplyCase.id, payload });
      setSupplyCase(null);
      setSupplyForm(EMPTY_SUPPLY_FORM);
      toastSaved(t("pages.surgery.supplySaved"));
    } catch (error) {
      toastError(t("pages.surgery.supplyError"), getApiErrorMessage(error));
    }
  }

  async function saveAnesthesiaEvent() {
    if (!anesthesiaCase || !anesthesiaForm.eventType.trim()) return;
    try {
      await anesthesiaMutation.mutateAsync({
        id: anesthesiaCase.id,
        payload: {
          eventType: anesthesiaForm.eventType.trim(),
          eventTime: toIso(anesthesiaForm.eventTime),
          medication: optional(anesthesiaForm.medication),
          notes: optional(anesthesiaForm.notes),
        },
      });
      setAnesthesiaCase(null);
      setAnesthesiaForm({ eventType: "", eventTime: "", medication: "", notes: "" });
      toastSaved(t("pages.surgery.anesthesiaSaved"));
    } catch (error) {
      toastError(t("pages.surgery.anesthesiaError"), getApiErrorMessage(error));
    }
  }

  async function saveComplication() {
    if (!complicationCase || !complicationForm.complicationType.trim() || !complicationForm.description.trim()) return;
    try {
      await complicationMutation.mutateAsync({
        id: complicationCase.id,
        payload: {
          complicationType: complicationForm.complicationType.trim(),
          severity: complicationForm.severity,
          description: complicationForm.description.trim(),
          occurredAt: toIso(complicationForm.occurredAt),
          resolved: complicationForm.resolved,
          resolutionNotes: optional(complicationForm.resolutionNotes),
        },
      });
      setComplicationCase(null);
      setComplicationForm({ complicationType: "", severity: "minor", description: "", occurredAt: "", resolved: false, resolutionNotes: "" });
      toastSaved(t("pages.surgery.complicationSaved"));
    } catch (error) {
      toastError(t("pages.surgery.complicationError"), getApiErrorMessage(error));
    }
  }

  async function updateRoomStatus(room: ORRoom, status: ORRoomStatus) {
    try {
      await roomStatusMutation.mutateAsync({ id: room.id, status });
      toastSaved(t("pages.surgery.roomStatusSaved"));
    } catch (error) {
      toastError(t("pages.surgery.roomStatusError"), getApiErrorMessage(error));
    }
  }

  function openPacuDialog(row: SurgicalCase) {
    setPacuCase(row);
    setPacuForm({
      pacuBay: row.pacuBay ?? "",
      pacuStatus: row.pacuStatus ?? "recovering",
      destination: row.destination ?? "",
      destinationDepartmentId: row.destinationDepartmentId ?? "",
      createInpatientAdmission: false,
      postOpInstructions: row.postOpInstructions ?? "",
    });
  }

  function actionsFor(row: SurgicalCase): (RowAction | "separator")[] {
    const actions: (RowAction | "separator")[] = [
      {
        id: "chart",
        label: t("pages.surgery.actions.openChart"),
        icon: Stethoscope,
        href: routes.patients.detail(row.patientId),
      },
    ];
    if (!canManage) return actions;
    actions.push(
      {
        id: "schedule",
        label: t("pages.surgery.actions.schedule"),
        icon: CalendarClock,
        onSelect: () => setScheduleCase(row),
        disabled: row.status === "completed" || row.status === "cancelled",
      },
      {
        id: "checklist",
        label: t("pages.surgery.actions.checklist"),
        icon: ClipboardCheck,
        onSelect: () => setChecklistCase(row),
        disabled: row.status === "completed" || row.status === "cancelled",
      },
      {
        id: "start",
        label: t("pages.surgery.actions.start"),
        icon: Scissors,
        onSelect: () => startSurgery(row),
        disabled: row.status === "in_operation" || row.status === "completed" || row.status === "cancelled",
      },
      {
        id: "finish",
        label: t("pages.surgery.actions.finish"),
        icon: Timer,
        onSelect: () => setFinishCase(row),
        disabled: row.status !== "in_operation" && row.status !== "closing",
      },
      {
        id: "pacu",
        label: t("pages.surgery.actions.pacu"),
        icon: Activity,
        onSelect: () => openPacuDialog(row),
        disabled: row.status === "cancelled" || row.status === "completed",
      },
      {
        id: "supply",
        label: t("pages.surgery.actions.supply"),
        icon: PackageCheck,
        onSelect: () => setSupplyCase(row),
        disabled: row.status === "cancelled" || row.status === "completed",
      },
      "separator",
      {
        id: "cancel",
        label: t("pages.surgery.actions.cancel"),
        icon: XCircle,
        onSelect: () => setCancelCase(row),
        destructive: true,
        disabled: row.status === "completed" || row.status === "cancelled",
      },
    );
    return actions;
  }

  const columns: Column<SurgicalCase>[] = [
      {
        key: "case",
        header: t("pages.surgery.case"),
        width: "160px",
        sortAccessor: (row) => row.scheduledStartAt ?? row.createdAt,
        cell: (row) => (
          <div className="min-w-0">
            <span className="block font-mono text-xs font-medium">{row.caseNumber}</span>
            <span className="block text-[11px] text-muted-foreground">{row.scheduledStartAt ? formatRelative(row.scheduledStartAt) : t("pages.surgery.unscheduled")}</span>
          </div>
        ),
      },
      {
        key: "patient",
        header: t("pages.surgery.patient"),
        cell: (row) => (
          <Link href={routes.patients.detail(row.patientId)} className="block min-w-[12rem] hover:underline">
            <span className="block truncate font-medium">{patientName(row)}</span>
            <span className="block text-[11px] text-muted-foreground">
              {t("pages.surgery.mrn")} {row.patient?.mrn ?? "-"}
            </span>
          </Link>
        ),
      },
      {
        key: "procedure",
        header: t("pages.surgery.procedure"),
        cell: (row) => (
          <div className="min-w-[13rem] space-y-1">
            <span className="block truncate font-medium">{row.procedureType}</span>
            <span className="block truncate text-xs text-muted-foreground">{row.surgicalSpecialty}</span>
            <div className="flex flex-wrap gap-1">
              <SurgicalCaseTypeBadge caseType={row.caseType} />
              <SurgicalPriorityBadge priority={row.priority} />
            </div>
          </div>
        ),
      },
      {
        key: "status",
        header: t("common.status"),
        width: "150px",
        cell: (row) => (
          <span className="inline-flex flex-col items-start gap-1">
            <SurgicalCaseStatusBadge status={row.status} />
            <PreOpStatusBadge status={row.preOpStatus} />
          </span>
        ),
      },
      {
        key: "room",
        header: t("pages.surgery.room"),
        responsive: "md",
        cell: (row) => (
          <div className="min-w-[9rem] text-xs">
            <span className="block font-medium">{roomLabel(row.room)}</span>
            <span className="block text-muted-foreground">{row.scheduledStartAt ? formatDate(row.scheduledStartAt, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }) : "-"}</span>
          </div>
        ),
      },
      {
        key: "team",
        header: t("pages.surgery.team"),
        responsive: "lg",
        cell: (row) => (
          <div className="min-w-[11rem] text-xs">
            <span className="block truncate font-medium">{row.surgeon?.fullName ?? t("pages.surgery.noSurgeon")}</span>
            <span className="block truncate text-muted-foreground">{row.anesthesiologist?.fullName ?? t("pages.surgery.noAnesthesia")}</span>
          </div>
        ),
      },
      {
        key: "timers",
        header: t("pages.surgery.timers"),
        responsive: "lg",
        cell: (row) => (
          <div className="grid min-w-[9rem] gap-1 text-[11px] text-muted-foreground">
            <span>{t("pages.surgery.delayMinutes", { count: row.timerSummary?.delayMinutes ?? 0 })}</span>
            <span>{t("pages.surgery.procedureMinutes", { count: row.timerSummary?.procedureMinutes ?? 0 })}</span>
            {row.timerSummary?.breachedThresholds.length ? (
              <Badge variant="destructive">{t("pages.surgery.timerBreach")}</Badge>
            ) : null}
          </div>
        ),
      },
      {
        key: "actions",
        header: "",
        width: "60px",
        cell: (row) => <RowActions actions={actionsFor(row)} />,
      },
  ];

  const patientOptions = patients.map((patient) => ({ value: patient.id, label: patientOptionLabel(patient) }));
  const departmentSelectOptions = departmentOptions.map((department) => ({ value: department.id, label: department.name }));
  const roomOptions = rooms.map((room) => ({ value: room.id, label: roomLabel(room) }));
  const doctorOptions = doctors.map((member) => ({ value: member.id, label: staffName(member) }));
  const nurseOptions = nurses.map((member) => ({ value: member.id, label: staffName(member) }));
  const staffOptions = staff.map((member) => ({ value: member.id, label: staffName(member) }));
  const itemOptions = inventoryItems.map((item) => ({ value: item.id, label: itemLabel(item) }));
  const locationOptions = orLocations.map((location) => ({ value: location.id, label: locationLabel(location) }));

  const metrics = dashboard?.metrics;
  const pageError = dashboardQuery.isError && casesQuery.isError;

  return (
    <CapabilityGate capability="SURGERY_VIEW">
      <div className="space-y-6">
        <Breadcrumbs items={[{ label: t("common.home"), href: routes.dashboard }, { label: t("pages.surgery.title") }]} />
        <PageHeader
          title={t("pages.surgery.title")}
          description={t("pages.surgery.description")}
          actions={
            <>
              <Badge variant="outline">{t(roleBoardKey)}</Badge>
              <Button variant="outline" onClick={() => dashboardQuery.refetch()}>
                <RefreshCcw className="h-4 w-4" />
                {t("pages.surgery.refresh")}
              </Button>
              <CapabilityGate capability="SURGERY_MANAGE" fallback="hide">
                <Button
                  onClick={() => {
                    resetCreateForm();
                    setCreateOpen(true);
                  }}
                >
                  <FilePlus2 className="h-4 w-4" />
                  {t("pages.surgery.newCase")}
                </Button>
              </CapabilityGate>
            </>
          }
        />

        {criticalSignalCount > 0 ? (
          <div className="flex flex-col gap-2 rounded-lg border border-destructive/30 bg-destructive/5 p-4 text-sm sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-3">
              <ShieldAlert className="mt-0.5 h-5 w-5 text-destructive" />
              <div>
                <p className="font-medium text-destructive">{t("pages.surgery.criticalBannerTitle")}</p>
                <p className="text-muted-foreground">{t("pages.surgery.criticalBannerDesc", { delays: delayedCount, checklist: preOpIncomplete })}</p>
              </div>
            </div>
          </div>
        ) : null}

        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          <StatCard label={t("pages.surgery.metrics.scheduledToday")} value={formatNumber(metrics?.scheduledToday ?? 0)} icon={CalendarClock} />
          <StatCard label={t("pages.surgery.metrics.activeCases")} value={formatNumber(metrics?.activeCases ?? 0)} icon={Scissors} />
          <StatCard label={t("pages.surgery.metrics.inOperation")} value={formatNumber(metrics?.inOperation ?? 0)} icon={Timer} />
          <StatCard label={t("pages.surgery.metrics.roomOccupancy")} value={`${formatNumber(metrics?.roomOccupancyRate ?? 0)}%`} icon={Bed} />
        </div>

        {pageError ? (
          <ErrorState
            title={t("pages.surgery.loadError")}
            description={getApiErrorMessage(dashboardQuery.error ?? casesQuery.error)}
            onRetry={() => {
              dashboardQuery.refetch();
              casesQuery.refetch();
            }}
          />
        ) : null}

        <Tabs defaultValue={surgeryInitialTab(pathname)} className="space-y-4">
          <TabsList className="flex h-auto flex-wrap justify-start">
            <TabsTrigger value="board">{t("pages.surgery.tabs.board")}</TabsTrigger>
            <TabsTrigger value="calendar">{t("pages.surgery.tabs.calendar")}</TabsTrigger>
            <TabsTrigger value="rooms">{t("pages.surgery.tabs.rooms")}</TabsTrigger>
            <TabsTrigger value="preop">{t("pages.surgery.tabs.preOp")}</TabsTrigger>
            <TabsTrigger value="intraop">{t("pages.surgery.tabs.intraOp")}</TabsTrigger>
            <TabsTrigger value="pacu">{t("pages.surgery.tabs.pacu")}</TabsTrigger>
            <TabsTrigger value="supplies">{t("pages.surgery.tabs.supplies")}</TabsTrigger>
          </TabsList>

          <TabsContent value="board" className="space-y-4">
            <FilterBar
              search={filters.search}
              onSearchChange={(search) => setFilters({ search })}
              searchPlaceholder={t("pages.surgery.search")}
              filters={[
                {
                  id: "status",
                  label: t("common.status"),
                  options: CASE_STATUSES.map((status) => ({ value: status, label: t(`surgery.status.${status}` as TranslationKey) })),
                },
                {
                  id: "priority",
                  label: t("common.priority"),
                  options: PRIORITIES.map((priority) => ({ value: priority, label: t(`surgery.priority.${priority}` as TranslationKey) })),
                },
                {
                  id: "type",
                  label: t("pages.surgery.caseType"),
                  options: CASE_TYPES.map((caseType) => ({ value: caseType, label: t(`surgery.caseType.${caseType}` as TranslationKey) })),
                },
                {
                  id: "room",
                  label: t("pages.surgery.room"),
                  options: roomOptions,
                },
                {
                  id: "department",
                  label: t("common.department"),
                  options: departmentSelectOptions,
                },
              ]}
              values={filters}
              onChange={(id, value) => setFilters({ [id]: value })}
              onReset={resetFilters}
            />
            <DataTable
              columns={columns}
              rows={cases}
              rowKey={(row) => row.id}
              onRowClick={setSelectedCase}
              isLoading={casesQuery.isLoading}
              page={page}
              pageSize={25}
              total={casesQuery.data?.total ?? 0}
              onPageChange={setPage}
              emptyTitle={t("pages.surgery.noCases")}
              emptyDescription={t("pages.surgery.noCasesDesc")}
              density="compact"
              stickyHeader
            />
            {selectedCase ? <SurgicalCaseDetail surgicalCase={selectedCase} onClose={() => setSelectedCase(null)} /> : null}
          </TabsContent>

          <TabsContent value="calendar">
            <CaseListPanel
              title={t("pages.surgery.calendarTitle")}
              rows={scheduledCases}
              isLoading={calendarQuery.isLoading}
              emptyTitle={t("pages.surgery.noScheduledCases")}
              emptyDescription={t("pages.surgery.noScheduledCasesDesc")}
              renderMeta={(row) => (
                <>
                  <span>{row.scheduledStartAt ? formatDate(row.scheduledStartAt, { weekday: "short", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }) : t("pages.surgery.unscheduled")}</span>
                  <span>{roomLabel(row.room)}</span>
                </>
              )}
              renderActions={(row) =>
                canManage ? (
                  <Button size="sm" variant="outline" onClick={() => setScheduleCase(row)}>
                    <CalendarClock className="h-4 w-4" />
                    {t("pages.surgery.actions.schedule")}
                  </Button>
                ) : null
              }
            />
          </TabsContent>

          <TabsContent value="rooms">
            {roomsQuery.isLoading ? (
              <RoomSkeleton />
            ) : rooms.length === 0 ? (
              <EmptyState icon={Bed} title={t("pages.surgery.noRooms")} description={t("pages.surgery.noRoomsDesc")} />
            ) : (
              <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
                {rooms.map((room) => (
                  <Card key={room.id}>
                    <CardHeader className="pb-3">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <CardTitle className="text-sm">{roomLabel(room)}</CardTitle>
                          <p className="mt-1 text-xs text-muted-foreground">{room.department?.name ?? t("pages.surgery.defaultDepartment")}</p>
                        </div>
                        <ORRoomStatusBadge status={room.status} compact />
                      </div>
                    </CardHeader>
                    <CardContent className="space-y-3 text-xs">
                      <div className="flex flex-wrap gap-1">
                        <ORRoomTypeBadge roomType={room.roomType} />
                        <Badge variant="outline">{t("pages.surgery.turnoverMinutes", { count: room.turnoverMinutes })}</Badge>
                      </div>
                      <div className="rounded-md bg-muted/50 p-3">
                        <p className="font-medium">{room.activePatientName ?? t("pages.surgery.noActiveCase")}</p>
                        <p className="text-muted-foreground">{room.activeCaseNumber ?? room.outOfServiceReason ?? room.notes ?? "-"}</p>
                      </div>
                      {canManage ? (
                        <Select value={room.status} onValueChange={(status) => updateRoomStatus(room, status as ORRoomStatus)}>
                          <SelectTrigger className="h-8">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            {ROOM_STATUSES.map((status) => (
                              <SelectItem key={status} value={status}>
                                {t(`surgery.roomStatus.${status}` as TranslationKey)}
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                      ) : null}
                    </CardContent>
                  </Card>
                ))}
              </div>
            )}
          </TabsContent>

          <TabsContent value="preop">
            <CaseListPanel
              title={t("pages.surgery.preOpTitle")}
              rows={preOpRows}
              isLoading={dashboardQuery.isLoading}
              emptyTitle={t("pages.surgery.noPreOpIssues")}
              emptyDescription={t("pages.surgery.noPreOpIssuesDesc")}
              renderMeta={(row) => {
                const progress = checklistProgress(row);
                return (
                  <>
                    <PreOpStatusBadge status={row.preOpStatus} />
                    <span>{t("pages.surgery.checklistProgress", { complete: progress.complete, total: progress.total })}</span>
                  </>
                );
              }}
              renderActions={(row) =>
                canManage ? (
                  <Button size="sm" variant="outline" onClick={() => setChecklistCase(row)}>
                    <ClipboardCheck className="h-4 w-4" />
                    {t("pages.surgery.actions.checklist")}
                  </Button>
                ) : null
              }
            />
          </TabsContent>

          <TabsContent value="intraop">
            <CaseListPanel
              title={t("pages.surgery.intraOpTitle")}
              rows={activeIntraOp}
              isLoading={dashboardQuery.isLoading}
              emptyTitle={t("pages.surgery.noIntraOp")}
              emptyDescription={t("pages.surgery.noIntraOpDesc")}
              renderMeta={(row) => (
                <>
                  <SurgicalCaseStatusBadge status={row.status} />
                  <span>{t("pages.surgery.procedureMinutes", { count: row.timerSummary?.procedureMinutes ?? 0 })}</span>
                </>
              )}
              renderActions={(row) =>
                canManage ? (
                  <div className="flex flex-wrap gap-2">
                    <Button size="sm" variant="outline" onClick={() => setAnesthesiaCase(row)}>
                      <Syringe className="h-4 w-4" />
                      {t("pages.surgery.actions.anesthesiaEvent")}
                    </Button>
                    <Button size="sm" variant="outline" onClick={() => setComplicationCase(row)}>
                      <AlertTriangle className="h-4 w-4" />
                      {t("pages.surgery.actions.complication")}
                    </Button>
                    <Button size="sm" onClick={() => setFinishCase(row)}>
                      <Timer className="h-4 w-4" />
                      {t("pages.surgery.actions.finish")}
                    </Button>
                  </div>
                ) : null
              }
            />
          </TabsContent>

          <TabsContent value="pacu">
            <CaseListPanel
              title={t("pages.surgery.pacuTitle")}
              rows={pacuRows}
              isLoading={dashboardQuery.isLoading}
              emptyTitle={t("pages.surgery.noPacu")}
              emptyDescription={t("pages.surgery.noPacuDesc")}
              renderMeta={(row) => (
                <>
                  <PACUStatusBadge status={row.pacuStatus} />
                  <span>{row.pacuBay ?? t("pages.surgery.noPacuBay")}</span>
                  <PostOpStatusBadge status={row.postOpStatus} />
                </>
              )}
              renderActions={(row) =>
                canManage ? (
                  <Button size="sm" variant="outline" onClick={() => openPacuDialog(row)}>
                    <UserCheck className="h-4 w-4" />
                    {t("pages.surgery.actions.pacu")}
                  </Button>
                ) : null
              }
            />
          </TabsContent>

          <TabsContent value="supplies">
            <CaseListPanel
              title={t("pages.surgery.suppliesTitle")}
              rows={(dashboard?.activeCases ?? cases).filter((row) => row.status !== "cancelled" && row.status !== "completed")}
              isLoading={dashboardQuery.isLoading}
              emptyTitle={t("pages.surgery.noSupplyCases")}
              emptyDescription={t("pages.surgery.noSupplyCasesDesc")}
              renderMeta={(row) => (
                <>
                  <Badge variant="outline">{t("pages.surgery.supplyCount", { count: row.supplyUsages.length })}</Badge>
                  {row.supplyUsages.some((usage) => usage.isImplant) ? <ImplantBadge issue={row.supplyUsages.find((usage) => usage.deviceIssue)?.deviceIssue} /> : null}
                </>
              )}
              renderActions={(row) =>
                canManage ? (
                  <Button size="sm" variant="outline" onClick={() => setSupplyCase(row)}>
                    <PackageCheck className="h-4 w-4" />
                    {t("pages.surgery.actions.supply")}
                  </Button>
                ) : null
              }
            />
          </TabsContent>
        </Tabs>

        <SurgicalCaseFormDialog
          open={createOpen}
          title={t("pages.surgery.dialog.createTitle")}
          description={t("pages.surgery.dialog.createDesc")}
          form={createForm}
          setForm={setCreateForm}
          patients={patientOptions}
          departments={departmentSelectOptions}
          rooms={roomOptions}
          doctors={doctorOptions}
          nurses={nurseOptions}
          staff={staffOptions}
          submitLabel={t("pages.surgery.createCase")}
          isPending={createMutation.isPending}
          onOpenChange={setCreateOpen}
          onSubmit={createSurgicalCase}
        />

        <SurgicalCaseFormDialog
          open={Boolean(scheduleCase)}
          title={t("pages.surgery.dialog.scheduleTitle")}
          description={t("pages.surgery.dialog.scheduleDesc")}
          form={createForm}
          setForm={setCreateForm}
          patients={patientOptions}
          departments={departmentSelectOptions}
          rooms={roomOptions}
          doctors={doctorOptions}
          nurses={nurseOptions}
          staff={staffOptions}
          submitLabel={t("pages.surgery.saveSchedule")}
          isPending={scheduleMutation.isPending}
          scheduleOnly
          onOpenChange={(open) => {
            if (!open) setScheduleCase(null);
          }}
          onSubmit={scheduleSelectedCase}
        />

        <Dialog open={Boolean(checklistCase)} onOpenChange={(open) => !open && setChecklistCase(null)}>
          <DialogContent className="max-w-2xl">
            <DialogHeader>
              <DialogTitle>{t("pages.surgery.dialog.checklistTitle")}</DialogTitle>
              <DialogDescription>{checklistCase ? `${checklistCase.caseNumber} - ${patientName(checklistCase)}` : t("pages.surgery.dialog.checklistDesc")}</DialogDescription>
            </DialogHeader>
            <div className="grid gap-3 sm:grid-cols-2">
              {CHECKLIST_FIELDS.map((field) => (
                <label key={field.key} className="flex items-center gap-3 rounded-md border border-border p-3 text-sm">
                  <Checkbox
                    checked={checklistForm[field.key]}
                    onCheckedChange={(checked) => setChecklistForm((current) => ({ ...current, [field.key]: checked === true }))}
                  />
                  <span>{t(field.label)}</span>
                </label>
              ))}
            </div>
            <TextAreaField
              label={t("pages.surgery.notes")}
              value={checklistForm.notes}
              onChange={(notes) => setChecklistForm((current) => ({ ...current, notes }))}
            />
            <DialogFooter>
              <Button variant="outline" onClick={() => setChecklistCase(null)}>{t("common.cancel")}</Button>
              <Button onClick={saveChecklist} disabled={checklistMutation.isPending}>{t("common.save")}</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        <Dialog open={Boolean(finishCase)} onOpenChange={(open) => !open && setFinishCase(null)}>
          <DialogContent className="max-w-2xl">
            <DialogHeader>
              <DialogTitle>{t("pages.surgery.dialog.finishTitle")}</DialogTitle>
              <DialogDescription>{finishCase ? `${finishCase.caseNumber} - ${finishCase.procedureType}` : t("pages.surgery.dialog.finishDesc")}</DialogDescription>
            </DialogHeader>
            <div className="grid gap-3 sm:grid-cols-2">
              <TextField label={t("pages.surgery.pacuBay")} value={finishForm.pacuBay} onChange={(pacuBay) => setFinishForm((current) => ({ ...current, pacuBay }))} />
              <TextField label={t("pages.surgery.procedureSummary")} value={finishForm.procedureSummary} onChange={(procedureSummary) => setFinishForm((current) => ({ ...current, procedureSummary }))} />
            </div>
            <TextAreaField label={t("pages.surgery.intraOpNotes")} value={finishForm.intraOpNotes} onChange={(intraOpNotes) => setFinishForm((current) => ({ ...current, intraOpNotes }))} />
            <TextAreaField label={t("pages.surgery.anesthesiaNotes")} value={finishForm.anesthesiaNotes} onChange={(anesthesiaNotes) => setFinishForm((current) => ({ ...current, anesthesiaNotes }))} />
            <TextAreaField label={t("pages.surgery.postOpInstructions")} value={finishForm.postOpInstructions} onChange={(postOpInstructions) => setFinishForm((current) => ({ ...current, postOpInstructions }))} />
            <DialogFooter>
              <Button variant="outline" onClick={() => setFinishCase(null)}>{t("common.cancel")}</Button>
              <Button onClick={finishSurgery} disabled={finishMutation.isPending}>{t("pages.surgery.finishAndPacu")}</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        <Dialog open={Boolean(cancelCase)} onOpenChange={(open) => !open && setCancelCase(null)}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>{t("pages.surgery.dialog.cancelTitle")}</DialogTitle>
              <DialogDescription>{cancelCase ? `${cancelCase.caseNumber} - ${patientName(cancelCase)}` : t("pages.surgery.dialog.cancelDesc")}</DialogDescription>
            </DialogHeader>
            <TextAreaField label={t("pages.surgery.cancellationReason")} value={cancelReason} onChange={setCancelReason} required />
            <DialogFooter>
              <Button variant="outline" onClick={() => setCancelCase(null)}>{t("common.cancel")}</Button>
              <Button variant="destructive" onClick={cancelSurgery} disabled={cancelMutation.isPending || !cancelReason.trim()}>{t("pages.surgery.cancelCase")}</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        <Dialog open={Boolean(pacuCase)} onOpenChange={(open) => !open && setPacuCase(null)}>
          <DialogContent className="max-w-2xl">
            <DialogHeader>
              <DialogTitle>{t("pages.surgery.dialog.pacuTitle")}</DialogTitle>
              <DialogDescription>{pacuCase ? `${pacuCase.caseNumber} - ${patientName(pacuCase)}` : t("pages.surgery.dialog.pacuDesc")}</DialogDescription>
            </DialogHeader>
            <div className="grid gap-3 sm:grid-cols-2">
              <TextField label={t("pages.surgery.pacuBay")} value={pacuForm.pacuBay} onChange={(pacuBay) => setPacuForm((current) => ({ ...current, pacuBay }))} required={pacuCase?.status !== "pacu"} />
              <SelectField
                label={t("pages.surgery.recoveryStatus")}
                value={pacuForm.pacuStatus}
                onChange={(pacuStatus) => setPacuForm((current) => ({ ...current, pacuStatus: pacuStatus as PACUStatus }))}
                options={PACU_STATUSES.map((status) => ({ value: status, label: t(`surgery.pacu.${status}` as TranslationKey) }))}
                required
              />
              <TextField label={t("pages.surgery.destination")} value={pacuForm.destination} onChange={(destination) => setPacuForm((current) => ({ ...current, destination }))} />
              <SelectField
                label={t("pages.surgery.destinationDepartment")}
                value={pacuForm.destinationDepartmentId}
                onChange={(destinationDepartmentId) => setPacuForm((current) => ({ ...current, destinationDepartmentId }))}
                options={departments.map((department) => ({ value: department.id, label: department.name }))}
              />
            </div>
            <label className="flex items-center gap-3 rounded-md border border-border p-3 text-sm">
              <Checkbox checked={pacuForm.createInpatientAdmission} onCheckedChange={(checked) => setPacuForm((current) => ({ ...current, createInpatientAdmission: checked === true }))} />
              <span>{t("pages.surgery.createInpatientAdmission")}</span>
            </label>
            <TextAreaField label={t("pages.surgery.postOpInstructions")} value={pacuForm.postOpInstructions} onChange={(postOpInstructions) => setPacuForm((current) => ({ ...current, postOpInstructions }))} />
            <DialogFooter>
              <Button variant="outline" onClick={() => setPacuCase(null)}>{t("common.cancel")}</Button>
              <Button onClick={savePacu} disabled={pacuTransferMutation.isPending || pacuStatusMutation.isPending || pacuDischargeMutation.isPending}>{t("common.save")}</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        <Dialog open={Boolean(supplyCase)} onOpenChange={(open) => !open && setSupplyCase(null)}>
          <DialogContent className="max-w-3xl">
            <DialogHeader>
              <DialogTitle>{t("pages.surgery.dialog.supplyTitle")}</DialogTitle>
              <DialogDescription>{supplyCase ? `${supplyCase.caseNumber} - ${patientName(supplyCase)}` : t("pages.surgery.dialog.supplyDesc")}</DialogDescription>
            </DialogHeader>
            <div className="grid gap-3 sm:grid-cols-2">
              <SelectField label={t("pages.surgery.supplyItem")} value={supplyForm.itemId} onChange={(itemId) => setSupplyForm((current) => ({ ...current, itemId }))} options={itemOptions} required />
              <SelectField label={t("pages.surgery.supplyLocation")} value={supplyForm.locationId} onChange={(locationId) => setSupplyForm((current) => ({ ...current, locationId }))} options={locationOptions} />
              <TextField label={t("pages.surgery.quantity")} type="number" min="0.01" step="0.01" value={supplyForm.quantity} onChange={(quantity) => setSupplyForm((current) => ({ ...current, quantity }))} required />
              <TextField label={t("pages.surgery.stockLot")} value={supplyForm.stockLotId} onChange={(stockLotId) => setSupplyForm((current) => ({ ...current, stockLotId }))} />
              <TextField label={t("pages.surgery.surgicalKit")} value={supplyForm.surgicalKitCode} onChange={(surgicalKitCode) => setSupplyForm((current) => ({ ...current, surgicalKitCode }))} />
              <TextField label={t("pages.surgery.reason")} value={supplyForm.reason} onChange={(reason) => setSupplyForm((current) => ({ ...current, reason }))} />
            </div>
            <label className="flex items-center gap-3 rounded-md border border-border p-3 text-sm">
              <Checkbox checked={supplyForm.isImplant} onCheckedChange={(checked) => setSupplyForm((current) => ({ ...current, isImplant: checked === true }))} />
              <span>{t("pages.surgery.isImplant")}</span>
            </label>
            {supplyForm.isImplant ? (
              <div className="grid gap-3 sm:grid-cols-2">
                <TextField label={t("pages.surgery.implantName")} value={supplyForm.implantName} onChange={(implantName) => setSupplyForm((current) => ({ ...current, implantName }))} />
                <TextField label={t("pages.surgery.implantSerial")} value={supplyForm.implantSerialNumber} onChange={(implantSerialNumber) => setSupplyForm((current) => ({ ...current, implantSerialNumber }))} />
                <TextField label={t("pages.surgery.implantLot")} value={supplyForm.implantLotNumber} onChange={(implantLotNumber) => setSupplyForm((current) => ({ ...current, implantLotNumber }))} />
                <TextField label={t("pages.surgery.implantManufacturer")} value={supplyForm.implantManufacturer} onChange={(implantManufacturer) => setSupplyForm((current) => ({ ...current, implantManufacturer }))} />
              </div>
            ) : null}
            <TextField label={t("pages.surgery.deviceIssue")} value={supplyForm.deviceIssue} onChange={(deviceIssue) => setSupplyForm((current) => ({ ...current, deviceIssue }))} />
            <TextAreaField label={t("pages.surgery.notes")} value={supplyForm.notes} onChange={(notes) => setSupplyForm((current) => ({ ...current, notes }))} />
            <DialogFooter>
              <Button variant="outline" onClick={() => setSupplyCase(null)}>{t("common.cancel")}</Button>
              <Button onClick={saveSupplyUsage} disabled={supplyMutation.isPending || !supplyForm.itemId}>{t("pages.surgery.consumeSupply")}</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        <Dialog open={Boolean(anesthesiaCase)} onOpenChange={(open) => !open && setAnesthesiaCase(null)}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>{t("pages.surgery.dialog.anesthesiaTitle")}</DialogTitle>
              <DialogDescription>{anesthesiaCase ? `${anesthesiaCase.caseNumber} - ${patientName(anesthesiaCase)}` : t("pages.surgery.dialog.anesthesiaDesc")}</DialogDescription>
            </DialogHeader>
            <div className="grid gap-3 sm:grid-cols-2">
              <TextField label={t("pages.surgery.eventType")} value={anesthesiaForm.eventType} onChange={(eventType) => setAnesthesiaForm((current) => ({ ...current, eventType }))} required />
              <TextField label={t("pages.surgery.eventTime")} type="datetime-local" value={anesthesiaForm.eventTime} onChange={(eventTime) => setAnesthesiaForm((current) => ({ ...current, eventTime }))} />
              <TextField label={t("pages.surgery.medication")} value={anesthesiaForm.medication} onChange={(medication) => setAnesthesiaForm((current) => ({ ...current, medication }))} />
            </div>
            <TextAreaField label={t("pages.surgery.notes")} value={anesthesiaForm.notes} onChange={(notes) => setAnesthesiaForm((current) => ({ ...current, notes }))} />
            <DialogFooter>
              <Button variant="outline" onClick={() => setAnesthesiaCase(null)}>{t("common.cancel")}</Button>
              <Button onClick={saveAnesthesiaEvent} disabled={anesthesiaMutation.isPending || !anesthesiaForm.eventType.trim()}>{t("common.save")}</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        <Dialog open={Boolean(complicationCase)} onOpenChange={(open) => !open && setComplicationCase(null)}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>{t("pages.surgery.dialog.complicationTitle")}</DialogTitle>
              <DialogDescription>{complicationCase ? `${complicationCase.caseNumber} - ${patientName(complicationCase)}` : t("pages.surgery.dialog.complicationDesc")}</DialogDescription>
            </DialogHeader>
            <div className="grid gap-3 sm:grid-cols-2">
              <TextField label={t("pages.surgery.complicationType")} value={complicationForm.complicationType} onChange={(complicationType) => setComplicationForm((current) => ({ ...current, complicationType }))} required />
              <SelectField
                label={t("pages.surgery.severity")}
                value={complicationForm.severity}
                onChange={(severity) => setComplicationForm((current) => ({ ...current, severity: severity as SurgicalComplicationSeverity }))}
                options={COMPLICATION_SEVERITIES.map((severity) => ({ value: severity, label: t(`surgery.complicationSeverity.${severity}` as TranslationKey) }))}
                required
              />
              <TextField label={t("pages.surgery.occurredAt")} type="datetime-local" value={complicationForm.occurredAt} onChange={(occurredAt) => setComplicationForm((current) => ({ ...current, occurredAt }))} />
            </div>
            <TextAreaField label={t("pages.surgery.descriptionField")} value={complicationForm.description} onChange={(description) => setComplicationForm((current) => ({ ...current, description }))} required />
            <label className="flex items-center gap-3 rounded-md border border-border p-3 text-sm">
              <Checkbox checked={complicationForm.resolved} onCheckedChange={(checked) => setComplicationForm((current) => ({ ...current, resolved: checked === true }))} />
              <span>{t("pages.surgery.resolved")}</span>
            </label>
            <TextAreaField label={t("pages.surgery.resolutionNotes")} value={complicationForm.resolutionNotes} onChange={(resolutionNotes) => setComplicationForm((current) => ({ ...current, resolutionNotes }))} />
            <DialogFooter>
              <Button variant="outline" onClick={() => setComplicationCase(null)}>{t("common.cancel")}</Button>
              <Button onClick={saveComplication} disabled={complicationMutation.isPending || !complicationForm.complicationType.trim() || !complicationForm.description.trim()}>{t("common.save")}</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>
    </CapabilityGate>
  );
}

function itemLabel(item: SurgeryInventoryItemOption) {
  return `${item.name} (${item.itemCode})`;
}

function locationLabel(location: SurgeryStockLocationOption) {
  return `${location.name} (${location.code})`;
}

function SurgicalCaseDetail({ surgicalCase, onClose }: { surgicalCase: SurgicalCase; onClose: () => void }) {
  const { t, formatDate } = useI18n();
  const progress = checklistProgress(surgicalCase);
  return (
    <div className="rounded-lg border border-border bg-surface p-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <p className="font-mono text-xs text-muted-foreground">{surgicalCase.caseNumber}</p>
          <h2 className="text-base font-semibold">{surgicalCase.procedureType}</h2>
          <p className="text-sm text-muted-foreground">{patientName(surgicalCase)} - {surgicalCase.diagnosis}</p>
        </div>
        <Button variant="ghost" size="sm" onClick={onClose}>{t("common.cancel")}</Button>
      </div>
      <div className="mt-4 grid gap-3 md:grid-cols-3">
        <DetailMetric label={t("pages.surgery.room")} value={roomLabel(surgicalCase.room)} />
        <DetailMetric label={t("pages.surgery.scheduledStart")} value={surgicalCase.scheduledStartAt ? formatDate(surgicalCase.scheduledStartAt, { dateStyle: "medium", timeStyle: "short" }) : t("pages.surgery.unscheduled")} />
        <DetailMetric label={t("pages.surgery.checklist")} value={t("pages.surgery.checklistProgress", { complete: progress.complete, total: progress.total })} />
        <DetailMetric label={t("pages.surgery.surgeon")} value={surgicalCase.surgeon?.fullName ?? "-"} />
        <DetailMetric label={t("pages.surgery.anesthesiologist")} value={surgicalCase.anesthesiologist?.fullName ?? "-"} />
        <DetailMetric label={t("pages.surgery.pacuBay")} value={surgicalCase.pacuBay ?? "-"} />
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        <SurgicalCaseStatusBadge status={surgicalCase.status} />
        <PreOpStatusBadge status={surgicalCase.preOpStatus} />
        <PostOpStatusBadge status={surgicalCase.postOpStatus} />
        <PACUStatusBadge status={surgicalCase.pacuStatus} />
      </div>
      <div className="mt-4 grid gap-3 md:grid-cols-3">
        <ActivityList title={t("pages.surgery.suppliesUsed")} empty={t("pages.surgery.noSuppliesUsed")}>
          {surgicalCase.supplyUsages.map((usage) => (
            <li key={usage.id} className="flex items-center justify-between gap-2">
              <span className="truncate">{usage.item?.name ?? usage.itemId}</span>
              <Badge variant="outline">{usage.quantity}</Badge>
            </li>
          ))}
        </ActivityList>
        <ActivityList title={t("pages.surgery.anesthesiaEvents")} empty={t("pages.surgery.noAnesthesiaEvents")}>
          {surgicalCase.anesthesiaEvents.map((event) => (
            <li key={event.id}>
              <span className="block truncate">{event.eventType}</span>
              <span className="text-[11px] text-muted-foreground">{formatRelative(event.eventTime)}</span>
            </li>
          ))}
        </ActivityList>
        <ActivityList title={t("pages.surgery.complications")} empty={t("pages.surgery.noComplications")}>
          {surgicalCase.complications.map((complication) => (
            <li key={complication.id}>
              <span className="block truncate">{complication.complicationType}</span>
              <Badge variant={complication.severity === "critical" || complication.severity === "major" ? "destructive" : "warning"}>
                {t(`surgery.complicationSeverity.${complication.severity}` as TranslationKey)}
              </Badge>
            </li>
          ))}
        </ActivityList>
      </div>
    </div>
  );
}

function CaseListPanel({
  title,
  rows,
  isLoading,
  emptyTitle,
  emptyDescription,
  renderMeta,
  renderActions,
}: {
  title: string;
  rows: SurgicalCase[];
  isLoading?: boolean;
  emptyTitle: string;
  emptyDescription: string;
  renderMeta: (row: SurgicalCase) => React.ReactNode;
  renderActions?: (row: SurgicalCase) => React.ReactNode;
}) {
  if (isLoading) {
    return <RoomSkeleton />;
  }
  if (rows.length === 0) {
    return <EmptyState icon={Scissors} title={emptyTitle} description={emptyDescription} />;
  }
  return (
    <div className="space-y-3">
      <h2 className="text-sm font-semibold">{title}</h2>
      <div className="grid gap-3">
        {rows.map((row) => (
          <div key={row.id} className="flex flex-col gap-3 rounded-lg border border-border bg-surface p-4 lg:flex-row lg:items-center lg:justify-between">
            <div className="min-w-0">
              <p className="font-mono text-xs text-muted-foreground">{row.caseNumber}</p>
              <p className="truncate font-medium">{row.procedureType}</p>
              <p className="truncate text-sm text-muted-foreground">{patientName(row)}</p>
              <div className="mt-2 flex flex-wrap gap-2 text-xs text-muted-foreground">{renderMeta(row)}</div>
            </div>
            {renderActions ? <div className="flex shrink-0 flex-wrap gap-2">{renderActions(row)}</div> : null}
          </div>
        ))}
      </div>
    </div>
  );
}

function SurgicalCaseFormDialog({
  open,
  title,
  description,
  form,
  setForm,
  patients,
  departments,
  rooms,
  doctors,
  nurses,
  staff,
  submitLabel,
  isPending,
  scheduleOnly,
  onOpenChange,
  onSubmit,
}: {
  open: boolean;
  title: string;
  description: string;
  form: CreateForm;
  setForm: React.Dispatch<React.SetStateAction<CreateForm>>;
  patients: Array<{ value: string; label: string }>;
  departments: Array<{ value: string; label: string }>;
  rooms: Array<{ value: string; label: string }>;
  doctors: Array<{ value: string; label: string }>;
  nurses: Array<{ value: string; label: string }>;
  staff: Array<{ value: string; label: string }>;
  submitLabel: string;
  isPending?: boolean;
  scheduleOnly?: boolean;
  onOpenChange: (open: boolean) => void;
  onSubmit: () => void;
}) {
  const { t } = useI18n();
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-4xl">
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>{description}</DialogDescription>
        </DialogHeader>
        <div className="grid max-h-[70vh] gap-3 overflow-auto pr-1 sm:grid-cols-2">
          {!scheduleOnly ? (
            <>
              <SelectField label={t("pages.surgery.selectPatient")} value={form.patientId} onChange={(patientId) => setForm((current) => ({ ...current, patientId }))} options={patients} required />
              <SelectField label={t("pages.surgery.caseType")} value={form.caseType} onChange={(caseType) => setForm((current) => ({ ...current, caseType: caseType as SurgicalCaseType }))} options={CASE_TYPES.map((caseType) => ({ value: caseType, label: t(`surgery.caseType.${caseType}` as TranslationKey) }))} required />
              <TextField label={t("pages.surgery.procedureType")} value={form.procedureType} onChange={(procedureType) => setForm((current) => ({ ...current, procedureType }))} required />
              <TextField label={t("pages.surgery.surgicalSpecialty")} value={form.surgicalSpecialty} onChange={(surgicalSpecialty) => setForm((current) => ({ ...current, surgicalSpecialty }))} required />
              <SelectField label={t("common.priority")} value={form.priority} onChange={(priority) => setForm((current) => ({ ...current, priority: priority as SurgicalPriority }))} options={PRIORITIES.map((priority) => ({ value: priority, label: t(`surgery.priority.${priority}` as TranslationKey) }))} required />
              <SelectField label={t("common.department")} value={form.departmentId} onChange={(departmentId) => setForm((current) => ({ ...current, departmentId }))} options={departments} />
              <TextAreaField className="sm:col-span-2" label={t("pages.surgery.diagnosis")} value={form.diagnosis} onChange={(diagnosis) => setForm((current) => ({ ...current, diagnosis }))} required />
            </>
          ) : null}
          <SelectField label={t("pages.surgery.room")} value={form.roomId} onChange={(roomId) => setForm((current) => ({ ...current, roomId }))} options={rooms} required={scheduleOnly} />
          <TextField label={t("pages.surgery.scheduledStart")} type="datetime-local" value={form.scheduledStartAt} onChange={(scheduledStartAt) => setForm((current) => ({ ...current, scheduledStartAt }))} required={scheduleOnly} />
          <TextField label={t("pages.surgery.durationMinutes")} type="number" min="1" value={form.estimatedDurationMinutes} onChange={(estimatedDurationMinutes) => setForm((current) => ({ ...current, estimatedDurationMinutes }))} />
          <TextField label={t("pages.surgery.turnover")} type="number" min="0" value={form.turnoverMinutes} onChange={(turnoverMinutes) => setForm((current) => ({ ...current, turnoverMinutes }))} />
          <SelectField label={t("pages.surgery.surgeon")} value={form.surgeonId} onChange={(surgeonId) => setForm((current) => ({ ...current, surgeonId }))} options={doctors} />
          <SelectField label={t("pages.surgery.assistantSurgeon")} value={form.assistantSurgeonId} onChange={(assistantSurgeonId) => setForm((current) => ({ ...current, assistantSurgeonId }))} options={doctors} />
          <SelectField label={t("pages.surgery.anesthesiologist")} value={form.anesthesiologistId} onChange={(anesthesiologistId) => setForm((current) => ({ ...current, anesthesiologistId }))} options={doctors} />
          <SelectField label={t("pages.surgery.scrubNurse")} value={form.scrubNurseId} onChange={(scrubNurseId) => setForm((current) => ({ ...current, scrubNurseId }))} options={nurses} />
          <SelectField label={t("pages.surgery.circulatingNurse")} value={form.circulatingNurseId} onChange={(circulatingNurseId) => setForm((current) => ({ ...current, circulatingNurseId }))} options={nurses} />
          <SelectField label={t("pages.surgery.orTechnician")} value={form.orTechnicianId} onChange={(orTechnicianId) => setForm((current) => ({ ...current, orTechnicianId }))} options={staff} />
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>{t("common.cancel")}</Button>
          <Button
            onClick={onSubmit}
            disabled={
              isPending ||
              (scheduleOnly ? !form.roomId || !form.scheduledStartAt : !form.patientId || !form.procedureType.trim() || !form.surgicalSpecialty.trim() || !form.diagnosis.trim())
            }
          >
            {submitLabel}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function SelectField({
  label,
  value,
  onChange,
  options,
  required,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: Array<{ value: string; label: string }>;
  required?: boolean;
}) {
  const { t } = useI18n();
  return (
    <div className="space-y-1.5">
      <Label>{label}</Label>
      <Select value={value || NONE} onValueChange={(next) => onChange(next === NONE ? "" : next)}>
        <SelectTrigger aria-label={label}>
          <SelectValue placeholder={label} />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={NONE} disabled={required}>
            {required ? label : t("common.none")}
          </SelectItem>
          {options.map((option) => (
            <SelectItem key={option.value} value={option.value}>
              {option.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}

function TextField({
  label,
  value,
  onChange,
  type = "text",
  required,
  min,
  step,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: string;
  required?: boolean;
  min?: string;
  step?: string;
}) {
  return (
    <div className="space-y-1.5">
      <Label>{label}</Label>
      <Input type={type} value={value} min={min} step={step} onChange={(event) => onChange(event.target.value)} required={required} />
    </div>
  );
}

function TextAreaField({
  label,
  value,
  onChange,
  required,
  className,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  required?: boolean;
  className?: string;
}) {
  return (
    <div className={cn("space-y-1.5", className)}>
      <Label>{label}</Label>
      <Textarea value={value} onChange={(event) => onChange(event.target.value)} required={required} />
    </div>
  );
}

function DetailMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-border bg-muted/30 p-3">
      <p className="text-[11px] font-medium uppercase tracking-wider text-muted-foreground">{label}</p>
      <p className="mt-1 truncate text-sm font-medium">{value}</p>
    </div>
  );
}

function ActivityList({ title, empty, children }: { title: string; empty: string; children: React.ReactNode }) {
  const childArray = React.Children.toArray(children);
  return (
    <div className="rounded-md border border-border p-3">
      <p className="text-sm font-medium">{title}</p>
      {childArray.length > 0 ? (
        <ul className="mt-2 space-y-2 text-xs">{children}</ul>
      ) : (
        <p className="mt-2 text-xs text-muted-foreground">{empty}</p>
      )}
    </div>
  );
}

function RoomSkeleton() {
  return (
    <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
      {Array.from({ length: 4 }).map((_, index) => (
        <div key={index} className="h-36 animate-pulse rounded-lg border border-border bg-muted/40" />
      ))}
    </div>
  );
}
