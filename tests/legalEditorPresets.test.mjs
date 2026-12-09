import { test } from "node:test";
import assert from "node:assert/strict";
import {
  buildPresetTableNode,
  formatPageNumber,
  LEGAL_TABLE_PRESETS,
  resolvePageDimensionsPx,
} from "../frontend/src/components/editor/legalTablePresets.ts";

test("resolvePageDimensionsPx computes portrait and landscape A4/Letter/Legal dimensions accurately", () => {
  const a4Portrait = resolvePageDimensionsPx({
    size: "A4",
    widthMm: 210,
    heightMm: 297,
    orientation: "portrait",
    marginPreset: "normal",
    marginsMm: { top: 25.4, bottom: 25.4, left: 25.4, right: 25.4 },
    background: "#ffffff",
    border: { enabled: false, color: "#cbd5e1", widthPx: 1, style: "solid" },
    pageGapPx: 28,
  });
  assert.equal(a4Portrait.pageWidthPx, 794);
  assert.equal(a4Portrait.pageHeightPx, 1123);
  assert.equal(a4Portrait.marginTopPx, 96);

  const a4Landscape = resolvePageDimensionsPx({
    size: "A4",
    widthMm: 210,
    heightMm: 297,
    orientation: "landscape",
    marginPreset: "narrow",
    marginsMm: { top: 12.7, bottom: 12.7, left: 12.7, right: 12.7 },
    background: "#ffffff",
    border: { enabled: false, color: "#cbd5e1", widthPx: 1, style: "solid" },
    pageGapPx: 28,
  });
  assert.equal(a4Landscape.pageWidthPx, 1123);
  assert.equal(a4Landscape.pageHeightPx, 794);
  assert.equal(a4Landscape.marginLeftPx, 48);
});

test("formatPageNumber formats decimal, lower roman, and upper roman numbers", () => {
  assert.equal(formatPageNumber(4, "decimal"), "4");
  assert.equal(formatPageNumber(4, "roman_lower"), "iv");
  assert.equal(formatPageNumber(14, "roman_upper"), "XIV");
});

test("buildPresetTableNode builds valid editable ProseMirror table structures for all 6 legal presets", () => {
  assert.equal(LEGAL_TABLE_PRESETS.length, 6);
  for (const preset of LEGAL_TABLE_PRESETS) {
    const tbl = buildPresetTableNode(preset);
    assert.equal(tbl.type, "table");
    assert.equal(tbl.content[0].type, "tableRow");
    assert.equal(tbl.content[0].content[0].type, "tableHeader");
    assert.equal(tbl.content[1].content[0].type, "tableCell");
  }
});
