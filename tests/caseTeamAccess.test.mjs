import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { transform } from "./frontendEsbuild.mjs";

const source = await readFile(new URL("../frontend/src/utils/caseTeamAccess.ts", import.meta.url), "utf8");
const { code } = await transform(source, { loader: "ts", format: "esm", target: "node20" });
const { getKnownCaseAccess } = await import(`data:text/javascript,${encodeURIComponent(code)}`);

test("identifies the case owner from the case response without conflating account roles", () => {
  const access = getKnownCaseAccess("user-1", {
    id: "user-1",
    fullName: "Avery Owner",
    email: "owner@example.test",
    role: "member",
  });

  assert.equal(access.caseOwner.isCurrentUser, true);
  assert.equal(access.currentUser.isCaseOwner, true);
  assert.equal(access.currentUser.accessBasis, "case_owner");
  assert.equal(access.currentUser.assignedRole, null);
});

test("does not infer a shared user's case role from their account role", () => {
  const access = getKnownCaseAccess("user-owner", {
    id: "user-shared",
    fullName: "Sam Shared",
    email: "shared@example.test",
    role: "admin",
  });

  assert.equal(access.caseOwner.id, "user-owner");
  assert.equal(access.caseOwner.isCurrentUser, false);
  assert.equal(access.currentUser.isCaseOwner, false);
  assert.equal(access.currentUser.accessBasis, "case_page_access");
  assert.equal(access.currentUser.assignedRole, null);
});

test("preserves missing owner data as unavailable instead of guessing", () => {
  const access = getKnownCaseAccess(undefined, {
    id: "user-1",
    fullName: "Avery Owner",
    email: "owner@example.test",
    role: "member",
  });

  assert.equal(access.caseOwner, null);
  assert.equal(access.currentUser.isCaseOwner, false);
  assert.equal(access.currentUser.accessBasis, "case_page_access");
  assert.equal(access.currentUser.assignedRole, null);
});
