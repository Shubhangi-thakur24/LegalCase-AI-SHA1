import test from "node:test";
import assert from "node:assert/strict";

function installMockLocalStorage(initial = {}) {
  const store = new Map(Object.entries(initial));
  const localStorage = {
    getItem(key) {
      return store.has(key) ? store.get(key) : null;
    },
    setItem(key, value) {
      store.set(key, String(value));
    },
    removeItem(key) {
      store.delete(key);
    },
    clear() {
      store.clear();
    },
  };
  globalThis.window = { localStorage };
  return { store, localStorage };
}

test("activeMatterService manages active matter ID, localStorage persistence, clear, and subscriptions", async () => {
  const { store } = installMockLocalStorage();
  const { activeMatterService } = await import("../src/services/activeMatter.ts?run=1");

  assert.equal(activeMatterService.getActiveMatterId(), null);

  let notifications = 0;
  const unsubscribe = activeMatterService.subscribe(() => {
    notifications += 1;
  });

  activeMatterService.setActiveMatterId("case-123");
  assert.equal(activeMatterService.getActiveMatterId(), "case-123");
  assert.equal(store.get("legalcase.active_matter_id"), "case-123");
  assert.equal(notifications, 1);

  // Setting the same ID should not re-notify subscribers
  activeMatterService.setActiveMatterId("case-123");
  assert.equal(notifications, 1);

  // Clearing with null removes storage key and notifies
  activeMatterService.setActiveMatterId(null);
  assert.equal(activeMatterService.getActiveMatterId(), null);
  assert.equal(store.has("legalcase.active_matter_id"), false);
  assert.equal(notifications, 2);

  // Whitespace-only values normalize to null
  activeMatterService.setActiveMatterId("case-456");
  assert.equal(notifications, 3);
  activeMatterService.setActiveMatterId("   ");
  assert.equal(activeMatterService.getActiveMatterId(), null);
  assert.equal(store.has("legalcase.active_matter_id"), false);
  assert.equal(notifications, 4);

  unsubscribe();
  activeMatterService.setActiveMatterId("case-789");
  assert.equal(activeMatterService.getActiveMatterId(), "case-789");
  assert.equal(notifications, 4);
});

test("activeMatterService hydrates initial ID from localStorage", async () => {
  installMockLocalStorage({ "legalcase.active_matter_id": "case-persisted" });
  const { activeMatterService } = await import("../src/services/activeMatter.ts?run=2");

  assert.equal(activeMatterService.getActiveMatterId(), "case-persisted");
});
