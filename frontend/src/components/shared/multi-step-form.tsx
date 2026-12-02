"use client";

import * as React from "react";
import { type FieldValues, type UseFormReturn } from "react-hook-form";

import { Stepper, type StepDef } from "./stepper";

interface MultiStepContextValue<TValues extends FieldValues = FieldValues> {
  form: UseFormReturn<TValues>;
  steps: StepDef[];
  currentIndex: number;
  visitedIndexes: number[];
  next: () => Promise<boolean>;
  prev: () => void;
  goTo: (index: number) => void;
  isFirst: boolean;
  isLast: boolean;
}

const MultiStepContext = React.createContext<MultiStepContextValue<FieldValues> | null>(null);

export function useMultiStep<
  TValues extends FieldValues = FieldValues,
>(): MultiStepContextValue<TValues> {
  const ctx = React.useContext(MultiStepContext);
  if (!ctx) throw new Error("useMultiStep must be used inside <MultiStepForm>");
  return ctx as unknown as MultiStepContextValue<TValues>;
}

interface MultiStepFormProps<TValues extends FieldValues> {
  form: UseFormReturn<TValues>;
  steps: StepDef[];
  /**
   * Per-step list of field names to validate before allowing `next()`.
   * Mirrors the order of `steps`. Pass an empty array to skip validation
   * for a given step.
   */
  fieldsByStep: Array<readonly string[]>;
  initialStep?: number;
  onStepChange?: (index: number) => void;
  onComplete?: (values: TValues) => void | Promise<void>;
  children: React.ReactNode;
}

function clampStepIndex(index: number, stepCount: number): number {
  if (stepCount <= 0) return 0;
  return Math.max(0, Math.min(stepCount - 1, index));
}

/**
 * Provider for sectioned forms. All sections share one RHF instance so
 * cross-step validation, draft saving, and final submit are trivial.
 *
 * Layout:
 *   <MultiStepForm …>
 *     <MultiStepHeader />     ← Stepper + optional draft chip
 *     <MultiStepBody>
 *       <Step1 />             ← shown when currentIndex === 0
 *       <Step2 />             ← idx 1, etc.
 *     </MultiStepBody>
 *     <MultiStepFooter />     ← Back/Next buttons
 *   </MultiStepForm>
 */
export function MultiStepForm<TValues extends FieldValues>({
  form,
  steps,
  fieldsByStep,
  initialStep = 0,
  onStepChange,
  onComplete,
  children,
}: MultiStepFormProps<TValues>) {
  const safeInitialStep = clampStepIndex(initialStep, steps.length);
  const [currentIndex, setCurrentIndex] = React.useState(safeInitialStep);
  const [visitedIndexes, setVisitedIndexes] = React.useState<number[]>([
    safeInitialStep,
  ]);

  const commitStep = React.useCallback(
    (index: number) => {
      const nextIndex = clampStepIndex(index, steps.length);
      setCurrentIndex(nextIndex);
      setVisitedIndexes((v) => Array.from(new Set([...v, nextIndex])));
      onStepChange?.(nextIndex);
    },
    [onStepChange, steps.length],
  );

  const next = React.useCallback(async () => {
    const fields = fieldsByStep[currentIndex] ?? [];
    const ok = fields.length === 0 ? true : await form.trigger(fields as never);
    if (!ok) return false;
    if (currentIndex >= steps.length - 1) {
      const values = form.getValues();
      await onComplete?.(values);
      return true;
    }
    commitStep(currentIndex + 1);
    return true;
  }, [commitStep, currentIndex, fieldsByStep, form, onComplete, steps.length]);

  const prev = React.useCallback(() => {
    commitStep(currentIndex - 1);
  }, [commitStep, currentIndex]);

  const goTo = React.useCallback(
    (index: number) => {
      commitStep(index);
    },
    [commitStep],
  );

  const value = React.useMemo<MultiStepContextValue<TValues>>(
    () => ({
      form,
      steps,
      currentIndex,
      visitedIndexes,
      next,
      prev,
      goTo,
      isFirst: currentIndex === 0,
      isLast: currentIndex === steps.length - 1,
    }),
    [currentIndex, form, goTo, next, prev, steps, visitedIndexes],
  );

  return (
    <MultiStepContext.Provider
      value={value as unknown as MultiStepContextValue<FieldValues>}
    >
      {children}
    </MultiStepContext.Provider>
  );
}

export function MultiStepHeader({ trailing }: { trailing?: React.ReactNode }) {
  const { steps, currentIndex, goTo, visitedIndexes } = useMultiStep();
  return (
    <div className="flex flex-col gap-3 border-b border-border pb-4 sm:flex-row sm:items-center sm:justify-between">
      <Stepper
        steps={steps}
        current={currentIndex}
        completed={visitedIndexes.filter((i) => i < currentIndex)}
        onJump={goTo}
        className="flex-1"
      />
      {trailing}
    </div>
  );
}

interface StepProps {
  /** Zero-based index of this step. */
  index: number;
  children: React.ReactNode;
}

export function Step({ index, children }: StepProps) {
  const { currentIndex } = useMultiStep();
  if (currentIndex !== index) return null;
  return <div className="animate-fade-in">{children}</div>;
}
