import { useEffect, useRef, useState } from "react";
import { documentsApi } from "@/api/documents";
import { documentUploadAvailable, describeError, type UserFacingError } from "@/api/client";
import type { CaseDocument } from "@/api/types";
import { useResource } from "@/hooks/useResource";
import { SectionTitle } from "@/components/layout/PageHeader";
import { useCase } from "@/components/layout/CaseWorkspaceLayout";
import { EmptyState, ResourceBoundary } from "@/components/ui/States";
import { LegalObjectLoader } from "@/components/ui/LegalObjectLoader";
import { DocumentUploadPanel } from "@/components/documents/DocumentUploadPanel";
import { CaseDocumentList } from "@/components/documents/CaseDocumentList";

const PROCESSING_POLL_MS = 10_000;

export default function CaseDocumentsPage() {
  const detail = useCase();
  const uploadInFlight = useRef(false);
  const autoProcessedIds = useRef(new Set<string>());
  const [pollProcessing, setPollProcessing] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<UserFacingError | null>(null);
  const [uploaded, setUploaded] = useState<CaseDocument | null>(null);

  const documents = useResource(
    (signal) => documentsApi.list(detail.id, signal),
    [detail.id],
    {
      subject: "documents for this case",
      pollMs: pollProcessing ? PROCESSING_POLL_MS : null,
    }
  );

  useEffect(() => {
    if (!documents.data) return;
    setPollProcessing(documents.data.some((document) => document.status === "queued" || document.status === "processing"));
  }, [documents.data]);

  useEffect(() => {
    if (!documents.data || !documentUploadAvailable) return;
    const queuedDocs = documents.data.filter(
      (document) => document.status === "queued" && !autoProcessedIds.current.has(document.id)
    );
    if (queuedDocs.length === 0) return;

    for (const queuedDoc of queuedDocs) {
      autoProcessedIds.current.add(queuedDoc.id);
      void documentsApi
        .process(detail.id, queuedDoc.id)
        .then((processedDoc) => {
          documents.setData((current) =>
            (current ?? []).map((item) => (item.id === processedDoc.id ? processedDoc : item))
          );
        })
        .catch(() => {
          documents.reload();
        });
    }
  }, [detail.id, documents.data, documents.reload, documents.setData]);

  const upload = async (file: File) => {
    if (uploadInFlight.current || !documentUploadAvailable) return false;
    uploadInFlight.current = true;
    setUploading(true);
    setUploadError(null);
    setUploaded(null);
    try {
      const created = await documentsApi.upload(detail.id, file);
      autoProcessedIds.current.add(created.id);
      setUploaded(created);
      documents.setData((current) => {
        const existing = current ?? [];
        return [created, ...existing.filter((document) => document.id !== created.id)];
      });
      setPollProcessing(true);

      // Immediately kick off bilingual EN/HI extraction, Legal NER, classification tags,
      // precedent code extraction, and real-time AI document analysis.
      void documentsApi
        .process(detail.id, created.id)
        .then((processedDoc) => {
          setUploaded(processedDoc);
          documents.setData((current) => {
            const existing = current ?? [];
            return [processedDoc, ...existing.filter((document) => document.id !== processedDoc.id)];
          });
          setPollProcessing(
            processedDoc.status === "queued" || processedDoc.status === "processing"
          );
        })
        .catch((error) => {
          setUploadError(describeError(error, "document processing"));
          documents.reload();
        });
      return true;
    } catch (error) {
      setUploadError(describeError(error, "the document upload"));
      return false;
    } finally {
      uploadInFlight.current = false;
      setUploading(false);
    }
  };

  return (
    <div className="space-y-10">
      <section aria-labelledby="case-documents-title">
        <SectionTitle
          title={<span id="case-documents-title">Documents</span>}
          description="Upload and review documents belonging to this case. Processing states are reported by the document service."
          action={
            documentUploadAvailable && !uploading ? (
              <button
                type="button"
                className="btn-primary min-h-[40px] !px-4 !py-2.5 !text-[12px]"
                onClick={() => document.getElementById("case-document-file")?.click()}
              >
                Upload document
              </button>
            ) : null
          }
        />
        <div className="mt-5">
          <DocumentUploadPanel
            connected={documentUploadAvailable}
            uploading={uploading}
            error={uploadError}
            uploaded={uploaded}
            onUpload={upload}
            onSelectionChange={() => {
              setUploadError(null);
              setUploaded(null);
            }}
          />
        </div>
      </section>

      <section aria-labelledby="case-document-list">
        <SectionTitle
          title={<span id="case-document-list">Case documents</span>}
          description="Only documents returned for this case are listed here."
          action={
            documents.data && documents.data.length > 0 ? (
              <span className="text-[12px] text-muted">
                {documents.data.length} {documents.data.length === 1 ? "document" : "documents"}
              </span>
            ) : null
          }
        />

        <div className="mt-3">
          <ResourceBoundary
            resource={documents}
            loadingLabel="Loading documents"
            loading={
              <LegalObjectLoader
                compact
                label="Loading documents"
                detail="Retrieving the documents available for this case."
              />
            }
            isEmpty={(items) => items.length === 0}
            empty={
              <EmptyState
                className="mt-4"
                title="No documents yet"
                description="Upload a legal document to begin processing this case."
                action={
                  documentUploadAvailable ? (
                    <button
                      type="button"
                      className="btn-primary min-h-[40px] !px-4 !py-2.5 !text-[12px]"
                      onClick={() => document.getElementById("case-document-file")?.click()}
                    >
                      Upload document
                    </button>
                  ) : undefined
                }
              />
            }
          >
            {(items) => <CaseDocumentList caseId={detail.id} documents={items} />}
          </ResourceBoundary>
        </div>
      </section>
    </div>
  );
}