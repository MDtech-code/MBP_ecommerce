// types.ts — the user entity's data contract.
// 1:1 mirror of apps/accounts/serializers.py. snake_case on purpose:
// it's the backend's wire shape, not a JS style mistake.

// Values from apps/common/choices/role.py (Role.CUSTOMER / Role.ADMIN).
export type UserRole = "CU" | "AD";

export interface UserProfile {
  phone: string | null;
  date_of_birth: string | null;
  gender: string | null;
  gender_display: string;
  avatar: string | null;
  created_at: string;
  updated_at: string;
}

export interface UserAddress {
  id: number;
  label: string;
  label_display: string;
  address_line1: string;
  address_line2: string | null;
  phone: string;
  city: string;
  province: string;
  province_display: string;
  postal_code: string;
  country: string;
  is_default: boolean;
  full_address: string;
  created_at: string;
  updated_at: string;
}

export interface AuthUser {
  id: number;
  email: string;
  full_name: string;
  short_name: string;
  role: UserRole;
  role_display: string;
  is_verified: boolean;
  date_joined: string;
  profile: UserProfile | null;
  addresses: UserAddress[];
  default_address: UserAddress | null;
}

// Payload the login endpoint returns and login() consumes.
export interface LoginPayload {
  access: string;
  user: AuthUser;
}

export interface AuthState {
  user: AuthUser | null;
  isAuthenticated: boolean;
  isBootstrapping: boolean;
}

export interface AuthActions {
  login: (data: LoginPayload) => void;
  setUser: (user: AuthUser) => void;
  setBootstrapping: (value: boolean) => void;
  logout: () => void;
}

export type AuthSlice = AuthState & AuthActions;

// Mutator tuple — must mirror the middleware nesting in authStore.ts.
export type AuthStoreMiddleware = [
  ["zustand/devtools", never],
  ["zustand/subscribeWithSelector", never],
  ["zustand/immer", never],
];