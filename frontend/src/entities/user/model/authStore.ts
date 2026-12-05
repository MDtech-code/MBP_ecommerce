// authStore.ts — assembles the UserStore: auth slice + middleware stack
// (devtools → subscribeWithSelector → immer).

import { create } from "zustand";
import { devtools, subscribeWithSelector } from "zustand/middleware";
import { immer } from "zustand/middleware/immer";
import { createAuthSlice } from "./slices/authSlice";
import type { AuthSlice } from "./slices/authSlice";

// Curried create<T>()(): the extra () pins the store type — middleware
// breaks inference, and without it zustand's types degrade to never.
export const useAuthStore = create<AuthSlice>()(
  devtools(
    subscribeWithSelector(
      immer((...args) => ({
        ...createAuthSlice(...args),
      })),
    ),
    { name: "UserStore" },
  ),
);