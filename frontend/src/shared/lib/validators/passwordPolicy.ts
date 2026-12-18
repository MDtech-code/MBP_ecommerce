// passwordPolicy.ts — the one frontend copy of the password length rule.
// Mirrors backend settings.PASSWORD_MIN_LENGTH (config/settings.py). Change
// both together until the server publishes the policy.
export const PASSWORD_MIN_LENGTH = 8;