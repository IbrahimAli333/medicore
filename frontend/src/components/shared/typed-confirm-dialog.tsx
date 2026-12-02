"use client";

import { AlertTriangle } from "lucide-react";
import * as React from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { useI18n } from "@/i18n";

interface TypedConfirmDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: React.ReactNode;
  /** The exact string the user must type to enable the confirm button. */
  expectedText: string;
  /** Label shown above the input. Default: "Type {expectedText} to confirm". */
  inputLabel?: string;
  confirmLabel?: string;
  cancelLabel?: string;
  loading?: boolean;
  onConfirm: () => void | Promise<void>;
}

/**
 * Destructive confirmation that requires the user to type a specific string
 * (typically the entity name or code) before the action is enabled.
 *
 * Use for: delete department, terminate staff, force-discharge a visit.
 * Don't use for: routine cancellations or undoable archives — those should
 * use the cheaper `<ConfirmDialog>` with an Undo toast instead.
 */
export function TypedConfirmDialog({
  open,
  onOpenChange,
  title,
  description,
  expectedText,
  inputLabel,
  confirmLabel,
  cancelLabel,
  loading,
  onConfirm,
}: TypedConfirmDialogProps) {
  const { t } = useI18n();
  const [value, setValue] = React.useState("");
  // "Type {text} to confirm" — split around the placeholder so word order can
  // differ per language while the expected text stays in a <code> element.
  const [promptBefore = "", promptAfter = ""] = t("shared.typedConfirm.prompt").split("{text}");
  const typePrompt = [promptBefore, promptAfter] as const;
  const inputRef = React.useRef<HTMLInputElement | null>(null);

  React.useEffect(() => {
    if (!open) setValue("");
    if (open) {
      // Defer to let the dialog mount, then focus.
      const timer = window.setTimeout(() => inputRef.current?.focus(), 60);
      return () => window.clearTimeout(timer);
    }
  }, [open]);

  const matches = value.trim() === expectedText;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <div className="flex items-start gap-3">
            <span className="mt-0.5 flex h-8 w-8 items-center justify-center rounded-full bg-destructive/10 text-destructive">
              <AlertTriangle className="h-4 w-4" />
            </span>
            <div className="space-y-1">
              <DialogTitle>{title}</DialogTitle>
              {description ? (
                <DialogDescription>{description}</DialogDescription>
              ) : null}
            </div>
          </div>
        </DialogHeader>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!matches || loading) return;
            await onConfirm();
          }}
          className="space-y-2"
        >
          <label className="text-xs text-muted-foreground">
            {inputLabel ?? (
              <>
                {typePrompt[0]}
                <code className="rounded bg-muted px-1 font-mono text-[11px] text-foreground">
                  {expectedText}
                </code>
                {typePrompt[1]}
              </>
            )}
          </label>
          <Input
            ref={inputRef}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            spellCheck={false}
            autoComplete="off"
            aria-invalid={value.length > 0 && !matches}
          />
          <DialogFooter className="gap-2 sm:gap-2">
            <Button
              type="button"
              variant="ghost"
              onClick={() => onOpenChange(false)}
              disabled={loading}
            >
              {cancelLabel ?? t("common.cancel")}
            </Button>
            <Button
              type="submit"
              variant="destructive"
              disabled={!matches || loading}
              loading={loading}
            >
              {confirmLabel ?? t("common.delete")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
