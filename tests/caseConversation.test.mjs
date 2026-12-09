import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { transform } from "./frontendEsbuild.mjs";

const source = await readFile(new URL("../frontend/src/utils/caseConversation.ts", import.meta.url), "utf8");
const { code } = await transform(source, { loader: "ts", format: "esm", target: "node20" });
const {
  buildCaseDraftSource,
  getCaseDraftSuggestions,
  nextUnaskedMissingField,
  normalizeMissingField,
  isSafeHttpUrl,
} = await import(`data:text/javascript,${encodeURIComponent(code)}`);

test("builds the extraction input from user messages only and preserves conversation order", () => {
  assert.equal(
    buildCaseDraftSource([
      { role: "assistant", content: "Not a user fact." },
      { role: "user", content: " Facts in Hindi या English " },
      { role: "user", content: "A later correction." },
    ]),
    "<user_message>\nFacts in Hindi या English\n</user_message>\n\n<user_message>\nA later correction.\n</user_message>"
  );
});

test("maps only supported non-empty AI draft fields", () => {
  assert.deepEqual(getCaseDraftSuggestions({
    title: "Suggested title",
    parties: "A vs B",
    courtName: "District Court",
    filingDate: null,
    incidentDate: "2026-02-03",
    missingFields: [],
    warnings: [],
  }), {
    title: "Suggested title",
    partiesText: "A vs B",
    court: "District Court",
    incidentDate: "2026-02-03",
  });
});

test("asks only fields the service returned and avoids repeating previously asked fields", () => {
  const asked = new Set(["parties"]);
  assert.equal(nextUnaskedMissingField(["parties", "filing date"], asked), "filing date");
  assert.equal(nextUnaskedMissingField(["parties", "filing date"], new Set(["parties", "filing date"])), null);
  assert.equal(normalizeMissingField(" Filing Date "), "filing date");
});

test("only permits HTTP(S) links returned by the source service", () => {
  assert.equal(isSafeHttpUrl("https://example.test/law"), "https://example.test/law");
  assert.equal(isSafeHttpUrl("http://example.test/law"), "http://example.test/law");
  assert.equal(isSafeHttpUrl("javascript:alert(1)"), null);
  assert.equal(isSafeHttpUrl("/relative/path"), null);
});
