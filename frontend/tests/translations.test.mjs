import assert from "node:assert/strict";
import test from "node:test";
import { translations, t } from "../src/i18n/translations.ts";

test("translations dictionary provides complete EN and HI pairs", () => {
  const enKeys = Object.keys(translations.en);
  const hiKeys = Object.keys(translations.hi);
  assert.equal(enKeys.length, hiKeys.length, "EN and HI must have identical key count");
  
  for (const key of enKeys) {
    assert.ok(translations.hi[key], `Missing Hindi translation for ${key}`);
    assert.ok(translations.en[key], `Missing English translation for ${key}`);
  }
});

test("t() helper resolves correct language with fallback", () => {
  assert.equal(t("nav_home", "en"), "Home");
  assert.equal(t("nav_home", "hi"), "मुख्य पृष्ठ");
  assert.equal(t("active_matter", "hi"), "सक्रिय वाद");
  assert.equal(t("sec_private", "hi"), "निजी · एकल कक्ष");
});
