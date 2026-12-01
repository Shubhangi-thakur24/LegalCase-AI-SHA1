import { useEffect, useState } from "react";
import { useLocation, useParams, useNavigate, Link } from "react-router-dom";
import { ArrowLeft, FolderOpen, PenTool } from "lucide-react";
import { useActiveMatter } from "@/context/ActiveMatterContext";
import { useLanguage } from "@/services/preferences";
import { tokenStorage } from "@/services/tokenStorage";
import { LegalEditorWorkspace } from "@/components/editor/LegalEditorWorkspace";

export default function LegalEditorPage() {
  const { caseId: routeCaseId } = useParams<{ caseId?: string }>();
  const navigate = useNavigate();
  const location = useLocation();
  const { activeCaseId, activeCase, cases, loadingCases, setActiveMatter } = useActiveMatter();
  const [language] = useLanguage();
  const [selectedCaseId, setSelectedCaseId] = useState(routeCaseId || activeCaseId || "");
  const token = tokenStorage.get() || "";
  const initialDraft = typeof location.state?.draft === "string" ? location.state.draft : "";

  useEffect(() => {
    if (routeCaseId) {
      setSelectedCaseId(routeCaseId);
      setActiveMatter(routeCaseId);
    } else {
      setSelectedCaseId(activeCaseId || "");
    }
  }, [routeCaseId, activeCaseId, setActiveMatter]);

  const handleCaseChange = (newCaseId: string) => {
    setSelectedCaseId(newCaseId);
    setActiveMatter(newCaseId || null);
    if (routeCaseId && newCaseId !== routeCaseId) {
      navigate(newCaseId ? `/cases/${newCaseId}/editor` : "/drafting");
    }
  };

  const selectedCase = cases.find((item) => item.id === selectedCaseId);
  const effectiveCaseTitle = selectedCase?.title || activeCase?.title || (routeCaseId ? `Case #${routeCaseId.slice(0, 8)}` : "");

  return (
    <div className="flex h-full min-h-[calc(100vh-4rem)] flex-col bg-paper">
      {/* Top matter selection bar when standalone / outside case layout */}
      {!routeCaseId && (
        <header className="flex flex-wrap items-center justify-between gap-4 border-b border-line bg-ivory px-6 py-3">
          <div className="flex items-center gap-3">
            <Link
              to="/cases"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-muted hover:text-ink"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Cases
            </Link>
            <span className="text-line">|</span>
            <div className="flex items-center gap-2">
              <PenTool className="h-4 w-4 text-brass" />
              <h1 className="font-serif text-lg font-semibold text-ink">
                Drafting Studio & Legal Editor
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <label
              htmlFor="editor-case-select"
              className="flex items-center gap-1.5 text-xs font-medium text-muted"
            >
              <FolderOpen className="h-3.5 w-3.5" />
              Active Case:
            </label>
            <select
              id="editor-case-select"
              value={selectedCaseId}
              onChange={(e) => handleCaseChange(e.target.value)}
              disabled={loadingCases}
              className="rounded border border-line bg-paper px-3 py-1.5 text-xs font-medium text-ink outline-none transition focus:border-brass focus:ring-1 focus:ring-brass"
            >
              <option value="">Select a matter</option>
              {cases.map((c) => <option key={c.id} value={c.id}>{c.title}</option>)}
            </select>
          </div>
        </header>
      )}

      <main className="flex-1">
        {selectedCaseId ? (
          <LegalEditorWorkspace
            caseId={selectedCaseId}
            caseTitle={effectiveCaseTitle}
            authToken={token}
            initialDraft={initialDraft}
            language={language}
          />
        ) : (
          <div className="mx-auto max-w-xl px-6 py-16 text-center">
            <h2 className="font-serif text-xl font-semibold text-ink">Select an active matter to draft</h2>
            <p className="mt-2 text-sm text-muted">
              Choose a case from the selector or set one as active in the top bar. Drafts are grounded in the selected case.
            </p>
          </div>
        )}
      </main>
    </div>
  );
}
