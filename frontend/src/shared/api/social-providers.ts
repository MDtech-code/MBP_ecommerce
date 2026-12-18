// social-providers.ts — social login provider vocabulary, mirrored 1:1 with
// backend/apps/accounts/choices/social_provider.py.
// Sync rule: change the backend enum, the backend auth strategy, and this file
// in the same commit. The backend refuses to start if they disagree.

export const SocialProvider = {
  GOOGLE: "google",
  FACEBOOK: "facebook",
} as const;

export type SocialProvider = (typeof SocialProvider)[keyof typeof SocialProvider];