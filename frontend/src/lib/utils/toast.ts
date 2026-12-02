import { toast } from "sonner";

/**
 * Shared mutation toast helpers. Keep call-sites terse and the messaging
 * consistent across modules.
 */

export function toastSaved(label: string, detail?: string) {
  toast.success(label, { description: detail, duration: 2500 });
}

export function toastError(
  label: string,
  detail?: string,
  options?: { retry?: () => void },
) {
  toast.error(label, {
    description: detail,
    duration: 6000,
    action: options?.retry
      ? { label: "Retry", onClick: options.retry }
      : undefined,
  });
}

/**
 * For reversible operations (archive, suspend, bulk patch). Shows a success
 * toast with an "Undo" button that calls `onUndo`.
 */
export function toastWithUndo(
  label: string,
  detail: string,
  onUndo: () => void,
) {
  toast.success(label, {
    description: detail,
    duration: 6000,
    action: { label: "Undo", onClick: onUndo },
  });
}
