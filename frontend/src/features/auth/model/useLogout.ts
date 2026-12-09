// features/auth/model/useLogout.ts — logout is deliberately simple: the
// server call is fire-and-cleanup (store clears on BOTH outcomes inside
// useLogout mutation — never leave the user in auth limbo), then navigate.
import { useNavigate } from "react-router-dom";
import { useLogout } from "../api/useAuthMutations";

export function useLogoutForm() {
  const navigate = useNavigate();
  const { mutate: logout, isPending } = useLogout();

  const handleLogout = (): void => {
    // mutationFn takes no payload — undefined is the correct first arg.
    logout(undefined, {
      onSuccess: () => navigate("/login", { state: { message: "You have been logged out." } }),
      onError: () => navigate("/login"),
    });
  };

  return {
    isPending,
    handleLogout,
  };
}