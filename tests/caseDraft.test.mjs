import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { transform } from "./frontendEsbuild.mjs";

const source = await readFile(new URL("../frontend/src/utils/caseDraft.ts", import.meta.url), "utf8");
const { code } = await transform(source, { loader: "ts", format: "esm", target: "node20" });
const { acceptCaseSuggestion, canRequestCaseDraft, canSaveCaseWithSuggestions } =
  await import(`data:text/javascript,${encodeURIComponent(code)}`);

test("accepts a non-empty suggestion only when the form field is still blank", () => {
  assert.equal(acceptCaseSuggestion("", "Suggested title"), "Suggested title");
  assert.equal(acceptCaseSuggestion("   ", " Suggested title "), "Suggested title");
});

test("never replaces an existing user-entered value or accepts empty suggestions", () => {
  assert.equal(acceptCaseSuggestion("User-confirmed title", "AI title"), null);
  assert.equal(acceptCaseSuggestion("", ""), null);
  assert.equal(acceptCaseSuggestion("", null), null);
});

test("validates extraction source length and request state before calling AI", () => {
  assert.equal(canRequestCaseDraft("A sufficiently long case description.", false, false), true);
  assert.equal(canRequestCaseDraft("too short", false, false), false);
  assert.equal(canRequestCaseDraft("A sufficiently long case description.", true, false), false);
  assert.equal(canRequestCaseDraft("A sufficiently long case description.", false, true), false);
});

test("requires explicit confirmation before submitting accepted AI suggestions", () => {
  assert.equal(canSaveCaseWithSuggestions(false, false), true);
  assert.equal(canSaveCaseWithSuggestions(true, false), false);
  assert.equal(canSaveCaseWithSuggestions(true, true), true);
});
