import { routes } from "@/config/routes";

const EXPLICIT_LOGOUT_KEY = "hms_explicit_logout";

export function safeReturnPath(value: string | null | undefined): string | null {
  if (
    !value ||
    !value.startsWith("/") ||
    value.startsWith("//") ||
    value.includes("\\") ||
    /[\u0000-\u001f\u007f]/.test(value)
  ) return null;
  try {
    const parsed = new URL(value, "http://local.invalid");
    if (parsed.origin !== "http://local.invalid") return null;
    if (parsed.pathname === routes.login || parsed.pathname === routes.changePassword) return null;
    return `${parsed.pathname}${parsed.search}${parsed.hash}`;
  } catch {
    return null;
  }
}

export function markExplicitLogout(storage: Pick<Storage, "setItem">): void {
  storage.setItem(EXPLICIT_LOGOUT_KEY, "1");
}

export function consumeExplicitLogout(
  storage: Pick<Storage, "getItem" | "removeItem">,
): boolean {
  const marked = storage.getItem(EXPLICIT_LOGOUT_KEY) === "1";
  storage.removeItem(EXPLICIT_LOGOUT_KEY);
  return marked;
}

export function postLoginPath({
  requestedPath,
  fallback,
  afterExplicitLogout,
}: {
  requestedPath: string | null | undefined;
  fallback: string;
  afterExplicitLogout: boolean;
}): string {
  if (afterExplicitLogout) return fallback;
  return safeReturnPath(requestedPath) ?? fallback;
}

export function changePasswordPath(requestedPath: string | null | undefined): string {
  const next = safeReturnPath(requestedPath);
  return next ? `${routes.changePassword}?next=${encodeURIComponent(next)}` : routes.changePassword;
}
