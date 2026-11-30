import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

test("legal citations are loaded from the verified library API, not embedded legal text", () => {
  const content = fs.readFileSync("src/components/drafting/LegalCitationDrawer.tsx", "utf8");
  assert.ok(content.includes("/api/v1/library/content/acts"));
  assert.ok(content.includes("/api/v1/library/content/open-law/search"));
  assert.ok(!content.includes("AUTHENTIC_BARE_ACTS"));
  assert.ok(!content.includes("AUTHENTIC_LANDMARK_PRECEDENTS"));
});
