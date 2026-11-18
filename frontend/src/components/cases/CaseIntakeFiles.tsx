import { useEffect, useMemo, useRef, useState } from "react";
import { FileUp, ImagePlus, MoveDown, MoveUp, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { AnimatedWorkingIcon } from "@/components/ui/States";
import { formatBytes } from "@/utils/format";
import { CaseCameraCapture } from "@/components/documents/CaseCameraCapture";

export type CaseIntakeFile = {
  file: File;
  kind: "document_upload" | "image_upload" | "camera_capture";
};

const MAX_FILES = 10;
const MAX_FILE_BYTES = 20 * 1024 * 1024;
const MAX_BATCH_BYTES = 50 * 1024 * 1024;
const ACCEPTED = new Set([".pdf", ".docx", ".txt", ".png", ".jpg", ".jpeg"]);

function extension(name: string) {
  return name.includes(".") ? `.${name.split(".").at(-1)?.toLowerCase()}` : "";
}

export function CaseIntakeFiles({
  items,
  files,
  onChange,
  onFilesChange,
  disabled = false,
}: {
  items?: CaseIntakeFile[];
  files?: CaseIntakeFile[];
  onChange?: (items: CaseIntakeFile[]) => void;
  onFilesChange?: (files: CaseIntakeFile[]) => void;
  disabled?: boolean;
}) {
  const activeItems = (items ?? files ?? []) as CaseIntakeFile[];
  const handleChange = onChange ?? onFilesChange ?? (() => {});
  const docsRef = useRef<HTMLInputElement>(null);
  const imagesRef = useRef<HTMLInputElement>(null);
  const fallbackCameraRef = useRef<HTMLInputElement>(null);
  const [validation, setValidation] = useState("");
  const previews = useMemo(
    () => activeItems.map(({ file }) => (file.type.startsWith("image/") ? URL.createObjectURL(file) : "")),
    [activeItems]
  );

  useEffect(() => () => previews.forEach((url) => url && URL.revokeObjectURL(url)), [previews]);
  const addFiles = (selectedFiles: FileList | File[], kind: CaseIntakeFile["kind"]) => {
    setValidation("");
    let next = [...activeItems];
    const errors: string[] = [];
    for (const file of Array.from(selectedFiles)) {
      const suffix = extension(file.name);
      if (!ACCEPTED.has(suffix)) { errors.push(`${file.name}: unsupported file type.`); continue; }
      if (!file.size || file.size > MAX_FILE_BYTES) { errors.push(`${file.name}: file must be between 1 byte and 20 MB.`); continue; }
      if (next.some((entry) => entry.file.name === file.name && entry.file.size === file.size && entry.file.lastModified === file.lastModified)) continue;
      const proposed = [...next, { file, kind }];
      if (proposed.length > MAX_FILES) { errors.push(`Choose no more than ${MAX_FILES} files.`); break; }
      if (proposed.reduce((total, entry) => total + entry.file.size, 0) > MAX_BATCH_BYTES) { errors.push("Combined files must not exceed 50 MB."); break; }
      next = proposed;
    }
    handleChange(next);
    if (errors.length) setValidation(errors.join(" "));
  };

  const move = (index: number, delta: number) => {
    const target = index + delta;
    if (target < 0 || target >= activeItems.length) return;
    const next = [...activeItems];
    [next[index], next[target]] = [next[target], next[index]];
    handleChange(next);
  };

  return (
    <section className="space-y-4" aria-labelledby="intake-files-title">
      <div>
        <h2 id="intake-files-title" className="font-serif text-[1.2rem] text-ink">Documents and images <span className="text-[12px] font-sans text-muted">(optional)</span></h2>
        <p className="mt-1 text-[12px] text-muted">PDF, DOCX, TXT, PNG, JPG, and JPEG · up to 10 files · 20 MB each · 50 MB combined.</p>
      </div>
      <div className="flex flex-wrap gap-2">
        <input ref={docsRef} type="file" multiple accept=".pdf,.docx,.txt,.png,.jpg,.jpeg,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain,image/png,image/jpeg" className="sr-only" disabled={disabled} onChange={(event) => { if (event.target.files) addFiles(event.target.files, "document_upload"); event.target.value = ""; }} />
        <input ref={imagesRef} type="file" multiple accept="image/png,image/jpeg,.png,.jpg,.jpeg" className="sr-only" disabled={disabled} onChange={(event) => { if (event.target.files) addFiles(event.target.files, "image_upload"); event.target.value = ""; }} />
        <input ref={fallbackCameraRef} type="file" accept="image/*" capture="environment" multiple className="sr-only" disabled={disabled} onChange={(event) => { if (event.target.files) addFiles(event.target.files, "camera_capture"); event.target.value = ""; }} />
        <Button type="button" variant="secondary" size="sm" disabled={disabled} onClick={() => docsRef.current?.click()} leadingIcon={<FileUp className="h-4 w-4" aria-hidden />}>Choose documents</Button>
        <Button type="button" variant="secondary" size="sm" disabled={disabled} onClick={() => imagesRef.current?.click()} leadingIcon={<ImagePlus className="h-4 w-4" aria-hidden />}>Choose images</Button>
      </div>
      {!disabled && (
        <CaseCameraCapture
          onConfirm={(file) => addFiles([file], "camera_capture")}
          disabled={disabled}
          onFallback={() => fallbackCameraRef.current?.click()}
        />
      )}
      {validation && <p role="alert" className="text-[11px] text-red-700">{validation}</p>}
      {activeItems.length > 0 && <ol className="divide-y divide-line rounded border border-line bg-paper">
        {activeItems.map(({ file, kind }, index) => <li key={`${file.name}:${file.lastModified}:${index}`} className="flex min-w-0 items-center gap-3 p-3">
          {disabled ? (
            <AnimatedWorkingIcon variant="upload" size="xs" />
          ) : previews[index] ? (
            <img src={previews[index]} alt={`Preview of ${file.name}, page ${index + 1}`} className="h-16 w-12 shrink-0 rounded border border-line bg-ivory object-contain" />
          ) : (
            <FileUp className="h-5 w-5 shrink-0 text-brass" aria-hidden />
          )}
          <div className="min-w-0 flex-1"><p className="break-all text-[12px] font-semibold text-ink">{index + 1}. {file.name}</p><p className="text-[10px] text-muted">{formatBytes(file.size)} · {kind === "camera_capture" ? "Camera capture" : kind === "image_upload" ? "Image upload" : "Document upload"}</p></div>
          <div className="flex shrink-0 gap-1">
            <Button type="button" variant="ghost" size="sm" disabled={disabled || index === 0} aria-label={`Move ${file.name} earlier`} onClick={() => move(index, -1)} leadingIcon={<MoveUp className="h-3.5 w-3.5" aria-hidden />} />
            <Button type="button" variant="ghost" size="sm" disabled={disabled || index === activeItems.length - 1} aria-label={`Move ${file.name} later`} onClick={() => move(index, 1)} leadingIcon={<MoveDown className="h-3.5 w-3.5" aria-hidden />} />
            <Button type="button" variant="ghost" size="sm" disabled={disabled} aria-label={`Remove ${file.name}`} onClick={() => handleChange(activeItems.filter((_, itemIndex) => itemIndex !== index))} leadingIcon={<Trash2 className="h-3.5 w-3.5" aria-hidden />} />
          </div>
        </li>)}
      </ol>}
      {activeItems.length > 0 && <p className="text-[10px] text-muted">Image order is stored with each document. EXIF orientation is corrected by the existing OCR pipeline.</p>}
    </section>
  );
}
