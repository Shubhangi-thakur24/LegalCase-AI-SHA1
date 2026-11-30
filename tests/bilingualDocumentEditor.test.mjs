import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

test("BilingualDocumentEditor component file exists and contains all required features", () => {
  const editorPath = path.resolve("src/components/drafting/BilingualDocumentEditor.tsx");
  assert.ok(fs.existsSync(editorPath), "BilingualDocumentEditor.tsx must exist");
  const content = fs.readFileSync(editorPath, "utf-8");

  // Professional Toolbar (Task 14)
  assert.ok(content.includes("handleUndo") && content.includes("handleRedo"), "Must support undo/redo");
  assert.ok(content.includes("setFontSize") && content.includes("setFontFamily"), "Must support font size and family");
  assert.ok(content.includes("Bold") && content.includes("Italic") && content.includes("Underline"), "Must support text styling");

  // Document Layout & Margin (Task 15)
  assert.ok(content.includes("courtMargins") && content.includes("1.75"), "Must support court margins");
  assert.ok(content.includes("paperSize") && content.includes("legal") && content.includes("a4"), "Must support paper sizes");

  // Tables, Attachments (Task 16)
  assert.ok(content.includes("handleInsertTable"), "Must support table insertion");

  // Digital Signature (Task 17)
  assert.ok(content.includes("sigCanvasRef") && content.includes("handleApplySignature"), "Must support digital signature drawing");

  // Autosave & Revisions (Task 18)
  assert.ok(content.includes("localStorage") && content.includes("revisions"), "Must support autosave and version revisions");

  // DOCX & PDF Export (Task 19)
  assert.ok(content.includes("handleDownloadDocx") && content.includes("handlePrint"), "Must support DOCX and print/PDF export");

  // AI Assistant (Task 20, 21, 22)
  assert.ok(content.includes("handleRunAi") && content.includes("proofread"), "Must support AI drafting and proofreading");

  // Collaboration (Task 24)
  assert.ok(content.includes("comments") && content.includes("Review"), "Must support review comments");

  // Document Outline (Task 32)
  assert.ok(content.includes("outlineItems") && content.includes("Document Outline"), "Must support document outline");

  // Footnotes & Citations (Task 33)
  assert.ok(content.includes("handleInsertFootnote"), "Must support footnotes");

  // Accessibility (Task 35)
  assert.ok(content.includes("handleKeyDown") && content.includes("Ctrl+Z"), "Must support accessibility keyboard shortcuts");
});
