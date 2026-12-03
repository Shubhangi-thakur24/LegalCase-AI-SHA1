import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

test("LegalCitationDrawer component exists and supports search and official links", () => {
  assert.ok(fs.existsSync("src/components/drafting/LegalCitationDrawer.tsx"), "LegalCitationDrawer.tsx must exist");
  const drawerCode = fs.readFileSync("src/components/drafting/LegalCitationDrawer.tsx", "utf8");
  assert.ok(drawerCode.includes("Search Bare Acts") || drawerCode.includes("Search authentic statutes"), "Must support search");
  assert.ok(drawerCode.includes("Insert into Pleading") || drawerCode.includes("Insert Section") || drawerCode.includes("Insert Precedent"), "Must support inserting into pleading");
  assert.ok(drawerCode.includes("Official Record") || drawerCode.includes("sourceUrl") || drawerCode.includes("Official Document"), "Must show official document link");
});

test("BilingualDocumentEditor contains Legal Research Drawer toggle and citation insertion", () => {
  const editorCode = fs.readFileSync("src/components/drafting/BilingualDocumentEditor.tsx", "utf8");
  assert.ok(editorCode.includes("LegalCitationDrawer"), "Must include LegalCitationDrawer");
  assert.ok(editorCode.includes("isCitationDrawerOpen") || editorCode.includes("showCitationDrawer"), "Must maintain drawer open state");
});
