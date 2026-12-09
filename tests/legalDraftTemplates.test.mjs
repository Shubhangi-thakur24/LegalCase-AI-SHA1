import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { transform } from "./frontendEsbuild.mjs";

const source = await readFile(new URL("../frontend/src/utils/legalDraftTemplates.ts", import.meta.url), "utf8");
const { code } = await transform(source, { loader: "ts", format: "esm", target: "node20" });
const { LEGAL_DRAFT_TEMPLATES } = await import(`data:text/javascript,${encodeURIComponent(code)}`);

test("Legal Draft Templates suite has exactly 30 authentic templates", () => {
  assert.equal(LEGAL_DRAFT_TEMPLATES.length, 30, "Must have exactly 30 legal templates");
});

test("Each template has unique id and valid metadata", () => {
  const ids = new Set();
  const validCategories = new Set([
    "Criminal",
    "Civil",
    "Constitutional",
    "Family",
    "Commercial",
    "Consumer",
    "Procedural",
    "Agreements",
  ]);

  const validJurisdictions = new Set([
    "Supreme Court",
    "High Court",
    "District & Sessions Court",
    "Civil Court",
    "Magistrate Court",
    "Tribunals & Commissions",
    "General / Non-Judicial",
  ]);

  for (const t of LEGAL_DRAFT_TEMPLATES) {
    assert.ok(t.id, "Template ID must be non-empty");
    assert.ok(!ids.has(t.id), `Duplicate template id: ${t.id}`);
    ids.add(t.id);

    assert.ok(t.titleEn && t.titleEn.trim().length > 0, `${t.id} must have titleEn`);
    assert.ok(t.titleHi && t.titleHi.trim().length > 0, `${t.id} must have titleHi`);
    assert.ok(t.actReference && t.actReference.trim().length > 0, `${t.id} must have actReference`);
    assert.ok(validCategories.has(t.category), `${t.id} has invalid category: ${t.category}`);
    assert.ok(validJurisdictions.has(t.courtJurisdiction), `${t.id} has invalid jurisdiction: ${t.courtJurisdiction}`);

    assert.ok(Array.isArray(t.fields) && t.fields.length > 0, `${t.id} must have at least one field`);
    for (const f of t.fields) {
      assert.ok(f.id, "Field ID required");
      assert.ok(f.labelEn, "Field labelEn required");
      assert.ok(f.placeholder, "Field placeholder required");
    }

    // Verify draft generation with default and custom values
    const draftEmpty = t.generateDraft({});
    assert.ok(typeof draftEmpty === "string" && draftEmpty.trim().length > 50, `${t.id} empty draft failed`);

    const mockValues = {};
    t.fields.forEach((f) => {
      mockValues[f.id] = `TEST_VALUE_${f.id}`;
    });
    const draftFilled = t.generateDraft(mockValues);
    assert.ok(typeof draftFilled === "string" && draftFilled.trim().length > 50, `${t.id} filled draft failed`);
  }
});
