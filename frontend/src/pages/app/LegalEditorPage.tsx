import { useEffect, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { useActiveMatter } from "@/context/ActiveMatterContext";
import { DocumentDashboard } from "@/components/editor/DocumentDashboard";
import { LegalDocumentEditor } from "@/components/editor/LegalDocumentEditor";

export default function LegalEditorPage({ initialView = "recent" }: { initialView?: "recent" | "all" }) {
  const { caseId: routeCaseId, documentId } = useParams<{ caseId?: string; documentId?: string }>();
  const navigate = useNavigate();
  const location = useLocation();
  const { cases, setActiveMatter } = useActiveMatter();
  const [dashboardMode, setDashboardMode] = useState<"recent" | "all">(initialView);

  const initialDraft = typeof location.state?.draft === "string" ? location.state.draft : undefined;

  useEffect(() => {
    setDashboardMode(initialView);
  }, [initialView]);

  useEffect(() => {
    if (routeCaseId) {
      setActiveMatter(routeCaseId);
    }
  }, [routeCaseId, setActiveMatter]);

  const openDocument = (docId: string) => {
    if (routeCaseId) {
      navigate(`/cases/${encodeURIComponent(routeCaseId)}/editor/${encodeURIComponent(docId)}`);
    } else {
      navigate(`/drafting/doc/${encodeURIComponent(docId)}`);
    }
  };

  const backToDashboard = () => {
    if (routeCaseId) {
      navigate(`/cases/${encodeURIComponent(routeCaseId)}/editor`);
    } else {
      navigate("/drafting");
    }
  };

  const handleModeChange = (nextMode: "recent" | "all") => {
    setDashboardMode(nextMode);
    if (!routeCaseId) {
      navigate(nextMode === "all" ? "/drafting/all" : "/drafting");
    }
  };

  if (documentId) {
    return (
      <LegalDocumentEditor
        documentId={documentId}
        cases={cases}
        onBackToDashboard={backToDashboard}
        onOpenDocument={openDocument}
      />
    );
  }

  return (
    <div className="min-h-[calc(100dvh-4rem)] bg-ivory">
      <DocumentDashboard
        mode={dashboardMode}
        caseId={routeCaseId}
        cases={cases}
        initialDraftText={initialDraft}
        onModeChange={handleModeChange}
        onOpenDocument={openDocument}
      />
    </div>
  );
}
