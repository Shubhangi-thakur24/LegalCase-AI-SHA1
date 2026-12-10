import React, { useState } from "react";
import { ImagePlus, Trash2, X } from "lucide-react";
import { legalEditorApi, type FooterConfig, type HeaderConfig, type PageNumberFormat } from "@/api/legalEditor";

interface HeaderFooterModalProps {
  open: boolean;
  initialTab?: "header" | "footer" | "pageNumbers";
  headerConfig: HeaderConfig;
  footerConfig: FooterConfig;
  documentTitle: string;
  onClose: () => void;
  onApply: (header: HeaderConfig, footer: FooterConfig) => void;
}

export const HeaderFooterModal: React.FC<HeaderFooterModalProps> = ({
  open,
  initialTab = "header",
  headerConfig,
  footerConfig,
  documentTitle,
  onClose,
  onApply,
}) => {
  const [tab, setTab] = useState<"header" | "footer" | "pageNumbers">(initialTab);
  const [hdr, setHdr] = useState<HeaderConfig>(headerConfig);
  const [ftr, setFtr] = useState<FooterConfig>(footerConfig);
  const [uploadingLogo, setUploadingLogo] = useState(false);
  const [logoError, setLogoError] = useState<string | null>(null);

  if (!open) return null;

  const handleLogoUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setLogoError(null);
    setUploadingLogo(true);
    try {
      const asset = await legalEditorApi.uploadImageAsset(file);
      setHdr((prev) => ({ ...prev, enabled: true, logoDataUrl: asset.dataUrl }));
    } catch (err: any) {
      setLogoError(err?.message || "Could not upload logo image.");
    } finally {
      setUploadingLogo(false);
      e.target.value = "";
    }
  };

  return (
    <div role="dialog" aria-modal="true" aria-labelledby="hf-modal-title" className="lc-backdrop fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 p-4">
      <div className="lc-dialog w-full max-w-2xl rounded-xl border border-line bg-paper p-6 shadow-paper-lg">
        <div className="flex items-center justify-between border-b border-line pb-3">
          <h3 id="hf-modal-title" className="font-serif text-lg font-semibold text-ink">
            Headers, Footers & Page Numbers
          </h3>
          <button type="button" onClick={onClose} aria-label="Close Header Footer Settings" className="rounded p-1 text-muted hover:bg-ivory">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-3 flex gap-2 border-b border-line pb-2 text-xs">
          {([
            ["header", "Header"],
            ["footer", "Footer"],
            ["pageNumbers", "Page Numbers"],
          ] as const).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setTab(key)}
              className={`rounded px-3 py-1.5 font-semibold ${
                tab === key ? "bg-courtroom text-white" : "bg-ivory text-ink hover:bg-parchment"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="mt-4 max-h-[60vh] space-y-4 overflow-y-auto pr-1 text-xs">
          {tab === "header" && (
            <>
              <label className="flex items-center gap-2 font-semibold text-ink">
                <input
                  type="checkbox"
                  checked={hdr.enabled}
                  onChange={(e) => setHdr({ ...hdr, enabled: e.target.checked })}
                />
                Enable document header across pages
              </label>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block font-medium text-muted">Court / Organization Name</label>
                  <input
                    type="text"
                    value={hdr.courtOrOrgName}
                    placeholder="e.g., IN THE HIGH COURT OF DELHI"
                    onChange={(e) => setHdr({ ...hdr, enabled: true, courtOrOrgName: e.target.value })}
                    className="w-full rounded border border-line bg-white px-3 py-1.5 text-ink"
                  />
                </div>
                <div>
                  <label className="mb-1 block font-medium text-muted">Document Title in Header</label>
                  <div className="flex gap-1.5">
                    <input
                      type="text"
                      value={hdr.documentTitleText}
                      placeholder={documentTitle}
                      onChange={(e) => setHdr({ ...hdr, enabled: true, documentTitleText: e.target.value })}
                      className="flex-1 rounded border border-line bg-white px-3 py-1.5 text-ink"
                    />
                    <button
                      type="button"
                      onClick={() => setHdr({ ...hdr, enabled: true, documentTitleText: documentTitle })}
                      className="rounded border border-line bg-ivory px-2 py-1 text-[11px] font-medium hover:bg-parchment"
                    >
                      Use Title
                    </button>
                  </div>
                </div>
              </div>

              <div>
                <label className="mb-1 block font-medium text-muted">Custom Header Text</label>
                <input
                  type="text"
                  value={hdr.contentHtml.replace(/<[^>]+>/g, "")}
                  placeholder="Optional running header note..."
                  onChange={(e) => setHdr({ ...hdr, enabled: true, contentHtml: e.target.value })}
                  className="w-full rounded border border-line bg-white px-3 py-1.5 text-ink"
                />
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block font-medium text-muted">Header Alignment</label>
                  <select
                    value={hdr.align}
                    onChange={(e) => setHdr({ ...hdr, align: e.target.value as any })}
                    className="w-full rounded border border-line bg-white px-3 py-1.5 text-ink"
                  >
                    <option value="left">Left</option>
                    <option value="center">Center</option>
                    <option value="right">Right</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block font-medium text-muted">Header Logo / Seal</label>
                  <div className="flex items-center gap-2">
                    <label aria-busy={uploadingLogo || undefined} data-loop-loader={uploadingLogo ? "true" : undefined} className="inline-flex cursor-pointer items-center gap-1.5 rounded border border-line bg-white px-3 py-1.5 font-medium text-ink hover:bg-ivory">
                      <ImagePlus className="h-3.5 w-3.5" />
                      {uploadingLogo ? "Uploading..." : "Upload Logo"}
                      <input type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={handleLogoUpload} />
                    </label>
                    {hdr.logoDataUrl && (
                      <button
                        type="button"
                        onClick={() => setHdr({ ...hdr, logoDataUrl: null })}
                        className="inline-flex items-center gap-1 rounded border border-danger/30 px-2 py-1.5 text-danger hover:bg-danger-soft"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Remove
                      </button>
                    )}
                  </div>
                  {logoError && <p className="mt-1 text-danger">{logoError}</p>}
                </div>
              </div>

              <div className="space-y-2 rounded border border-line bg-ivory/40 p-3">
                <label className="flex items-center gap-2 text-ink">
                  <input
                    type="checkbox"
                    checked={hdr.differentFirstPage}
                    onChange={(e) => setHdr({ ...hdr, differentFirstPage: e.target.checked })}
                  />
                  Different first-page header
                </label>
                {hdr.differentFirstPage && (
                  <input
                    type="text"
                    value={hdr.firstPageHtml.replace(/<[^>]+>/g, "")}
                    placeholder="First page header text (leave empty to hide header on Page 1)"
                    onChange={(e) => setHdr({ ...hdr, firstPageHtml: e.target.value })}
                    className="w-full rounded border border-line bg-white px-3 py-1.5 text-ink"
                  />
                )}
                <label className="flex items-center gap-2 text-ink">
                  <input
                    type="checkbox"
                    checked={hdr.differentOddEven}
                    onChange={(e) => setHdr({ ...hdr, differentOddEven: e.target.checked })}
                  />
                  Different odd and even page headers
                </label>
                {hdr.differentOddEven && (
                  <input
                    type="text"
                    value={hdr.evenPageHtml.replace(/<[^>]+>/g, "")}
                    placeholder="Even-page header text"
                    onChange={(e) => setHdr({ ...hdr, evenPageHtml: e.target.value })}
                    className="w-full rounded border border-line bg-white px-3 py-1.5 text-ink"
                  />
                )}
              </div>
            </>
          )}

          {tab === "footer" && (
            <>
              <label className="flex items-center gap-2 font-semibold text-ink">
                <input
                  type="checkbox"
                  checked={ftr.enabled}
                  onChange={(e) => setFtr({ ...ftr, enabled: e.target.checked })}
                />
                Enable document footer across pages
              </label>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block font-medium text-muted">Document Reference</label>
                  <input
                    type="text"
                    value={ftr.documentReference}
                    placeholder="e.g., Ref: WP(C)/2026/104"
                    onChange={(e) => setFtr({ ...ftr, enabled: true, documentReference: e.target.value })}
                    className="w-full rounded border border-line bg-white px-3 py-1.5 text-ink"
                  />
                </div>
                <div>
                  <label className="mb-1 block font-medium text-muted">Date Field</label>
                  <div className="flex gap-1.5">
                    <input
                      type="text"
                      value={ftr.dateText}
                      placeholder="DD/MM/YYYY"
                      onChange={(e) => setFtr({ ...ftr, enabled: true, dateText: e.target.value })}
                      className="flex-1 rounded border border-line bg-white px-3 py-1.5 text-ink"
                    />
                    <button
                      type="button"
                      onClick={() =>
                        setFtr({
                          ...ftr,
                          enabled: true,
                          dateText: new Date().toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }),
                        })
                      }
                      className="rounded border border-line bg-ivory px-2 py-1 text-[11px] font-medium hover:bg-parchment"
                    >
                      Today
                    </button>
                  </div>
                </div>
              </div>

              <div>
                <label className="mb-1 block font-medium text-muted">Footer Text</label>
                <input
                  type="text"
                  value={ftr.contentHtml.replace(/<[^>]+>/g, "")}
                  placeholder="Confidential Legal Draft / Advocate Chambers"
                  onChange={(e) => setFtr({ ...ftr, enabled: true, contentHtml: e.target.value })}
                  className="w-full rounded border border-line bg-white px-3 py-1.5 text-ink"
                />
              </div>

              <div>
                <label className="mb-1 block font-medium text-muted">Footer Text Alignment</label>
                <select
                  value={ftr.align}
                  onChange={(e) => setFtr({ ...ftr, align: e.target.value as any })}
                  className="w-full rounded border border-line bg-white px-3 py-1.5 text-ink"
                >
                  <option value="left">Left</option>
                  <option value="center">Center</option>
                  <option value="right">Right</option>
                </select>
              </div>

              <div className="space-y-2 rounded border border-line bg-ivory/40 p-3">
                <label className="flex items-center gap-2 text-ink">
                  <input
                    type="checkbox"
                    checked={ftr.differentFirstPage}
                    onChange={(e) => setFtr({ ...ftr, differentFirstPage: e.target.checked })}
                  />
                  Different first-page footer
                </label>
                {ftr.differentFirstPage && (
                  <input
                    type="text"
                    value={ftr.firstPageHtml.replace(/<[^>]+>/g, "")}
                    placeholder="First page footer text"
                    onChange={(e) => setFtr({ ...ftr, firstPageHtml: e.target.value })}
                    className="w-full rounded border border-line bg-white px-3 py-1.5 text-ink"
                  />
                )}
              </div>
            </>
          )}

          {tab === "pageNumbers" && (
            <div className="space-y-4">
              <label className="flex items-center gap-2 font-semibold text-ink">
                <input
                  type="checkbox"
                  checked={ftr.showPageNumber}
                  onChange={(e) => setFtr({ ...ftr, showPageNumber: e.target.checked })}
                />
                Show automatic page numbers
              </label>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block font-medium text-muted">Position</label>
                  <select
                    value={ftr.pageNumberPosition}
                    onChange={(e) => setFtr({ ...ftr, pageNumberPosition: e.target.value as "top" | "bottom" })}
                    className="w-full rounded border border-line bg-white px-3 py-1.5 text-ink"
                  >
                    <option value="bottom">Bottom of page (Footer)</option>
                    <option value="top">Top of page (Header)</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block font-medium text-muted">Alignment</label>
                  <select
                    value={ftr.pageNumberAlign}
                    onChange={(e) => setFtr({ ...ftr, pageNumberAlign: e.target.value as any })}
                    className="w-full rounded border border-line bg-white px-3 py-1.5 text-ink"
                  >
                    <option value="left">Left</option>
                    <option value="center">Center</option>
                    <option value="right">Right</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block font-medium text-muted">Number Format</label>
                  <select
                    value={ftr.pageNumberFormat}
                    onChange={(e) => setFtr({ ...ftr, pageNumberFormat: e.target.value as PageNumberFormat })}
                    className="w-full rounded border border-line bg-white px-3 py-1.5 text-ink"
                  >
                    <option value="decimal">1, 2, 3</option>
                    <option value="roman_lower">i, ii, iii</option>
                    <option value="roman_upper">I, II, III</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block font-medium text-muted">Start Numbering At</label>
                  <input
                    type="number"
                    min={1}
                    max={9999}
                    value={ftr.startNumber}
                    onChange={(e) => setFtr({ ...ftr, startNumber: Math.max(1, Number(e.target.value) || 1) })}
                    className="w-full rounded border border-line bg-white px-3 py-1.5 text-ink"
                  />
                </div>
              </div>

              <label className="flex items-center gap-2 text-ink">
                <input
                  type="checkbox"
                  checked={ftr.hideFirstPageNumber}
                  onChange={(e) => setFtr({ ...ftr, hideFirstPageNumber: e.target.checked })}
                />
                Hide page number on the first page
              </label>
            </div>
          )}
        </div>

        <div className="mt-6 flex justify-end gap-2 border-t border-line pt-4">
          <button type="button" onClick={onClose} className="rounded border border-line bg-white px-4 py-2 text-xs font-semibold text-ink hover:bg-ivory">
            Cancel
          </button>
          <button
            type="button"
            onClick={() => {
              onApply(hdr, ftr);
              onClose();
            }}
            className="rounded bg-courtroom px-4 py-2 text-xs font-semibold text-white hover:bg-courtroom-deep"
          >
            Save Header & Footer
          </button>
        </div>
      </div>
    </div>
  );
};
