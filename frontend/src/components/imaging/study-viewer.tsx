"use client";

import { Maximize2, Ruler, ScanLine, ZoomIn } from "lucide-react";

import { ModalityChip } from "@/components/imaging/imaging-badges";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils/cn";
import { type ImagingOrder } from "@/types/imaging";

export function StudyViewer({
  order,
  className,
}: {
  order?: ImagingOrder;
  className?: string;
}) {
  return (
    <div className={cn("overflow-hidden rounded-lg border border-border bg-black/80 text-white", className)}>
      <div className="flex items-center justify-between gap-3 border-b border-white/10 bg-black/40 px-3 py-2 text-xs">
        <div className="flex items-center gap-2">
          {order ? <ModalityChip modality={order.modalityCode} /> : null}
          <span className="font-mono">{order?.orderNumber ?? "No study selected"}</span>
          {order?.bodyPart ? <span className="text-white/60">· {order.bodyPart}</span> : null}
        </div>
        <div className="flex items-center gap-1">
          <Button variant="ghost" size="icon" className="h-7 w-7 text-white/70 hover:text-white" aria-label="Zoom">
            <ZoomIn className="h-3.5 w-3.5" />
          </Button>
          <Button variant="ghost" size="icon" className="h-7 w-7 text-white/70 hover:text-white" aria-label="Measure">
            <Ruler className="h-3.5 w-3.5" />
          </Button>
          <Button variant="ghost" size="icon" className="h-7 w-7 text-white/70 hover:text-white" aria-label="Fullscreen">
            <Maximize2 className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>
      <div className="flex min-h-[320px] items-center justify-center bg-[radial-gradient(circle_at_50%_50%,rgba(255,255,255,0.06),transparent)]">
        <div className="flex flex-col items-center gap-2 text-center text-white/70">
          <ScanLine className="h-10 w-10 text-white/50" />
          <p className="text-sm font-medium text-white/90">
            {order?.studyDescription ?? "Imaging study"}
          </p>
          <p className="max-w-sm text-xs text-white/50">
            PACS/DICOM rendering is not embedded in this phase; workflow and report data are live.
          </p>
        </div>
      </div>
    </div>
  );
}
