import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { describeError, request } from "@/api/client";
import { LoadingState } from "@/components/ui/States";

export default function LegalDocumentReaderPage() {
  const { sourceId, documentId } = useParams();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [doc, setDoc] = useState<any>(null);
  const [content, setContent] = useState<any>(null);

  useEffect(() => {
    if (!sourceId || !documentId) {
      setLoading(false);
      setError("Missing document or source reference.");
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);
    (async () => {
      try {
        const d: any = await request(`/legal-sources/${sourceId}/document?document_id=${encodeURIComponent(documentId)}`);
        if (active) setDoc(d);
        try {
          const c: any = await request(`/legal-sources/${sourceId}/content?document_id=${encodeURIComponent(documentId)}`);
          if (active) setContent(c);
        } catch (e: any) {
          if (active) setContent(null);
        }
      } catch (e: any) {
        if (active) setError(describeError(e, "document").detail);
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => { active = false; };
  }, [sourceId, documentId]);

  if (loading) return <LoadingState label="Loading document" />;
  if (error) return <div className="p-6 text-danger">{error}</div>;
  if (!doc) return <div className="p-6 text-muted">Document unavailable.</div>;

  return (
    <div className="p-6 max-w-4xl mx-auto">
      <h1 className="text-2xl font-semibold mb-2">{doc.document?.title || "Document"}</h1>
      <p className="text-sm text-gray-600 mb-4">{doc.document?.sourceId} · {doc.document?.court} · {doc.document?.documentType}</p>
      {content?.content?.text ? (
        <div className="space-y-4">
          <pre className="whitespace-pre-wrap text-sm border rounded p-4 bg-gray-50">{content.content.text}</pre>
          {doc.officialSearchUrl && (
            <p className="text-xs text-gray-500">
              Official Court Reference (for verification only):{" "}
              <a href={doc.officialSearchUrl} target="_blank" rel="noopener noreferrer" className="text-blue-600 underline">
                {doc.officialSearchUrl} ↗
              </a>
            </p>
          )}
        </div>
      ) : (
        <div className="space-y-3">
          {doc.document?.excerpt && (
            <div className="whitespace-pre-wrap text-sm border rounded p-4 bg-gray-50">{doc.document.excerpt}</div>
          )}
          <p className="text-xs text-gray-600">
            Full verbatim text is not yet cached for this entry.{" "}
            {doc.officialSearchUrl && (
              <a href={doc.officialSearchUrl} target="_blank" rel="noopener noreferrer" className="text-blue-600 underline">
                Official Court Reference ↗
              </a>
            )}
          </p>
        </div>
      )}
    </div>
  );
}
