// themeStore.ts — global dark/light flag. The source of truth is the .dark
// class on <html>; this store mirrors it for React (see useThemeSync).

import { create } from "zustand";

interface ThemeState {
  isDark: boolean;
  initTheme: () => void;
  toggleTheme: () => void;
}

export const useThemeStore = create<ThemeState>()((set) => ({
  isDark: false,

  initTheme: () => {
    set({ isDark: document.documentElement.classList.contains("dark") });
  },

  toggleTheme: () => set((state) => ({ isDark: !state.isDark })),
}));