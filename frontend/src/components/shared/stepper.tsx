"use client";

import { Check } from "lucide-react";

import { useI18n } from "@/i18n";
import { cn } from "@/lib/utils/cn";

export interface StepDef {
  id: string;
  label: string;
  description?: string;
}

interface StepperProps {
  steps: StepDef[];
  current: number;
  /** Step indices the user has visited; used to surface check marks early. */
  completed?: number[];
  onJump?: (index: number) => void;
  className?: string;
  orientation?: "horizontal" | "vertical";
}

export function Stepper({
  steps,
  current,
  completed = [],
  onJump,
  className,
  orientation = "horizontal",
}: StepperProps) {
  const { t } = useI18n();
  const isHorizontal = orientation === "horizontal";

  return (
    <ol
      className={cn(
        isHorizontal
          ? "grid grid-cols-2 gap-2 sm:flex sm:flex-row sm:items-center sm:overflow-x-auto"
          : "flex flex-col gap-2",
        className,
      )}
      aria-label={t("shared.stepper.progress")}
    >
      {steps.map((step, idx) => {
        const isCurrent = idx === current;
        const isComplete = completed.includes(idx) || idx < current;
        const isClickable = onJump && (isComplete || isCurrent);
        const showConnector = idx < steps.length - 1;
        return (
          <li
            key={step.id}
            className={cn(
              "flex min-w-0 items-center gap-2 sm:gap-3",
              isHorizontal ? "w-full sm:flex-1 sm:shrink-0" : "",
            )}
            aria-current={isCurrent ? "step" : undefined}
          >
            <button
              type="button"
              disabled={!isClickable}
              onClick={() => isClickable && onJump?.(idx)}
              className={cn(
                "group flex min-w-0 items-center gap-2 text-left sm:gap-3",
                isHorizontal && "w-full",
                !isClickable && "cursor-default",
              )}
            >
              <span
                className={cn(
                  "flex h-7 w-7 shrink-0 items-center justify-center rounded-full border text-xs font-medium transition-colors",
                  isComplete && "border-primary bg-primary text-primary-foreground",
                  isCurrent && !isComplete && "border-primary text-primary",
                  !isComplete && !isCurrent && "border-border text-muted-foreground",
                )}
              >
                {isComplete ? (
                  <Check className="h-3.5 w-3.5" />
                ) : (
                  <span>{idx + 1}</span>
                )}
              </span>
              <span className="flex min-w-0 flex-col">
                <span
                  className={cn(
                    "truncate text-sm font-medium",
                    isCurrent ? "text-foreground" : "text-muted-foreground",
                  )}
                >
                  {step.label}
                </span>
                {step.description ? (
                  <span className="truncate text-[11px] text-muted-foreground">
                    {step.description}
                  </span>
                ) : null}
              </span>
            </button>
            {showConnector ? (
              <span
                className={cn(
                  isHorizontal
                    ? "mx-1 hidden h-px flex-1 shrink-0 bg-border sm:block"
                    : "ml-3 h-6 w-px shrink-0 bg-border",
                  isComplete && "bg-primary/60",
                )}
                aria-hidden
              />
            ) : null}
          </li>
        );
      })}
    </ol>
  );
}
