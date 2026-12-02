import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import DepartmentDetailPage from "@/app/(dashboard)/departments/[id]/page";
import { useDepartment } from "@/lib/hooks/use-departments";
import { useStaff } from "@/lib/hooks/use-staff";
import { type Paginated } from "@/types/common";
import { type Department } from "@/types/department";

const useParamsMock = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", () => ({
  useParams: useParamsMock,
}));

vi.mock("@/i18n", () => ({
  useI18n: () => ({
    t: (key: string) => (key === "common.tryAgain" ? "Try again" : key),
  }),
}));

vi.mock("@/lib/hooks/use-departments", () => ({
  useDepartment: vi.fn(),
}));

vi.mock("@/lib/hooks/use-staff", () => ({
  useStaff: vi.fn(),
}));

function queryResult<T>(data: T) {
  return {
    data,
    error: null,
    isError: false,
    isLoading: false,
    refetch: vi.fn(),
  };
}

function errorResult(error: Error, refetch = vi.fn()) {
  return {
    data: undefined,
    error,
    isError: true,
    isLoading: false,
    refetch,
  };
}

function paginated<T>(data: T[]): Paginated<T> {
  return {
    data,
    page: 1,
    pageSize: 100,
    total: data.length,
  };
}

const department: Department = {
  id: "dept-1",
  code: "CARD",
  name: "Cardiology",
  status: "active",
  createdAt: "2026-06-07T00:00:00.000Z",
};

describe("DepartmentDetailPage staff lookup", () => {
  beforeEach(() => {
    useParamsMock.mockReturnValue({ id: "dept-1" });
    vi.mocked(useDepartment).mockReset();
    vi.mocked(useStaff).mockReset();
    vi.mocked(useDepartment).mockReturnValue(queryResult(department) as unknown as ReturnType<typeof useDepartment>);
    vi.mocked(useStaff).mockReturnValue(queryResult(paginated([])) as unknown as ReturnType<typeof useStaff>);
  });

  it("renders a retryable staff roster error instead of an empty roster", () => {
    const refetch = vi.fn();
    vi.mocked(useStaff).mockReturnValue(
      errorResult(new Error("Staff lookup failed"), refetch) as unknown as ReturnType<typeof useStaff>,
    );

    render(<DepartmentDetailPage />);

    expect(screen.getByRole("alert")).toHaveTextContent("Staff roster unavailable");
    expect(screen.getByText("Staff lookup failed")).toBeInTheDocument();
    expect(screen.queryByText("No staff rostered to this department yet.")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(refetch).toHaveBeenCalled();
  });
});
