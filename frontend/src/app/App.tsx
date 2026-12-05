// App.tsx — app shell. While auth bootstrap runs, the branded LoadingScreen
// covers the screen; then the router takes over.

import { useEffect } from "react"
import { RouterProvider } from "react-router-dom"
import { router  } from "./providers/router"
import { useBootstrapAuth } from "./providers/useBootstrapAuth"
import { useAuthStore } from "@entities/user"
import {ensureCsrfToken} from "@shared/api"
import {useThemeStore} from "@shared/lib"
import {useThemeSync} from "@shared/lib"
import { LoadingScreen } from "@shared/ui"

function AppContent() {
  useEffect(() => {
    ensureCsrfToken();
    useThemeStore.getState().initTheme();
  }, []);

  useBootstrapAuth()
  useThemeSync();
  const isBootstrapping = useAuthStore((state) => state.isBootstrapping)
    if (isBootstrapping) {
    return <LoadingScreen />
  }

  return <RouterProvider router={router} />
}

export default function App() {
  return <AppContent />
}