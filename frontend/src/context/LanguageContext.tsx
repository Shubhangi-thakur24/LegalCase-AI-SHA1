import React, { createContext, useContext, type ReactNode } from "react";
import { useLanguage, type UiLanguage } from "@/services/preferences";
import { t, type TranslationKey } from "@/i18n/translations";

interface LanguageContextValue {
  language: UiLanguage;
  setLanguage: (lang: UiLanguage) => void;
  t: (key: TranslationKey) => string;
}

const LanguageContext = createContext<LanguageContextValue | null>(null);

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [language, setLanguage] = useLanguage();

  const translate = (key: TranslationKey) => t(key, language);

  return (
    <LanguageContext.Provider value={{ language, setLanguage, t: translate }}>
      {children}
    </LanguageContext.Provider>
  );
}

export function useTranslation() {
  const ctx = useContext(LanguageContext);
  if (!ctx) {
    const [language, setLanguage] = useLanguage();
    return {
      language,
      setLanguage,
      t: (key: TranslationKey) => t(key, language),
    };
  }
  return ctx;
}
