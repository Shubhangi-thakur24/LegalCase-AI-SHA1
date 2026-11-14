import { LegalObjectLoader } from "@/components/ui/LegalObjectLoader";

/** Cases loading state with no placeholder records or fabricated metadata. */
export function CasesLoading() {
  return (
    <div className="border-y border-line bg-paper/45 px-5 sm:px-8">
      <LegalObjectLoader
        label="Loading your cases"
        detail="Retrieving the current matters available to your account."
      />
    </div>
  );
}