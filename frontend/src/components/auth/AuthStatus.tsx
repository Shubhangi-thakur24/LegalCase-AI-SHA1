import { Link } from "react-router-dom";
import { ChevronDown, LogOut, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { useAuth } from "@/hooks/useAuth";
import { cn } from "@/utils/cn";
import { EASE } from "@/components/ui/Motion";

const ROLE_LABEL: Record<string, string> = {
  member: "Member",
  admin: "Administrator",
  super_admin: "Super Administrator",
  reviewer: "Reviewer",
};

/** Compact session indicator with a sign-out action, used in workspace chrome. */
export function AuthStatus({ onNavigate }: { onNavigate?: () => void }) {
  const { user, status, signOut } = useAuth();
  const [open, setOpen] = useState(false);

  if (status !== "authenticated" || !user) return null;

  const initials = user.fullName
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");

  const handleSignOut = async () => {
    setOpen(false);
    onNavigate?.();
    await signOut();
  };

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-haspopup="menu"
        className={cn(
          "flex items-center gap-3 rounded-[3px] border border-line bg-paper py-1.5 pl-1.5 pr-3 transition-colors duration-300",
          "hover:border-brass/60"
        )}
      >
        <span
          aria-hidden
          className="grid h-8 w-8 shrink-0 place-items-center rounded-[2px] bg-navy font-serif text-[13px] font-semibold text-ivory"
        >
          {initials || "KD"}
        </span>
        <span className="hidden text-left leading-tight sm:block">
          <span className="block max-w-[13rem] truncate text-[13px] font-semibold text-ink">{user.fullName}</span>
          <span className="block text-[11px] text-muted">{ROLE_LABEL[user.role] ?? user.role}</span>
        </span>
        <ChevronDown
          className={cn("h-3.5 w-3.5 text-muted transition-transform duration-300", open && "rotate-180")}
          aria-hidden
        />
      </button>

      <AnimatePresence>
        {open && (
          <>
            <button
              type="button"
              aria-label="Close account menu"
              tabIndex={-1}
              onClick={() => setOpen(false)}
              className="fixed inset-0 z-40 cursor-default"
            />
            <motion.div
              role="menu"
              aria-label="Account"
              initial={{ opacity: 0, y: -6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.3, ease: EASE }}
              className="absolute right-0 z-50 mt-2 w-72 rounded-[4px] border border-line bg-paper p-1.5 shadow-paper-lg"
            >
              <div className="border-b border-line-soft px-3 py-3">
                <p className="truncate text-[13.5px] font-semibold text-ink">{user.fullName}</p>
                <p className="mt-0.5 truncate text-[12.5px] text-muted">{user.email}</p>
                <p className="mt-2 flex items-center gap-1.5 text-[11px] font-medium text-success">
                  <ShieldCheck className="h-3.5 w-3.5" aria-hidden />
                  {user.emailVerified ? "E-mail verified" : "Verification pending"}
                </p>
              </div>
              <Link
                to="/dashboard"
                role="menuitem"
                onClick={() => {
                  setOpen(false);
                  onNavigate?.();
                }}
                className="block rounded-[2px] px-3 py-2.5 text-[13.5px] text-ink transition-colors hover:bg-ivory"
              >
                Overview
              </Link>
              <Link
                to="/profile"
                role="menuitem"
                onClick={() => {
                  setOpen(false);
                  onNavigate?.();
                }}
                className="block rounded-[2px] px-3 py-2.5 text-[13.5px] text-ink transition-colors hover:bg-ivory"
              >
                Profile &amp; settings
              </Link>
              <Link
                to="/"
                role="menuitem"
                onClick={() => {
                  setOpen(false);
                  onNavigate?.();
                }}
                className="block rounded-[2px] px-3 py-2.5 text-[13.5px] text-ink transition-colors hover:bg-ivory"
              >
                Platform overview
              </Link>
              <button
                type="button"
                role="menuitem"
                onClick={handleSignOut}
                className="mt-1 flex w-full items-center gap-2 rounded-[2px] border-t border-line-soft px-3 py-2.5 text-left text-[13.5px] font-semibold text-walnut transition-colors hover:bg-ivory"
              >
                <LogOut className="h-4 w-4" aria-hidden />
                Sign out
              </button>
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </div>
  );
}
