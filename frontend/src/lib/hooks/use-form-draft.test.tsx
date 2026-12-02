import * as React from "react";
import { act } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { useForm } from "react-hook-form";
import { afterEach, describe, expect, it, vi } from "vitest";

import { useFormDraft } from "./use-form-draft";

interface DraftValues {
  name: string;
}

function DraftHarness({ draftKey }: { draftKey: string }) {
  const form = useForm<DraftValues>({ defaultValues: { name: "" } });
  useFormDraft({ key: draftKey, form, debounceMs: 0, storage: "memory" });
  return <input aria-label="name" {...form.register("name")} />;
}

describe("useFormDraft", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("keeps memory drafts out of localStorage and restores within the runtime", async () => {
    vi.useFakeTimers();
    const setItem = vi.spyOn(Storage.prototype, "setItem");
    const draftKey = `draft:test:${crypto.randomUUID()}`;

    const first = render(<DraftHarness draftKey={draftKey} />);
    fireEvent.change(screen.getByLabelText("name"), { target: { value: "Ada" } });
    act(() => {
      vi.runOnlyPendingTimers();
    });
    vi.useRealTimers();

    expect(setItem).not.toHaveBeenCalled();
    first.unmount();

    render(<DraftHarness draftKey={draftKey} />);
    expect(await screen.findByDisplayValue("Ada")).toBeInTheDocument();
  });
});
