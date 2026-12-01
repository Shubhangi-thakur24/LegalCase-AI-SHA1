import { useSyncExternalStore } from "react";

/**
 * Interface preferences that persist on the device.
 *
 * The language preference is a real integration point: it is sent as the
 * `Accept-Language` header on every API request, so the service can answer in
 * the language the user is reading in.
 */

export type UiLanguage = "en" | "hi";

const STORAGE_KEY = "legalcase.preferences.language";
const listeners = new Set<() => void>();

function readStored(): UiLanguage {
  try {
    return window.localStorage.getItem(STORAGE_KEY) === "hi" ? "hi" : "en";
  } catch {
    return "en";
  }
}

let current: UiLanguage = typeof window === "undefined" ? "en" : readStored();
if (typeof document !== "undefined") document.documentElement.lang = current;

export function getLanguage(): UiLanguage {
  return current;
}

export function setLanguage(language: UiLanguage) {
  if (language === current) return;
  current = language;
  try {
    window.localStorage.setItem(STORAGE_KEY, language);
  } catch {
    /* the preference simply will not persist */
  }
  document.documentElement.lang = language;
  listeners.forEach((listener) => listener());
}

export function acceptLanguageHeader(): string {
  return current === "hi"
    ? "hi-IN, hi;q=0.9, en-IN;q=0.7, en;q=0.6"
    : "en-IN, en;q=0.9, hi-IN;q=0.7, hi;q=0.6";
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function useLanguage() {
  const language = useSyncExternalStore(subscribe, getLanguage, () => "en" as UiLanguage);
  return [language, setLanguage] as const;
}
