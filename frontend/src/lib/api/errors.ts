import { type ApiError } from "@/types/common";

export function getApiErrorMessage(error: unknown): string {
  const apiError = error as Partial<ApiError>;
  if (apiError?.message) return apiError.message;
  if (error instanceof Error) return error.message;
  return "Something went wrong. Please try again.";
}

export function getApiErrorDetails(error: unknown): string | undefined {
  const details = (error as Partial<ApiError>)?.details;
  if (!details) return undefined;
  if (Array.isArray(details)) return details.join("\n");
  return Object.entries(details)
    .map(([field, messages]) => `${field}: ${messages.join(", ")}`)
    .join("\n");
}
