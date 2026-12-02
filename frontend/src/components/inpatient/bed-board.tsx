"use client";

import { ArrowRightLeft, Check, CircleSlash, Sparkles } from "lucide-react";
import Link from "next/link";

import { AdmissionStatusBadge, BedStatusBadge, InpatientFlags } from "@/components/inpatient/inpatient-badges";
import { Button } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/utils/cn";
import { type BedBoardBed, type BedBoardWard } from "@/types/inpatient";

const BED_TONE: Record<BedBoardBed["status"], string> = {
  available: "border-success/40 bg-success/5",
  occupied: "border-primary/40 bg-primary/5",
  cleaning: "border-warning/40 bg-warning/5",
  maintenance: "border-warning/40 bg-warning/10",
  out_of_service: "border-destructive/40 bg-destructive/5",
  reserved: "border-muted-foreground/30 bg-muted/40",
};

export function InpatientBedBoard({
  wards,
  onTransfer,
  onMarkCleaning,
  onMarkAvailable,
  onOutOfService,
  actionLoadingId,
}: {
  wards: BedBoardWard[];
  onTransfer?: (bed: BedBoardBed) => void;
  onMarkCleaning?: (bed: BedBoardBed) => void;
  onMarkAvailable?: (bed: BedBoardBed) => void;
  onOutOfService?: (bed: BedBoardBed) => void;
  actionLoadingId?: string | null;
}) {
  const { t } = useI18n();

  if (wards.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-border px-6 py-12 text-center text-sm text-muted-foreground">
        {t("pages.inpatient.noBedBoard")}
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {wards.map((ward) => (
        <section key={ward.id} className="space-y-3">
          <div className="flex flex-col gap-2 border-b border-border pb-2 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <h2 className="text-base font-semibold">{ward.name}</h2>
              <p className="text-xs text-muted-foreground">
                {ward.code} · {ward.occupiedBeds}/{ward.totalBeds} {t("pages.inpatient.occupied")} · {Math.round(ward.occupancyRate)}%
              </p>
            </div>
            <InpatientFlags isIcu={ward.isIcu} isolation={ward.isolationCapable} />
          </div>
          <div className="grid gap-3 lg:grid-cols-2">
            {ward.rooms.map((room) => (
              <div key={room.id} className="rounded-lg border border-border bg-surface p-3">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="text-sm font-semibold">
                      {t("pages.inpatient.room")} {room.roomNumber}
                    </p>
                    <p className="text-xs text-muted-foreground">{room.name ?? room.roomType.replace("_", " ")}</p>
                  </div>
                  <InpatientFlags isIcu={room.isIcu} isolation={room.isolationCapable} />
                </div>
                <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
                  {room.beds.map((bed) => (
                    <div key={bed.id} className={cn("min-h-[8rem] rounded-md border p-2", BED_TONE[bed.status])}>
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="truncate text-sm font-semibold">
                            {bed.label ?? `${t("pages.inpatient.bed")} ${bed.bedNumber}`}
                          </p>
                          <p className="text-[11px] text-muted-foreground">{bed.bedType.replace("_", " ")}</p>
                        </div>
                        <BedStatusBadge status={bed.status} compact />
                      </div>
                      <div className="mt-2">
                        <InpatientFlags isIcu={bed.isIcu} isolation={bed.isolation} />
                      </div>
                      {bed.admission ? (
                        <div className="mt-2 space-y-1 border-t border-border/60 pt-2">
                          <Link href={routes.inpatient.admissionDetail(bed.admission.id)} className="block truncate text-sm font-medium hover:underline">
                            {bed.admission.patient
                              ? `${bed.admission.patient.firstName} ${bed.admission.patient.lastName}`
                              : bed.admission.admissionNumber}
                          </Link>
                          <div className="flex flex-wrap gap-1">
                            <AdmissionStatusBadge status={bed.admission.status} />
                          </div>
                        </div>
                      ) : null}
                      <div className="mt-3 flex flex-wrap gap-1">
                        {bed.status === "available" && onTransfer ? (
                          <Button size="sm" variant="outline" onClick={() => onTransfer(bed)}>
                            <ArrowRightLeft className="h-3.5 w-3.5" />
                            {t("pages.inpatient.assign")}
                          </Button>
                        ) : null}
                        {bed.status === "cleaning" && onMarkAvailable ? (
                          <Button size="sm" variant="outline" loading={actionLoadingId === bed.id} onClick={() => onMarkAvailable(bed)}>
                            <Check className="h-3.5 w-3.5" />
                            {t("pages.inpatient.clean")}
                          </Button>
                        ) : null}
                        {bed.status === "occupied" && onMarkCleaning ? (
                          <Button size="sm" variant="ghost" disabled>
                            <Sparkles className="h-3.5 w-3.5" />
                            {t("pages.inpatient.occupied")}
                          </Button>
                        ) : null}
                        {bed.status !== "occupied" && onOutOfService ? (
                          <Button size="sm" variant="ghost" loading={actionLoadingId === bed.id} onClick={() => onOutOfService(bed)}>
                            <CircleSlash className="h-3.5 w-3.5" />
                            {t("pages.inpatient.outOfService")}
                          </Button>
                        ) : null}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}
