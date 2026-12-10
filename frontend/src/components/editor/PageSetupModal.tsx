import React, { useState } from "react";
import { X } from "lucide-react";
import type { MarginPreset, PageOrientation, PageSettings, PageSizePreset } from "@/api/legalEditor";
import { MARGIN_PRESETS_MM, PAGE_SIZE_DIMENSIONS_MM } from "./legalTablePresets";

interface PageSetupModalProps {
  open: boolean;
  value: PageSettings;
  onClose: () => void;
  onApply: (next: PageSettings) => void;
}

export const PageSetupModal: React.FC<PageSetupModalProps> = ({ open, value, onClose, onApply }) => {
  const [draft, setDraft] = useState<PageSettings>(value);

  if (!open) return null;

  const handleSizeChange = (size: PageSizePreset) => {
    if (size === "Custom") {
      setDraft({ ...draft, size });
      return;
    }
    const dims = PAGE_SIZE_DIMENSIONS_MM[size];
    setDraft({
      ...draft,
      size,
      widthMm: draft.orientation === "landscape" ? dims.height : dims.width,
      heightMm: draft.orientation === "landscape" ? dims.width : dims.height,
    });
  };

  const handleOrientationChange = (orientation: PageOrientation) => {
    const w = draft.widthMm;
    const h = draft.heightMm;
    const swapped =
      (orientation === "landscape" && w < h) || (orientation === "portrait" && w > h);
    setDraft({
      ...draft,
      orientation,
      widthMm: swapped ? h : w,
      heightMm: swapped ? w : h,
    });
  };

  const handleMarginPreset = (preset: MarginPreset) => {
    if (preset === "custom") {
      setDraft({ ...draft, marginPreset: "custom" });
      return;
    }
    setDraft({
      ...draft,
      marginPreset: preset,
      marginsMm: { ...MARGIN_PRESETS_MM[preset].margins },
    });
  };

  return (
    <div role="dialog" aria-modal="true" aria-labelledby="page-setup-title" className="lc-backdrop fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 p-4">
      <div className="lc-dialog w-full max-w-xl rounded-xl border border-line bg-paper p-6 shadow-paper-lg">
        <div className="flex items-center justify-between border-b border-line pb-3">
          <h3 id="page-setup-title" className="font-serif text-lg font-semibold text-ink">Page Setup</h3>
          <button type="button" onClick={onClose} aria-label="Close Page Setup" className="rounded p-1 text-muted hover:bg-ivory">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-4 space-y-4 text-xs">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block font-semibold text-ink">Paper Size</label>
              <select
                value={draft.size}
                onChange={(e) => handleSizeChange(e.target.value as PageSizePreset)}
                className="w-full rounded border border-line bg-white px-3 py-2 text-ink"
              >
                <option value="A4">A4 (210 × 297 mm)</option>
                <option value="Letter">Letter (8.5 × 11 in)</option>
                <option value="Legal">Legal (8.5 × 14 in)</option>
                <option value="Custom">Custom Dimensions</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block font-semibold text-ink">Orientation</label>
              <div className="grid grid-cols-2 gap-2">
                {(["portrait", "landscape"] as const).map((orient) => (
                  <button
                    key={orient}
                    type="button"
                    onClick={() => handleOrientationChange(orient)}
                    className={`rounded border px-3 py-2 font-semibold capitalize ${
                      draft.orientation === orient
                        ? "border-courtroom bg-courtroom text-white"
                        : "border-line bg-white text-ink hover:bg-ivory"
                    }`}
                  >
                    {orient}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {draft.size === "Custom" && (
            <div className="grid grid-cols-2 gap-4 rounded border border-line bg-ivory/40 p-3">
              <div>
                <label className="mb-1 block font-medium text-muted">Width (mm)</label>
                <input
                  type="number"
                  min={80}
                  max={600}
                  value={draft.widthMm}
                  onChange={(e) => setDraft({ ...draft, widthMm: Number(e.target.value) || 210 })}
                  className="w-full rounded border border-line bg-white px-2.5 py-1.5 text-ink"
                />
              </div>
              <div>
                <label className="mb-1 block font-medium text-muted">Height (mm)</label>
                <input
                  type="number"
                  min={80}
                  max={800}
                  value={draft.heightMm}
                  onChange={(e) => setDraft({ ...draft, heightMm: Number(e.target.value) || 297 })}
                  className="w-full rounded border border-line bg-white px-2.5 py-1.5 text-ink"
                />
              </div>
            </div>
          )}

          <div>
            <label className="mb-1 block font-semibold text-ink">Margins</label>
            <select
              value={draft.marginPreset}
              onChange={(e) => handleMarginPreset(e.target.value as MarginPreset)}
              className="w-full rounded border border-line bg-white px-3 py-2 text-ink"
            >
              <option value="normal">Normal (25.4 mm all sides)</option>
              <option value="narrow">Narrow (12.7 mm all sides)</option>
              <option value="moderate">Moderate (25.4 × 19.05 mm)</option>
              <option value="wide">Wide (25.4 × 50.8 mm)</option>
              <option value="court_filing">Indian Court Filing (Left 44 mm)</option>
              <option value="custom">Custom Margins (mm)</option>
            </select>

            <div className="mt-2 grid grid-cols-4 gap-2">
              {(["top", "bottom", "left", "right"] as const).map((side) => (
                <div key={side}>
                  <label className="mb-0.5 block capitalize text-muted">{side} (mm)</label>
                  <input
                    type="number"
                    step={0.5}
                    min={5}
                    max={80}
                    value={draft.marginsMm[side]}
                    onChange={(e) =>
                      setDraft({
                        ...draft,
                        marginPreset: "custom",
                        marginsMm: { ...draft.marginsMm, [side]: Math.max(5, Math.min(80, Number(e.target.value) || 5)) },
                      })
                    }
                    className="w-full rounded border border-line bg-white px-2 py-1.5 text-ink"
                  />
                </div>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 border-t border-line pt-4 sm:grid-cols-3">
            <div>
              <label className="mb-1 block font-semibold text-ink">Page Background</label>
              <div className="flex items-center gap-2">
                {["#ffffff", "#fffdf8", "#f8fafc", "#fefce8"].map((c) => (
                  <button
                    key={c}
                    type="button"
                    aria-label={`Background ${c}`}
                    onClick={() => setDraft({ ...draft, background: c })}
                    className={`h-6 w-6 rounded border ${draft.background === c ? "ring-2 ring-brass border-courtroom" : "border-slate-300"}`}
                    style={{ backgroundColor: c }}
                  />
                ))}
                <input
                  type="color"
                  value={draft.background}
                  onChange={(e) => setDraft({ ...draft, background: e.target.value })}
                  className="h-6 w-8 cursor-pointer rounded border border-line bg-white"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block font-semibold text-ink">Page Border</label>
              <label className="flex items-center gap-2 text-ink">
                <input
                  type="checkbox"
                  checked={draft.border.enabled}
                  onChange={(e) => setDraft({ ...draft, border: { ...draft.border, enabled: e.target.checked } })}
                />
                Show page border
              </label>
              {draft.border.enabled && (
                <div className="mt-1.5 flex items-center gap-2">
                  <input
                    type="color"
                    value={draft.border.color}
                    onChange={(e) => setDraft({ ...draft, border: { ...draft.border, color: e.target.value } })}
                    className="h-6 w-8 rounded border border-line"
                  />
                  <select
                    value={draft.border.style}
                    onChange={(e) => setDraft({ ...draft, border: { ...draft.border, style: e.target.value as any } })}
                    className="rounded border border-line bg-white px-2 py-1"
                  >
                    <option value="solid">Solid</option>
                    <option value="double">Double</option>
                    <option value="dashed">Dashed</option>
                  </select>
                </div>
              )}
            </div>

            <div>
              <label className="mb-1 block font-semibold text-ink">Page Gap ({draft.pageGapPx}px)</label>
              <input
                type="range"
                min={12}
                max={64}
                value={draft.pageGapPx}
                onChange={(e) => setDraft({ ...draft, pageGapPx: Number(e.target.value) })}
                className="w-full accent-courtroom"
              />
            </div>
          </div>
        </div>

        <div className="mt-6 flex justify-end gap-2 border-t border-line pt-4">
          <button type="button" onClick={onClose} className="rounded border border-line bg-white px-4 py-2 text-xs font-semibold text-ink hover:bg-ivory">
            Cancel
          </button>
          <button
            type="button"
            onClick={() => {
              onApply(draft);
              onClose();
            }}
            className="rounded bg-courtroom px-4 py-2 text-xs font-semibold text-white hover:bg-courtroom-deep"
          >
            Apply Page Setup
          </button>
        </div>
      </div>
    </div>
  );
};
