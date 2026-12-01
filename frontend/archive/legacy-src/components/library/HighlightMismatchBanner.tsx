import { useEffect, useState } from "react";
import { AlertTriangle, RefreshCw, X, CheckCircle, AlertCircle } from "lucide-react";
import { syncQueue } from "@/services/syncQueue";
import { libraryApi } from "@/api/library";

interface MismatchedHighlight {
  id: string;
  docId: string;
  text: string;
  suggestedAnchor?: any;
  error?: string;
}

export function HighlightMismatchBanner({ highlights }: { highlights: any[] }) {
  const [mismatched, setMismatched] = useState<MismatchedHighlight[]>([]);
  const [verifying, setVerifying] = useState<Set<string>>(new Set());

  // Verify highlights on mount and periodically
  useEffect(() => {
    const verifyAll = async () => {
      for (const hl of highlights) {
        if (!hl.anchor) continue;
        setVerifying(prev => new Set(prev).add(hl.id));
        try {
          const res = await libraryApi.post(`/api/v1/library/highlights/${hl.id}/verify`, {});
          if (!res.match) {
            setMismatched(prev => [...prev, { 
              id: hl.id, 
              docId: hl.docId, 
              text: hl.text,
              suggestedAnchor: res.suggested_anchor,
              error: res.error 
            }]);
          }
        } catch (e) {
          console.warn("Failed to verify highlight:", hl.id, e);
        } finally {
          setVerifying(prev => { const n = new Set(prev); n.delete(hl.id); return n; });
        }
      }
    };
    
    if (highlights.some(h => h.anchor)) {
      verifyAll();
    }
    
    // Periodic verification every 5 minutes
    const interval = setInterval(verifyAll, 5 * 60 * 1000);
    return () => clearInterval(interval);
  }, [highlights]);

  const handleReanchor = async (mismatch: MismatchedHighlight) => {
    if (!mismatch.suggestedAnchor) return;
    try {
      await libraryApi.put(`/api/v1/library/highlights/${mismatch.id}`, {
        anchor: mismatch.suggestedAnchor,
      });
      setMismatched(prev => prev.filter(m => m.id !== mismatch.id));
      // Also update localStorage
      const key = "legalcase_all_highlights";
      const raw = localStorage.getItem(key);
      if (raw) {
        const all = JSON.parse(raw);
        const idx = all.findIndex((h: any) => h.id === mismatch.id);
        if (idx !== -1) {
          all[idx].anchor = mismatch.suggestedAnchor;
          localStorage.setItem(key, JSON.stringify(all));
        }
      }
    } catch (e) {
      console.error("Failed to re-anchor:", e);
    }
  };

  const handleDismiss = (id: string) => {
    setMismatched(prev => prev.filter(m => m.id !== id));
  };

  if (mismatched.length === 0 && verifying.size === 0) return null;

  return (
    <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 w-96 max-w-full">
      {mismatched.map(m => (
        <div key={m.id} className="bg-amber-50 border border-amber-200 rounded-lg p-3 shadow-lg animate-in slide-in-from-right duration-300">
          <div className="flex items-start gap-2">
            <AlertTriangle className="h-5 w-5 text-amber-600 shrink-0 mt-0.5" />
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium text-amber-800">
                Highlight anchor mismatch detected
              </p>
              <p className="text-xs text-amber-700 mt-1 truncate">
                "{m.text.slice(0, 80)}{m.text.length > 80 ? "..." : ""}"
              </p>
              {m.error && (
                <p className="text-xs text-amber-600 mt-1">{m.error}</p>
              )}
              <div className="flex items-center gap-2 mt-2">
                {m.suggestedAnchor && (
                  <button
                    onClick={() => handleReanchor(m)}
                    disabled={verifying.has(m.id)}
                    className="flex items-center gap-1 text-xs px-2 py-1 bg-amber-600 text-white rounded hover:bg-amber-700 transition-colors"
                  >
                    <RefreshCw className={`h-3 w-3 ${verifying.has(m.id) ? "animate-spin" : ""}`} />
                    Re-anchor
                  </button>
                )}
                <button
                  onClick={() => handleDismiss(m.id)}
                  className="text-xs text-amber-500 hover:text-amber-700"
                >
                  Dismiss
                </button>
              </div>
            </div>
          </div>
        </div>
      ))}
      {verifying.size > 0 && mismatched.length === 0 && (
        <div className="fixed bottom-4 right-4 z-50 bg-blue-50 border border-blue-200 rounded-lg p-3 shadow-lg animate-in slide-in-from-right duration-300">
          <div className="flex items-center gap-2 text-sm text-blue-800">
            <RefreshCw className="h-4 w-4 animate-spin" />
            Verifying {verifying.size} highlight anchor{verifying.size > 1 ? "s" : ""}...
          </div>
        </div>
      )}
    </div>
  );
}
