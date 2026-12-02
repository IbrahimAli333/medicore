"use client";

import { Edit3, ShieldOff, UserCheck } from "lucide-react";
import * as React from "react";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { TypedConfirmDialog } from "@/components/shared/typed-confirm-dialog";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { getApiErrorMessage } from "@/lib/api/errors";
import { useUpdateStaff } from "@/lib/hooks/use-staff";
import { toastError, toastSaved } from "@/lib/utils/toast";
import { type Staff, type StaffStatus } from "@/types/staff";

interface StaffActionsBarProps {
  staff: Staff;
}

/**
 * Inline action bar rendered inside the (server-rendered) staff profile
 * header. Owns its own dialog state so the page can stay a server component.
 *
 * Uses the same TanStack Query staff update mutation as the staff list.
 */
export function StaffActionsBar({ staff }: StaffActionsBarProps) {
  const [status, setStatus] = React.useState<StaffStatus>(staff.status);
  const [suspendOpen, setSuspendOpen] = React.useState(false);
  const [terminateOpen, setTerminateOpen] = React.useState(false);
  const updateStaff = useUpdateStaff();

  const isSuspended = status === "suspended";
  const pending = updateStaff.isPending;

  async function commitSuspend() {
    const next: StaffStatus = isSuspended ? "active" : "suspended";
    setSuspendOpen(false);
    try {
      const updated = await updateStaff.mutateAsync({ id: staff.id, payload: { status: next } });
      setStatus(updated.status);
      toastSaved(`${isSuspended ? "Reinstated" : "Suspended"} ${staff.firstName} ${staff.lastName}`);
    } catch (err) {
      toastError(
        isSuspended ? "Couldn't reinstate" : "Couldn't suspend",
        getApiErrorMessage(err),
      );
    }
  }

  async function commitTerminate() {
    try {
      const updated = await updateStaff.mutateAsync({ id: staff.id, payload: { status: "terminated" } });
      setStatus(updated.status);
      toastSaved(`Terminated ${staff.firstName} ${staff.lastName}`);
      setTerminateOpen(false);
    } catch (err) {
      toastError(
        "Couldn't terminate",
        getApiErrorMessage(err),
      );
    }
  }

  return (
    <>
      <Button variant="outline" size="sm">
        <Edit3 className="h-4 w-4" /> Edit
      </Button>

      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="outline" size="sm">
            More
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-48">
          <DropdownMenuItem onSelect={() => setSuspendOpen(true)}>
            {isSuspended ? (
              <>
                <UserCheck className="h-4 w-4" /> Reinstate
              </>
            ) : (
              <>
                <ShieldOff className="h-4 w-4" /> Suspend
              </>
            )}
          </DropdownMenuItem>
          <DropdownMenuSeparator />
          <DropdownMenuItem
            className="text-destructive focus:text-destructive"
            onSelect={() => setTerminateOpen(true)}
          >
            Terminate…
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>

      <ConfirmDialog
        open={suspendOpen}
        onOpenChange={setSuspendOpen}
        title={
          isSuspended
            ? `Reinstate ${staff.firstName} ${staff.lastName}?`
            : `Suspend ${staff.firstName} ${staff.lastName}?`
        }
        description={
          isSuspended
            ? "Account access and visit assignments will be restored."
            : "Suspended staff lose access to the system and cannot be assigned to new visits. You can undo from the toast."
        }
        confirmLabel={isSuspended ? "Reinstate" : "Suspend"}
        destructive={!isSuspended}
        loading={pending}
        onConfirm={commitSuspend}
      />

      <TypedConfirmDialog
        open={terminateOpen}
        onOpenChange={setTerminateOpen}
        title={`Terminate ${staff.firstName} ${staff.lastName}?`}
        description={
          <>
            This removes the user from all active rosters and revokes login.
            Historical records remain attached for audit and reporting.
          </>
        }
        expectedText={`${staff.firstName} ${staff.lastName}`.trim()}
        confirmLabel="Terminate"
        loading={pending}
        onConfirm={commitTerminate}
      />
    </>
  );
}
