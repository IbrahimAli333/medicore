import { create } from "zustand";

import { setActiveHospitalId } from "@/lib/api/client";
import { type SessionUser } from "@/lib/api/auth";
import { type Role } from "@/lib/constants/roles";

interface AuthState {
  user: SessionUser | null;
  setUser: (user: SessionUser | null) => void;
  setScopedRole: (role: Role | null) => void;
  clear: () => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  setUser: (user) =>
    set({
      user: user ? { ...user, role: user.role ?? null, globalRole: user.globalRole } : null,
    }),
  setScopedRole: (role) =>
    set((state) => {
      if (!state.user) return {};
      return {
        user: {
          ...state.user,
          role,
        },
      };
    }),
  clear: () => {
    setActiveHospitalId(null);
    set({ user: null });
  },
}));
