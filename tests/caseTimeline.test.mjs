import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { transform } from "./frontendEsbuild.mjs";

const source = await readFile(new URL("../src/utils/caseTimeline.ts", import.meta.url), "utf8");
const { code } = await transform(source, { loader: "ts", format: "esm", target: "node20" });
const { buildCaseTimeline } = await import(`data:text/javascript,${encodeURIComponent(code)}`);

const baseCase = {
  id: "case-1",
  title: "Test case",
  status: "active",
  createdAt: "2025-02-10T10:00:00Z",
  updatedAt: "2025-02-10T10:00:00Z",
};

test("orders verified case and document events chronologically and links to their records", () => {
  const { events, missingDateCount } = buildCaseTimeline(baseCase, [
    {
      id: "doc-2",
      caseId: "case-1",
      name: "Later order.pdf",
      status: "processed",
      uploadedAt: "2025-02-12T09:00:00Z",
      processedAt: "2025-02-12T09:05:00Z",
    },
    {
      id: "doc-1",
      caseId: "case-1",
      name: "Earlier filing.pdf",
      status: "queued",
      uploadedAt: "2025-02-11T09:00:00Z",
    },
  ]);

  assert.deepEqual(
    events.map((event) => event.title),
    [
      "Case record created",
      "Document uploaded",
      "Document uploaded",
      "Document processing marked processed",
    ]
  );
  assert.deepEqual(events.map((event) => event.occurredAt), [
    "2025-02-10T10:00:00Z",
    "2025-02-11T09:00:00Z",
    "2025-02-12T09:00:00Z",
    "2025-02-12T09:05:00Z",
  ]);
  assert.equal(events[1].source.href, "/cases/case-1/documents/doc-1");
  assert.equal(missingDateCount, 0);
});

test("omits undated events, counts incomplete timestamps, and preserves supported dates", () => {
  const { events, missingDateCount } = buildCaseTimeline(
    {
      ...baseCase,
      createdAt: undefined,
      filingDate: "not-a-date",
      incidentDate: undefined,
    },
    [
      {
        id: "doc-1",
        caseId: "case-1",
        name: "Needs review.pdf",
        status: "needs_review",
        uploadedAt: undefined,
        processedAt: "invalid",
      },
    ]
  );

  assert.deepEqual(events, []);
  assert.equal(missingDateCount, 4);
});

test("returns a genuinely empty timeline when no dated records or document events exist", () => {
  const { events, missingDateCount } = buildCaseTimeline(
    { ...baseCase, createdAt: undefined, updatedAt: undefined },
    []
  );

  assert.deepEqual(events, []);
  assert.equal(missingDateCount, 1);
});

test("orders the case's recorded incident, filing, creation, and later update dates", () => {
  const { events, missingDateCount } = buildCaseTimeline(
    {
      ...baseCase,
      incidentDate: "2025-01-05",
      filingDate: "2025-01-20",
      updatedAt: "2025-02-11T10:00:00Z",
    },
    []
  );

  assert.deepEqual(
    events.map((event) => event.title),
    ["Incident date recorded", "Filing date recorded", "Case record created", "Case record updated"]
  );
  assert.ok(events.every((event) => event.source.href === "/cases/case-1"));
  assert.equal(missingDateCount, 0);
});

test("omits impossible calendar dates rather than normalizing them", () => {
  const { events, missingDateCount } = buildCaseTimeline(
    { ...baseCase, filingDate: "2025-02-31" },
    []
  );

  assert.deepEqual(events.map((event) => event.title), ["Case record created"]);
  assert.equal(missingDateCount, 1);
});
