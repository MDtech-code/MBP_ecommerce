// GuestRoute.tsx — only unauthenticated users pass through; logged-in users
// are redirected home.

import { Navigate, Outlet } from "react-router-dom";
import { useAuthStore } from "@entities/user";

export default function GuestRoute() {
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  const isBootstrapping = useAuthStore((state) => state.isBootstrapping);
  // Wait for bootstrap — same as ProtectedRoute. Without this, GuestRoute
  // makes redirect decisions before the session is restored.
  if (isBootstrapping) return null;

  if (isAuthenticated) {
    return <Navigate to="/" replace />;
  }

  return <Outlet />;
}