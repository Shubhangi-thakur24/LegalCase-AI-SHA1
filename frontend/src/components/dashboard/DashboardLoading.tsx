import { LegalObjectLoader } from "@/components/ui/LegalObjectLoader";

/** Loading composition mirrors the final dashboard without displaying fake records. */
export function DashboardLoading() {
  return (
    <LegalObjectLoader label="Loading dashboard" />
  );
}
