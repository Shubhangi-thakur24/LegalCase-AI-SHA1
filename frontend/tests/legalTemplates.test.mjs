import assert from "node:assert/strict";
import test from "node:test";
import { LEGAL_TEMPLATES, getTemplateById, getTemplatesByCategory } from "../src/templates/legalTemplates.ts";

test("legal templates library provides at least 30 authentic Indian legal templates", () => {
  assert.ok(LEGAL_TEMPLATES.length >= 30, `Expected at least 30 templates, got ${LEGAL_TEMPLATES.length}`);
  assert.equal(LEGAL_TEMPLATES.length, 32);
});

test("templates cover all 5 essential Indian litigation categories", () => {
  const categories = new Set(LEGAL_TEMPLATES.map((t) => t.category));
  assert.ok(categories.has("Criminal"));
  assert.ok(categories.has("Commercial"));
  assert.ok(categories.has("Civil"));
  assert.ok(categories.has("Constitutional"));
  assert.ok(categories.has("Family"));
});

test("templates contain statutory crosswalks where applicable", () => {
  const regularBail = getTemplateById("regular_bail");
  assert.ok(regularBail);
  assert.ok(regularBail.crosswalk?.includes("CrPC"));
  assert.ok(regularBail.crosswalk?.includes("BNSS"));
  assert.ok(regularBail.skeleton.includes("BHARATIYA NAGARIK SURAKSHA SANHITA"));

  const criminalTemplates = getTemplatesByCategory("Criminal");
  assert.ok(criminalTemplates.length >= 8);
});
