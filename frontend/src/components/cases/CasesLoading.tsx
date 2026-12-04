import { LegalObjectLoader } from "@/components/ui/LegalObjectLoader";

/** Cases loading state with no placeholder records or fabricated metadata. */
export function CasesLoading() {
  return (
    <LegalObjectLoader label="Loading cases" />
  );
}
