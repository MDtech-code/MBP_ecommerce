// useThemeSync.ts — keeps <html>.dark and localStorage in step with the store.

import { useEffect } from "react";
import { useThemeStore } from "./themeStore";

export function useThemeSync(): void {
  const isDark = useThemeStore((state) => state.isDark);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", isDark);
    localStorage.setItem("mbp_theme", isDark ? "dark" : "light");
  }, [isDark]);
}