import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { transform } from "./frontendEsbuild.mjs";

const source = await readFile(new URL("../frontend/src/utils/caseExport.ts", import.meta.url), "utf8");
const { code } = await transform(source, { loader: "ts", format: "esm", target: "node20" });
const { createAnalysisExportBlob } = await import(`data:text/javascript,${encodeURIComponent(code)}`);

const caseRecord = { id: "case-1", title: "Case one", status: "active" };

test("exports only the ready report for the requested case and preserves its source references", async () => {
  const report = {
    caseId: "case-1",
    status: "ready",
    sources: [{ id: "citation-1", url: "https://example.test/source" }],
    evidence: [{ id: "evidence-1", documentId: "doc-1", page: 2 }],
  };

  const blob = createAnalysisExportBlob(caseRecord, report);
  const payload = JSON.parse(await blob.text());

  assert.equal(blob.type, "application/json;charset=utf-8");
  assert.deepEqual(payload.case, caseRecord);
  assert.deepEqual(payload.analysis.sources, report.sources);
  assert.deepEqual(payload.analysis.evidence, report.evidence);
});

test("rejects reports for another case", () => {
  assert.throws(
    () => createAnalysisExportBlob(caseRecord, { caseId: "case-2", status: "ready" }),
    /another case/
  );
});

test("does not create an export from pending or failed analysis reports", () => {
  assert.throws(
    () => createAnalysisExportBlob(caseRecord, { caseId: "case-1", status: "pending" }),
    /still in progress/
  );
  assert.throws(
    () => createAnalysisExportBlob(caseRecord, { caseId: "case-1", status: "failed", failureReason: "Report failed." }),
    /Report failed/
  );
});
