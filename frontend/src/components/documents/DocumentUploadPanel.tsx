import { useRef, useState, type ChangeEvent, type DragEvent } from "react";
import { motion } from "framer-motion";
import { FileText, Upload, X } from "lucide-react";
import type { CaseDocument } from "@/api/types";
import type { UserFacingError } from "@/api/client";
import { formatBytes } from "@/utils/format";
import { cn } from "@/utils/cn";
import { ProcessingStatus } from "@/components/legal/Badges";
import { Button } from "@/components/ui/Button";
import { ErrorState, InlineNotice, AnimatedWorkingIcon } from "@/components/ui/States";
import { CaseCameraCapture } from "@/components/documents/CaseCameraCapture";

interface DocumentUploadPanelProps {
  connected: boolean;
  uploading: boolean;
  error: UserFacingError | null;
  uploaded: CaseDocument | null;
  onUpload: (file: File) => Promise<boolean>;
  onSelectionChange: () => void;
}

/** Single-file selection mirrors the backend's one-file multipart endpoint. */
export function DocumentUploadPanel({ connected, uploading, error, uploaded, onUpload, onSelectionChange }: DocumentUploadPanelProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [selected, setSelected] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [validation, setValidation] = useState<string | null>(null);

  const selectFile = (file: File | undefined) => {
    setValidation(null);
    if (!file) return;
    onSelectionChange();
    if (!file.name.trim()) {
      setSelected(null);
      setValidation("Choose a file with a valid filename.");
      return;
    }
    if (file.size === 0) {
      setSelected(null);
      setValidation("This file is empty. Choose a document that contains data.");
      return;
    }
    setSelected(file);
  };

  const handleInput = (event: ChangeEvent<HTMLInputElement>) => selectFile(event.target.files?.[0]);

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragging(false);
    if (uploading || !connected) return;
    if (event.dataTransfer.files.length > 1) {
      setSelected(null);
      setValidation("Upload one document at a time.");
      return;
    }
    selectFile(event.dataTransfer.files[0]);
  };

  const clear = (notify = true) => {
    setSelected(null);
    setValidation(null);
    if (notify) onSelectionChange();
    if (inputRef.current) inputRef.current.value = "";
  };

  const submit = async () => {
    if (!selected || uploading || !connected) return;
    const succeeded = await onUpload(selected);
    if (succeeded) clear(false);
  };

  return (
    <section aria-labelledby="upload-document-heading">
      <div
        onDragOver={(event) => {
          event.preventDefault();
          if (!uploading && connected) setDragging(true);
        }}
        onDragLeave={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragging(false);
        }}
        onDrop={handleDrop}
        className={cn(
          "rounded-[4px] border border-dashed px-5 py-7 transition-colors sm:px-7",
          dragging ? "border-brass bg-paper" : "border-line bg-ivory/60",
          uploading && "opacity-75"
        )}
      >
        <div className="flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex min-w-0 items-start gap-4">
            <span className="grid h-11 w-11 shrink-0 place-items-center border border-line bg-paper text-walnut" aria-hidden>
              <Upload className="h-5 w-5" />
            </span>
            <div className="min-w-0">
              <h2 id="upload-document-heading" className="font-serif text-[1.25rem] font-medium text-ink">Upload document</h2>
              <p className="mt-1 max-w-xl text-[12.5px] leading-relaxed text-muted">
                Choose one file or drop it here. The document service validates the supported format and file size before ingestion.
              </p>
              <p className="mt-1 text-[11.5px] text-muted">Document language is detected during processing.</p>
            </div>
          </div>

          <input
            ref={inputRef}
            id="case-document-file"
            type="file"
            aria-label="Choose a document to upload"
            className="sr-only"
            disabled={uploading || !connected}
            onChange={handleInput}
          />
          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="secondary" size="sm" disabled={uploading || !connected} onClick={() => inputRef.current?.click()}>
              Choose file
            </Button>
          </div>
        </div>

        {connected && (
          <div className="mt-4 border-t border-line pt-4">
            <CaseCameraCapture
              disabled={uploading}
              onConfirm={(file) => selectFile(file)}
            />
          </div>
        )}

        {selected && (
          <div className="mt-5 flex flex-col gap-4 border-t border-line pt-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex min-w-0 items-start gap-3">
              <FileText className="mt-0.5 h-4 w-4 shrink-0 text-brass" aria-hidden />
              <div className="min-w-0">
                <p className="break-all text-[13.5px] font-semibold text-ink sm:break-words">{selected.name}</p>
                <p className="mt-0.5 text-[11.5px] text-muted">{formatBytes(selected.size)} · Waiting to upload</p>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button type="button" variant="ghost" size="sm" disabled={uploading} onClick={() => clear()} leadingIcon={<X className="h-3.5 w-3.5" aria-hidden />}>
                Remove
              </Button>
              <Button type="button" size="sm" loading={uploading} disabled={!connected} onClick={() => void submit()}>
                {uploading ? "Uploading…" : "Upload document"}
              </Button>
            </div>
          </div>
        )}

        {uploading && (
          <div className="mt-4 rounded border border-brass/40 bg-paper/90 p-4" role="status" aria-live="polite">
            <div className="flex items-center gap-3">
              <AnimatedWorkingIcon variant="upload" size="sm" />
              <div className="min-w-0 flex-1">
                <p className="font-serif text-[14px] font-semibold text-ink">
                  Uploading and ingesting document…
                </p>
                <p className="mt-0.5 text-[11.5px] text-muted">
                  Streaming file payload · Validating format · Queuing for OCR text extraction & indexing
                </p>
              </div>
            </div>
            <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-line" aria-hidden>
              <motion.div
                className="h-full bg-brass"
                animate={{ width: ["15%", "85%", "95%"] }}
                transition={{ duration: 3.5, ease: "easeInOut", repeat: Infinity }}
              />
            </div>
          </div>
        )}

        {validation && <p role="alert" className="field-error">{validation}</p>}
      </div>

      {!connected && (
        <InlineNotice tone="warning" className="mt-4">
          The document service is not connected, so uploads are unavailable.
        </InlineNotice>
      )}
      {uploaded && (
        <div className="mt-4 rounded border border-brass/40 bg-paper p-3.5">
          <div className="flex items-center gap-3">
            <AnimatedWorkingIcon
              variant={uploaded.status === "processing" ? "document" : "service"}
              size="xs"
            />
            <div className="min-w-0 flex-1 text-[12.5px] text-muted">
              <span className="font-medium text-ink">
                {uploaded.name} was accepted by the service.
              </span>{" "}
              {uploaded.status === "processing" ? (
                <span className="text-copper font-medium">
                  OCR extraction & semantic legal indexing actively in progress…
                </span>
              ) : (
                <span>Queued in processing pipeline.</span>
              )}
            </div>
            <ProcessingStatus status={uploaded.status} />
          </div>
        </div>
      )}
      {error && (
        <ErrorState
          error={error}
          compact
          className="mt-4"
          onRetry={selected && connected && !uploading ? () => void submit() : undefined}
        />
      )}
    </section>
  );
}