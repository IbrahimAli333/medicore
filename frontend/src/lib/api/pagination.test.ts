import { describe, expect, it } from "vitest";

import { BACKEND_MAX_PAGE_SIZE, clampBackendPageSize } from "./pagination";

describe("clampBackendPageSize", () => {
  it("keeps valid values and clamps invalid bounds", () => {
    expect(clampBackendPageSize(25)).toBe(25);
    expect(clampBackendPageSize(500)).toBe(BACKEND_MAX_PAGE_SIZE);
    expect(clampBackendPageSize(0)).toBe(1);
  });
});
