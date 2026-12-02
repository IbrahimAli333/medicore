import { describe, expect, it } from "vitest";

import {
  changePasswordPath,
  consumeExplicitLogout,
  markExplicitLogout,
  postLoginPath,
  safeReturnPath,
} from "./return-route";

function memoryStorage() {
  const values = new Map<string, string>();
  return {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => values.set(key, value),
    removeItem: (key: string) => values.delete(key),
  };
}

describe("protected return routes", () => {
  it("keeps a safe same-session local return route", () => {
    expect(
      postLoginPath({
        requestedPath: "/clinical?tab=orders#queue",
        fallback: "/visits",
        afterExplicitLogout: false,
      }),
    ).toBe("/clinical?tab=orders#queue");
  });

  it("clears a stale route when the prior account explicitly logged out", () => {
    const storage = memoryStorage();
    markExplicitLogout(storage);

    expect(consumeExplicitLogout(storage)).toBe(true);
    expect(consumeExplicitLogout(storage)).toBe(false);
  });

  it("lands the next account on its own fallback after logout", () => {
    expect(
      postLoginPath({
        requestedPath: "/admin",
        fallback: "/visits",
        afterExplicitLogout: true,
      }),
    ).toBe("/visits");
  });

  it.each([
    "https://evil.example/steal",
    "//evil.example/steal",
    "javascript:alert(1)",
    "admin",
    "/\\evil.example/steal",
    "/login?next=/admin",
  ])("rejects external or malformed return target %s", (target) => {
    expect(safeReturnPath(target)).toBeNull();
  });
});

describe("change password routing", () => {
  it("carries a safe return route through the change password screen", () => {
    expect(changePasswordPath("/patients?tab=today")).toBe(
      "/change-password?next=%2Fpatients%3Ftab%3Dtoday",
    );
  });

  it("drops unsafe or looping return routes", () => {
    expect(changePasswordPath("https://evil.example")).toBe("/change-password");
    expect(changePasswordPath("/change-password")).toBe("/change-password");
    expect(changePasswordPath(null)).toBe("/change-password");
    expect(safeReturnPath("/change-password?next=%2Fbilling")).toBeNull();
  });
});
