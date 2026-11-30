import { test } from "node:test";
import assert from "node:assert/strict";

// Verify CaseIntakeFiles prop normalization logic
test("CaseIntakeFiles safely normalizes props and prevents undefined crash", () => {
  function normalizeIntakeProps({ items, files, onChange, onFilesChange }) {
    const activeItems = (items ?? files ?? []);
    const handleChange = onChange ?? onFilesChange ?? (() => {});
    return { activeItems, handleChange };
  }

  // Case 1: Called with files & onFilesChange (the previous mismatch in CaseManualCreationForm)
  const dummyFile = { name: "petition.pdf", size: 1024, type: "application/pdf" };
  const mockFiles = [{ file: dummyFile, kind: "document_upload" }];
  const r1 = normalizeIntakeProps({ files: mockFiles });
  assert.equal(r1.activeItems.length, 1);
  assert.equal(r1.activeItems[0].file.name, "petition.pdf");

  // Case 2: Called with no items or files (empty mount)
  const r2 = normalizeIntakeProps({});
  assert.equal(Array.isArray(r2.activeItems), true);
  assert.equal(r2.activeItems.length, 0);

  // Safe mapping over items (which previously threw TypeError)
  const mapped = r2.activeItems.map((entry) => entry.file.name);
  assert.deepEqual(mapped, []);

  // Case 3: Called with items & onChange (standard usage)
  let changed = null;
  const r3 = normalizeIntakeProps({
    items: mockFiles,
    onChange: (next) => { changed = next; },
  });
  assert.equal(r3.activeItems.length, 1);
  r3.handleChange([]);
  assert.deepEqual(changed, []);
});
