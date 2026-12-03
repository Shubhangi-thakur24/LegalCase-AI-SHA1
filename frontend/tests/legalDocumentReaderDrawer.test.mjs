import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

test("LegalDocumentReaderDrawer contains In-App Verbatim Reader and Official Records", () => {
  const content = fs.readFileSync("src/components/research/LegalDocumentReaderDrawer.tsx", "utf8");

  // In-App Reader Header & Official Badges
  assert.ok(content.includes("Official Government Record") || content.includes("Official Record"), "Must display Official Record badge");
  assert.ok(content.includes("Bare Act Statute") || content.includes("statute"), "Must support statute authority type");
  assert.ok(content.includes("old_law_mapping") || content.includes("oldLawMapping"), "Must render old law mapping transition badge");

  // In-Document Search & Text Controls
  assert.ok(content.includes("searchQuery") || content.includes("Search in this document"), "Must support in-document keyword search");
  assert.ok(content.includes("font-devanagari") || content.includes("isHindi"), "Must support Hindi Devanagari script typography");

  // Verbatim Text Rendering
  assert.ok(content.includes("whitespace-pre-wrap"), "Must preserve verbatim legal formatting");

  // Footer: Official Gazette / Court Reference citation badge
  assert.ok(content.includes("Official Reference:") || content.includes("Official Gazette"), "Must display Official Reference citation");
  assert.ok(content.includes('rel="noopener noreferrer"'), "Must have safe link attributes for official reference URL");
  assert.ok(content.includes("Copy Official Citation") || content.includes("Copied Citation"), "Must support copying official citation");

  // Primary Action: Save to Case Documents
  assert.ok(content.includes("Save to Case Documents") || content.includes("saveToCase"), "Must support saving document directly to case");
});
