import "server-only";

import { cookies } from "next/headers";

import { type Role } from "@/lib/constants/roles";

export interface ServerSession {
  userId: string;
  name: string;
  email: string;
  role: Role;
}

interface UserDto {
  id: string;
  email: string;
  full_name: string;
  role: Role;
}

function apiMeUrl(): string {
  const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
  return `${apiUrl.replace(/\/+$/, "")}/api/v1/auth/me`;
}

export async function getServerSession(): Promise<ServerSession | null> {
  const cookieStore = await cookies();
  const cookieHeader = cookieStore
    .getAll()
    .map((cookie) => `${cookie.name}=${encodeURIComponent(cookie.value)}`)
    .join("; ");

  if (!cookieHeader) return null;

  try {
    const response = await fetch(apiMeUrl(), {
      headers: { Cookie: cookieHeader },
      cache: "no-store",
    });

    if (!response.ok) return null;
    const user = (await response.json()) as UserDto;
    return {
      userId: user.id,
      name: user.full_name,
      email: user.email,
      role: user.role,
    };
  } catch {
    return null;
  }
}
