"use client";

import * as React from "react";

import { DoctorSelect } from "@/components/appointments/doctor-select";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form-field";
import { useI18n } from "@/i18n";
import { type AppointmentProvider } from "@/types/appointment";
import { type Visit } from "@/types/visit";

interface ProviderAssignmentDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  visit?: Visit | null;
  doctors: AppointmentProvider[];
  providersLoading?: boolean;
  loading?: boolean;
  onConfirm: (doctorId: string) => void | Promise<void>;
}

export function ProviderAssignmentDialog({
  open,
  onOpenChange,
  visit,
  doctors,
  providersLoading = false,
  loading = false,
  onConfirm,
}: ProviderAssignmentDialogProps) {
  const { t } = useI18n();
  const [doctorId, setDoctorId] = React.useState("");

  React.useEffect(() => {
    if (open) {
      setDoctorId("");
    }
  }, [open, visit?.id]);

  async function handleConfirm() {
    if (!doctorId) return;
    await onConfirm(doctorId);
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{t("pages.visits.assignProvider")}</DialogTitle>
          <DialogDescription>
            {visit
              ? t("pages.visits.assignProviderDesc", { patient: visit.patientName })
              : t("pages.visits.assignProviderGenericDesc")}
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-4">
          {visit ? (
            <div className="rounded-md border border-border bg-surface p-3 text-xs text-muted-foreground">
              <p className="font-medium text-foreground">{visit.departmentName}</p>
              <p className="mt-1 line-clamp-2">{visit.chiefComplaint ?? t("pages.visits.noComplaintShort")}</p>
            </div>
          ) : null}
          <FormField
            label={t("checkIn.clinician")}
            htmlFor="assignDoctorId"
            required
            description={
              providersLoading
                ? t("checkIn.loadingClinicians")
                : t("pages.visits.assignProviderSelectDesc")
            }
          >
            <DoctorSelect
              id="assignDoctorId"
              value={doctorId}
              onChange={setDoctorId}
              doctors={doctors}
              departmentId={visit?.departmentId || undefined}
              emptyLabel={providersLoading ? t("checkIn.loadingClinicians") : undefined}
            />
          </FormField>
        </div>

        <DialogFooter className="gap-2 sm:gap-2">
          <Button type="button" variant="ghost" onClick={() => onOpenChange(false)} disabled={loading}>
            {t("common.cancel")}
          </Button>
          <Button type="button" onClick={handleConfirm} disabled={!doctorId} loading={loading}>
            {t("pages.visits.assign")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
