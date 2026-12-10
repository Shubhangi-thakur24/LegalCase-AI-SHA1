import assert from "node:assert/strict";
import test from "node:test";
import { accountExit, clearLandingIntroSeen, hasSeenLandingIntro, isTransientSessionFailure, markLandingIntroSeen, protectedLoginState, resolveHomeEntry } from "../frontend/src/utils/entryExperience.ts";

function storage() {
  const values = new Map();
  return {
    getItem: (key) => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
    removeItem: (key) => values.delete(key),
  };
}

test("first visit intro is remembered without storing account identity and can be replayed", () => {
  const saved = storage();
  assert.equal(hasSeenLandingIntro(saved), false);
  markLandingIntroSeen(saved);
  assert.equal(hasSeenLandingIntro(saved), true);
  clearLandingIntroSeen(saved);
  assert.equal(hasSeenLandingIntro(saved), false);
});

test("home waits for restoration, routes expired sessions, and skips landing for returning users", () => {
  assert.equal(resolveHomeEntry("restoring", null), "loading");
  assert.equal(resolveHomeEntry("expired", null), "expired");
  assert.equal(resolveHomeEntry("authenticated", { id: "1" }), "authenticated");
  assert.equal(resolveHomeEntry("unauthenticated", null), "landing");
});

test("protected route is preserved for sign-in and account switching", () => {
  assert.deepEqual(protectedLoginState("/cases/17/chat", "?tab=sources"), {
    from: "/cases/17/chat?tab=sources",
    reason: "authentication-required",
  });
});

test("logout returns to landing and account switching preserves the requested route", () => {
  assert.deepEqual(accountExit(false), { path: "/", state: undefined });
  assert.deepEqual(accountExit(true, "/cases/17", "?tab=chat"), {
    path: "/login",
    state: { from: "/cases/17?tab=chat" },
  });
});

test("offline and service failures preserve the session for retry", () => {
  assert.equal(isTransientSessionFailure({ code: "network_error" }), true);
  assert.equal(isTransientSessionFailure({ status: 503 }), true);
  assert.equal(isTransientSessionFailure({ status: 401 }), false);
});
