import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { transform } from "./frontendEsbuild.mjs";

const source = await readFile(new URL("../frontend/src/utils/caseAnalytics.ts", import.meta.url), "utf8");
const { code } = await transform(source, { loader: "ts", format: "esm", target: "node20" });
const { buildCaseAnalytics } = await import(`data:text/javascript,${encodeURIComponent(code)}`);

test("counts documents once by the exact status returned by the document service", () => {
  const analytics = buildCaseAnalytics([
    { id: "1", caseId: "case-1", name: "one.pdf", status: "processed" },
    { id: "2", caseId: "case-1", name: "two.pdf", status: "queued" },
    { id: "3", caseId: "case-1", name: "three.pdf", status: "processing" },
    { id: "4", caseId: "case-1", name: "four.pdf", status: "needs_review" },
    { id: "5", caseId: "case-1", name: "five.pdf", status: "failed" },
  ]);

  assert.deepEqual(analytics, {
    totalDocuments: 5,
    processed: 1,
    inProgress: 2,
    needsReview: 1,
    failed: 1,
  });
  assert.equal(analytics.processed + analytics.inProgress + analytics.needsReview + analytics.failed, analytics.totalDocuments);
});

test("returns zero counts for an empty document response", () => {
  assert.deepEqual(buildCaseAnalytics([]), {
    totalDocuments: 0,
    processed: 0,
    inProgress: 0,
    needsReview: 0,
    failed: 0,
  });
});
