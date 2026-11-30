import type { AuthUser } from "@/types/auth";

type CurrentUserIdentity = Pick<AuthUser, "id" | "fullName" | "email">;

export interface KnownCaseOwner {
  id: string;
  isCurrentUser: boolean;
  fullName?: string;
  email?: string;
}

export interface CurrentCaseAccess {
  id: string;
  fullName: string;
  email: string;
  isCaseOwner: boolean;
  accessBasis: "case_owner" | "case_page_access";
  assignedRole: null;
}

export interface KnownCaseAccess {
  caseOwner: KnownCaseOwner | null;
  currentUser: CurrentCaseAccess | null;
}

export function getKnownCaseAccess(
  ownerId: string | undefined,
  user: CurrentUserIdentity | null
): KnownCaseAccess {
  const currentUserIsOwner = Boolean(ownerId && user && ownerId === user.id);

  return {
    caseOwner: ownerId
      ? {
          id: ownerId,
          isCurrentUser: currentUserIsOwner,
          ...(currentUserIsOwner && user ? { fullName: user.fullName, email: user.email } : {}),
        }
      : null,
    currentUser: user
      ? {
          id: user.id,
          fullName: user.fullName,
          email: user.email,
          isCaseOwner: currentUserIsOwner,
          accessBasis: currentUserIsOwner ? "case_owner" : "case_page_access",
          assignedRole: null,
        }
      : null,
  };
}
