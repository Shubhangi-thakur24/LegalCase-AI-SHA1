import type { AuthUser } from "@/types/auth";

export function authDestination(user: AuthUser, fallback = "/dashboard"): string {
  if (user.isNewUser) return "/auth/continue";
  return !user.platformGoal || !user.professionalRole || !user.roleDetail ? "/onboarding" : fallback;
}
