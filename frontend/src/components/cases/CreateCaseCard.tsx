import { Link } from "react-router-dom";
import { ArrowRight, Plus } from "lucide-react";

export function CreateCaseCard() {
  return (
    <Link
      to="/cases/new"
      aria-label="Open the new case creation form"
      className="group flex items-center gap-4 border border-line bg-paper p-5 shadow-paper transition-colors hover:border-brass/70 hover:bg-ivory sm:p-6"
    >
      <span className="grid h-11 w-11 shrink-0 place-items-center border border-brass/40 bg-ivory text-walnut">
        <Plus className="h-5 w-5" aria-hidden />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block font-serif text-xl font-semibold text-ink">Create a new case</span>
        <span className="mt-1 block text-sm leading-relaxed text-muted">Open the case setup form to add a title, court details, and parties.</span>
      </span>
      <ArrowRight className="h-5 w-5 shrink-0 text-muted transition-transform group-hover:translate-x-1 group-hover:text-walnut" aria-hidden />
    </Link>
  );
}
