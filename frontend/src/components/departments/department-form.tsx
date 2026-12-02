"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Save } from "lucide-react";
import * as React from "react";
import { Controller, useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { getApiErrorDetails, getApiErrorMessage } from "@/lib/api/errors";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { type Department } from "@/types/department";

export const departmentFormSchema = z.object({
  code: z
    .string()
    .min(2, "At least 2 characters")
    .max(16, "Max 16 characters")
    .regex(/^[A-Z0-9_-]+$/, "Uppercase letters, digits, _ and - only"),
  name: z.string().min(2, "Required").max(80),
  description: z.string().max(500).optional().or(z.literal("")),
  status: z.enum(["active", "paused"]),
});

export type DepartmentFormValues = z.infer<typeof departmentFormSchema>;

interface DepartmentFormProps {
  defaultValues?: Partial<DepartmentFormValues>;
  onSubmitted?: (values: DepartmentFormValues) => Promise<void> | void;
  mode?: "create" | "edit";
  /** Codes that already exist — used for inline uniqueness validation. */
  existingCodes?: string[];
  isPending?: boolean;
}

export function DepartmentForm({
  defaultValues,
  onSubmitted,
  mode = "create",
  existingCodes = [],
  isPending,
}: DepartmentFormProps) {
  const {
    register,
    handleSubmit,
    control,
    setError,
    formState: { errors, isSubmitting, isDirty, dirtyFields },
    reset,
    watch,
  } = useForm<DepartmentFormValues>({
    resolver: zodResolver(departmentFormSchema),
    mode: "onBlur",
    defaultValues: {
      status: "active",
      ...defaultValues,
    },
  });

  const watchedCode = watch("code") ?? "";
  const watchedName = watch("name") ?? "";

  // Hint about uniqueness without blocking submit until the backend confirms.
  const codeCollision = React.useMemo(() => {
    const c = watchedCode.toUpperCase();
    if (!c || c === defaultValues?.code) return false;
    return existingCodes.includes(c);
  }, [watchedCode, existingCodes, defaultValues?.code]);

  const changeCount = Object.keys(dirtyFields).length;

  async function onSubmit(values: DepartmentFormValues) {
    if (codeCollision) {
      setError("code", { message: "A department with this code already exists" });
      return;
    }
    try {
      await onSubmitted?.(values);
      toastSaved(
        mode === "create"
          ? `Created department · ${values.name}`
          : `Saved changes to ${values.name}`,
      );
      if (mode === "create") {
        reset({ status: "active" });
      } else {
        reset(values);
      }
    } catch (err) {
      toastError(
        mode === "create"
          ? "Couldn't create department"
          : "Couldn't save changes",
        getApiErrorDetails(err) ?? getApiErrorMessage(err),
      );
    }
  }

  return (
    <form
      id="department-form"
      onSubmit={handleSubmit(onSubmit)}
      className="space-y-4"
      noValidate
    >
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <FormField
          label="Code"
          htmlFor="code"
          required
          error={errors.code?.message ?? (codeCollision ? "Already used" : undefined)}
          description="Short uppercase identifier (e.g. ER, ICU)."
        >
          <Input
            id="code"
            autoFocus={mode === "create"}
            autoComplete="off"
            spellCheck={false}
            className="font-mono uppercase tracking-wider"
            // Auto-uppercase as the user types — matches how charts code these.
            {...register("code", {
              setValueAs: (v: string) =>
                typeof v === "string" ? v.toUpperCase().trim() : v,
            })}
          />
        </FormField>
        <FormField label="Name" htmlFor="name" required error={errors.name?.message}>
          <Input id="name" autoComplete="off" {...register("name")} />
        </FormField>
        <FormField label="Status" htmlFor="status">
          <Controller
            control={control}
            name="status"
            render={({ field }) => (
              <Select value={field.value} onValueChange={field.onChange}>
                <SelectTrigger id="status">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="active">Active</SelectItem>
                  <SelectItem value="paused">Paused</SelectItem>
                </SelectContent>
              </Select>
            )}
          />
        </FormField>
        <FormField label="Description" htmlFor="description" className="md:col-span-2">
          <Textarea
            id="description"
            rows={3}
            placeholder="Optional context, scope, or escalation notes."
            {...register("description")}
          />
        </FormField>
      </div>

      <div className="flex items-center justify-between gap-2 pt-1">
        <p className="text-[11px] text-muted-foreground">
          {mode === "edit" && changeCount > 0 ? (
            <>
              {changeCount} unsaved change{changeCount === 1 ? "" : "s"}
            </>
          ) : (
            <>
              <kbd className="rounded border border-border bg-muted px-1 font-mono">
                Esc
              </kbd>{" "}
              to cancel
            </>
          )}
        </p>
        <Button
          type="submit"
          loading={isSubmitting || isPending}
          disabled={
            mode === "edit"
              ? !isDirty || codeCollision
              : codeCollision || !watchedName || !watchedCode
          }
        >
          <Save className="h-4 w-4" />
          {mode === "create" ? "Create department" : "Save changes"}
        </Button>
      </div>
    </form>
  );
}

export function defaultsFromDepartment(d: Department): Partial<DepartmentFormValues> {
  return {
    code: d.code,
    name: d.name,
    description: d.description ?? "",
    status: d.status === "archived" ? "paused" : d.status,
  };
}
