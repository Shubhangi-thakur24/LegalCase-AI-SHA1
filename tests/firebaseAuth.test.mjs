import assert from "node:assert/strict";
import test, { after } from "node:test";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { transform } from "./frontendEsbuild.mjs";
import { fileURLToPath, pathToFileURL } from "node:url";
import path from "node:path";
import { tmpdir } from "node:os";

const ROOT = fileURLToPath(new URL("../", import.meta.url));
const TMP = await mkdtemp(path.join(ROOT, "frontend/.tmp-firebase-test-"));
after(() => rm(TMP, { recursive: true, force: true }));

let loadCounter = 0;
async function loadFromDisk(tsPath) {
  const source = await readFile(tsPath, "utf8");
  const { code } = await transform(source, { loader: "ts", format: "esm", target: "node20" });
  const unique = path.join(TMP, `.tmp-firebase-${++loadCounter}.mjs`);
  await writeFile(unique, code, "utf8");
  return await import(pathToFileURL(unique).href);
}

test("Firebase config is not detected when no Firebase env vars are set", async () => {
  const { isConfigured } = await loadFromDisk(path.join(ROOT, "frontend/src/services/firebaseAuth.ts"));
  assert.strictEqual(isConfigured(), false);
});

test("Firebase config is detected when required env vars are present", async () => {
  process.env.VITE_FIREBASE_API_KEY = "test-key";
  process.env.VITE_FIREBASE_AUTH_DOMAIN = "proj.firebaseapp.com";
  process.env.VITE_FIREBASE_PROJECT_ID = "proj";
  const { isConfigured } = await loadFromDisk(path.join(ROOT, "frontend/src/services/firebaseAuth.ts"));
  assert.strictEqual(isConfigured(), true);
  delete process.env.VITE_FIREBASE_API_KEY;
  delete process.env.VITE_FIREBASE_AUTH_DOMAIN;
  delete process.env.VITE_FIREBASE_PROJECT_ID;
});

test("signInWithFirebase throws not_configured when Firebase is not configured", async () => {
  const { signInWithFirebase } = await loadFromDisk(path.join(ROOT, "frontend/src/services/firebaseAuth.ts"));
  await assert.rejects(
    signInWithFirebase("google.com"),
    (err) => err.code === "not_configured" && /configured/.test(err.message)
  );
});

test("classifyError maps known Firebase error codes", async () => {
  const { classifyError } = await loadFromDisk(path.join(ROOT, "frontend/src/services/firebaseAuth.ts"));
  assert.deepStrictEqual(classifyError({ code: "auth/popup-blocked" }), {
    code: "popup_blocked",
    message: "A popup blocker prevented the sign-in window. Please allow popups for this site and try again.",
  });
  assert.deepStrictEqual(classifyError({ code: "auth/popup-closed-by-user" }), {
    code: "cancelled",
    message: "Sign-in was cancelled. You can try again.",
  });
  assert.deepStrictEqual(classifyError({ code: "auth/network-request-failed" }), {
    code: "network_unavailable",
    message: "We could not reach the sign-in service. Please check your connection and try again.",
  });
  assert.deepStrictEqual(classifyError({ code: "auth/configuration-not-found" }), {
    code: "not_configured",
    message: "This sign-in method is not configured. Please use e-mail and password instead.",
  });
  assert.deepStrictEqual(classifyError(new Error("boom")), {
    code: "unknown",
    message: "boom",
  });
});
test("social sign-in error classification includes provider_failure for invalid-verification-code", async () => {
  const { classifyError } = await loadFromDisk(path.join(ROOT, "frontend/src/services/firebaseAuth.ts"));
  const result = classifyError({ code: "auth/invalid-verification-code" });
  assert.strictEqual(result.code, "provider_failure");
});
