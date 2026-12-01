export const translations = {
  en: {
    // Navigation Groups
    nav_matters: "Matters",
    nav_intelligence: "Intelligence",
    nav_practice: "Practice",
    nav_account: "Account",
    nav_admin: "Administration",

    // Nav Items
    nav_home: "Home",
    nav_cases: "Cases",
    nav_documents: "Documents",
    nav_legal_research: "Legal Research",
    nav_legal_library: "Legal Library",
    nav_drafting_studio: "Drafting Studio",
    nav_courtroom: "Courtroom",
    nav_history: "History",
    nav_profile: "Profile",
    nav_settings: "Settings",

    // Topbar & Active Matter
    active_matter: "Active Matter",
    no_active_matter: "No active matter",
    clear_active_matter: "Clear active matter",
    loading_matters: "Loading matters…",
    search_legal_sources: "Search legal sources…",
    open_active_matter: "Open active matter",

    // Case Workspace Tabs
    tab_overview: "Overview",
    tab_documents: "Documents",
    tab_chat: "AI RAG Chat",
    tab_team: "Team & Security",
    tab_analytics: "Analytics",
    tab_timeline: "Timeline",
    tab_courtroom: "Courtroom Simulation",
    tab_export: "Export Dossier",
    tab_archive: "Archive & restore",
    tab_analysis: "Analysis",
    tab_more_sections: "More sections",
    tab_similar: "Similar Cases",
    new_case: "New case",
    case_workspace: "Case",
    scorecard: "Scorecard",

    // Common Actions & Badges
    save: "Save",
    cancel: "Cancel",
    delete: "Delete",
    edit: "Edit",
    create: "Create",
    export: "Export",
    send: "Send",
    attach: "Attach",
    loading: "Loading…",
    refresh: "Refresh",
    sec_private: "Private · Solo Chamber",
    sec_restricted: "Restricted · Chamber Team",
    sec_public: "Public · Open Docket",
    lang_toggle_hi: "Switch to Hindi (हिन्दी)",
    lang_toggle_en: "Switch to English",
  },
  hi: {
    // Navigation Groups
    nav_matters: "वाद व प्रकरण",
    nav_intelligence: "विधिक आसूचना",
    nav_practice: "अभ्यास व कक्ष",
    nav_account: "खाता",
    nav_admin: "प्रशासन",

    // Nav Items
    nav_home: "मुख्य पृष्ठ",
    nav_cases: "वाद / मुकदमे",
    nav_documents: "दस्तावेज़",
    nav_legal_research: "विधिक शोध",
    nav_legal_library: "विधिक पुस्तकालय",
    nav_drafting_studio: "प्रारूपण स्टूडियो",
    nav_courtroom: "न्यायालय सिमुलेशन",
    nav_history: "इतिहास",
    nav_profile: "प्रोफ़ाइल",
    nav_settings: "सेटिंग्स",

    // Topbar & Active Matter
    active_matter: "सक्रिय वाद",
    no_active_matter: "कोई सक्रिय वाद नहीं",
    clear_active_matter: "सक्रिय वाद हटाएं",
    loading_matters: "प्रकरण लोड हो रहे हैं…",
    search_legal_sources: "विधिक स्रोत खोजें…",
    open_active_matter: "सक्रिय वाद खोलें",

    // Case Workspace Tabs
    tab_overview: "सिंहावलोकन",
    tab_documents: "दस्तावेज़",
    tab_chat: "एआई आरएजी संवाद",
    tab_team: "कक्ष दल व सुरक्षा",
    tab_analytics: "विश्लेषण",
    tab_timeline: "घटनाक्रम",
    tab_courtroom: "न्यायालय सिमुलेशन",
    tab_export: "दस्तावेज़ निर्यात",
    tab_archive: "अभिलेखागार व पुनर्स्थापना",
    tab_analysis: "विश्लेषण",
    tab_more_sections: "अन्य अनुभाग",
    tab_similar: "समान मामले",
    new_case: "नया मामला",
    case_workspace: "मामला",
    scorecard: "स्कोरकार्ड",

    // Common Actions & Badges
    save: "सुरक्षित करें",
    cancel: "रद्द करें",
    delete: "हटाएं",
    edit: "संपादित करें",
    create: "नया बनाएं",
    export: "निर्यात करें",
    send: "भेजें",
    attach: "संलग्न करें",
    loading: "लोड हो रहा है…",
    refresh: "ताज़ा करें",
    sec_private: "निजी · एकल कक्ष",
    sec_restricted: "प्रतिबंधित · कक्ष दल",
    sec_public: "सार्वजनिक · खुली वाद-सूची",
    lang_toggle_hi: "हिन्दी में बदलें",
    lang_toggle_en: "अंग्रेजी में बदलें",
  },
} as const;

export type TranslationKey = keyof typeof translations.en;

export function t(key: TranslationKey, lang: "en" | "hi" = "en"): string {
  return translations[lang]?.[key] || translations.en[key] || key;
}
