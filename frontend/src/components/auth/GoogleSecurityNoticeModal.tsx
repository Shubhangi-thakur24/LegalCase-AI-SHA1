import { useEffect } from "react";
import { Loader2 } from "lucide-react";

export interface GoogleSecurityNoticeModalProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: () => void;
  email?: string;
  appName?: string;
  mode?: "login" | "register";
  loading?: boolean;
}

function GoogleOfficialMark() {
  return (
    <svg className="h-9 w-9" viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="#4285F4"
        d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.8-2.4 3.65v3.03h3.88c2.27-2.09 3.665-5.17 3.665-9.12z"
      />
      <path
        fill="#34A853"
        d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.03c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.1-6.72-4.93H1.26v3.13C3.26 21.36 7.33 24 12 24z"
      />
      <path
        fill="#FBBC05"
        d="M5.28 14.29c-.25-.72-.38-1.49-.38-2.29s.13-1.57.38-2.29V6.58H1.26C.46 8.18 0 9.99 0 12s.46 3.82 1.26 5.42l4.02-3.13z"
      />
      <path
        fill="#EA4335"
        d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.33 0 3.26 2.64 1.26 6.58l4.02 3.13c.95-2.83 3.6-4.96 6.72-4.96z"
      />
    </svg>
  );
}

export function GoogleSecurityNoticeModal({
  isOpen,
  onClose,
  onConfirm,
  email,
  appName = "LegalCase AI",
  mode = "login",
  loading = false,
}: GoogleSecurityNoticeModalProps) {
  useEffect(() => {
    if (!isOpen) return;

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !loading) {
        onClose();
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, loading, onClose]);

  if (!isOpen) return null;

  const displayEmail = email?.trim() || "Google Account";
  const avatarLetter = (displayEmail[0] || "U").toUpperCase();

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="google-security-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs transition-opacity duration-200"
      onClick={(e) => {
        if (e.target === e.currentTarget && !loading) onClose();
      }}
    >
      <div className="relative w-full max-w-[420px] rounded-[28px] border border-line bg-paper p-7 sm:p-8 shadow-paper-lg transition-all dark:bg-[#1e1e1e]">
        {/* Top Google Icon */}
        <div className="mb-6 flex items-center justify-start">
          <GoogleOfficialMark />
        </div>

        {/* Title */}
        <h2
          id="google-security-title"
          className="font-sans text-[26px] sm:text-[28px] font-normal leading-[1.2] tracking-tight text-ink dark:text-neutral-100"
        >
          {mode === "register"
            ? `Make sure you are registering with ${appName}`
            : `Make sure that you are signing in to ${appName}`}
        </h2>

        {/* User Identity Chip */}
        <div className="mt-5 mb-5 flex items-center gap-3">
          <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[#1a73e8] text-xs font-semibold text-white shadow-xs">
            {avatarLetter}
          </div>
          <span className="truncate text-sm font-medium text-ink dark:text-neutral-200">
            {displayEmail}
          </span>
        </div>

        {/* Informative Body Copy */}
        <div className="space-y-3.5 text-[14px] leading-[1.5] text-[#444746] dark:text-[#c4c7c5]">
          <p>
            Don&apos;t sign in to{" "}
            <span className="font-medium text-[#0b57d0] hover:underline dark:text-[#a8c7fa]">
              {appName}
            </span>{" "}
            unless you&apos;re sure that you are accessing the verified platform.
          </p>

          <p>
            If you are signing in to{" "}
            <span className="font-medium text-[#0b57d0] hover:underline dark:text-[#a8c7fa]">
              {appName}
            </span>
            , this app securely uses your verified Google credentials to authenticate
            access to confidential case files and legal workflows.
          </p>

          <p>
            If you&apos;re not sure whether you intended to access{" "}
            <span className="font-medium text-[#0b57d0] hover:underline dark:text-[#a8c7fa]">
              {appName}
            </span>
            , you should cancel.
          </p>
        </div>

        {/* Action Buttons */}
        <div className="mt-8 flex items-center justify-between gap-3 pt-2">
          <button
            type="button"
            onClick={onClose}
            disabled={loading}
            className="flex-1 rounded-full border border-[#747775]/50 px-5 py-2.5 text-center text-sm font-medium text-[#0b57d0] hover:bg-[#0b57d0]/10 hover:border-[#0b57d0]/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0b57d0]/40 transition disabled:opacity-50 dark:text-[#a8c7fa] dark:hover:bg-[#a8c7fa]/10"
          >
            Cancel
          </button>

          <button
            type="button"
            onClick={onConfirm}
            disabled={loading}
            className="flex-1 inline-flex items-center justify-center gap-2 rounded-full border border-[#747775]/50 px-5 py-2.5 text-center text-sm font-medium text-[#0b57d0] hover:bg-[#0b57d0]/10 hover:border-[#0b57d0]/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0b57d0]/40 transition disabled:opacity-50 dark:text-[#a8c7fa] dark:hover:bg-[#a8c7fa]/10"
          >
            {loading && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
            <span>{mode === "register" ? "Continue" : "Sign in"}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
