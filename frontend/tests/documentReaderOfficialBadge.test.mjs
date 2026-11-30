import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

test("InteractiveDocumentReader contains Official Document Link & In-Situ Verification", () => {
  const content = fs.readFileSync("frontend/src/components/library/InteractiveDocumentReader.tsx", "utf8");
  assert.ok(content.includes("Official Record") || content.includes("Official Document"), "Must display Official Document indicator");
  assert.ok(content.includes("sourceUrl") || content.includes("officialUrl"), "Must render source URL reference");
  assert.ok(content.includes('rel="noopener noreferrer"'), "Must have safe link attributes");
});

test("InteractiveDocumentReader supports Cite in Editor action", () => {
  const content = fs.readFileSync("frontend/src/components/library/InteractiveDocumentReader.tsx", "utf8");
  assert.ok(content.includes("Cite in Editor") || content.includes("Copy Official Citation"), "Must support legal citation action");
});
