import { ButtonLink } from "@/components/ui/Button";
import { ErrorState } from "@/components/ui/States";
import type { UserFacingError } from "@/api/client";

/** Safe in-shell authorization state; it never renders protected resource data. */
export function AccessRestrictedState({
  resource = "this information",
  backTo = "/cases",
  backLabel = "Back to cases",
}: {
  resource?: string;
  backTo?: string;
  backLabel?: string;
}) {
  const error: UserFacingError = {
    kind: "forbidden",
    title: "Access restricted",
    detail: `You do not have permission to access ${resource}.`,
    retryable: false,
    fieldErrors: {},
  };
  return (
    <ErrorState
      error={error}
      extra={
        <ButtonLink to={backTo} size="sm" variant="secondary">
          {backLabel}
        </ButtonLink>
      }
    />
  );
}