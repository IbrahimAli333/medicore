import { create } from "zustand";

import { setActiveHospitalId } from "@/lib/api/client";
import { useAuthStore } from "@/store/auth-store";
import { type Hospital } from "@/types/hospital";

export function hasActiveHospitalMembership(hospital: Hospital): boolean {
  return hospital.isActive && hospital.membershipIsActive;
}

interface HospitalState {
  current: Hospital | null;
  available: Hospital[];
  setCurrent: (hospital: Hospital | null) => void;
  setAvailable: (hospitals: Hospital[]) => void;
  clear: () => void;
}

/**
 * Active-tenant store. Wired into `apiClient` so every request carries an
 * `X-Hospital-Id` header.
 */
export const useHospitalStore = create<HospitalState>((set) => ({
  current: null,
  available: [],
  setCurrent: (current) => {
    const next = current && hasActiveHospitalMembership(current) ? current : null;
    set({ current: next });
    setActiveHospitalId(next?.id ?? null);
    useAuthStore.getState().setScopedRole(next?.role ?? null);
  },
  setAvailable: (available) => set({ available }),
  clear: () => {
    set({ current: null, available: [] });
    setActiveHospitalId(null);
    useAuthStore.getState().setScopedRole(null);
  },
}));
