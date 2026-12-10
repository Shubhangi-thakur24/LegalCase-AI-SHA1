import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { ChevronDown, LogOut, Settings2, ShieldCheck, UserRound } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { useAvatarSrc } from "@/hooks/useAvatarSrc";
import { initialsOf } from "@/utils/format";
import { cn } from "@/utils/cn";
import { accountExit } from "@/utils/entryExperience";

const ROLE_LABEL: Record<string, string> = { member: "Member", admin: "Administrator", super_admin: "Super Administrator", reviewer: "Reviewer" };

export function AuthStatus({ onNavigate }: { onNavigate?: () => void }) {
  const { user, status, signOut } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const avatar = useAvatarSrc(user?.avatarUrl);
  const reduceMotion = useReducedMotion();
  const [open, setOpen] = useState(false);
  const [actionError, setActionError] = useState("");
  const [actionBusy, setActionBusy] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const lastPointer = useRef<string>("");
  const close = () => { clearTimeout(timer.current); setOpen(false); };
  const enter = () => { clearTimeout(timer.current); setOpen(true); };
  const leave = () => { clearTimeout(timer.current); timer.current = setTimeout(() => setOpen(false), 160); };

  useEffect(() => {
    const keyboard = () => { lastPointer.current = "keyboard"; };
    document.addEventListener("keydown", keyboard);
    return () => document.removeEventListener("keydown", keyboard);
  }, []);

  useEffect(() => {
    if (!open) return;
    const key = (event: KeyboardEvent) => {
      if (event.key === "Escape") { close(); root.current?.querySelector("button")?.focus(); }
      if (["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key) && root.current?.contains(document.activeElement)) {
        const items = [...(root.current.querySelectorAll<HTMLElement>("[role=menuitem]"))];
        if (!items.length) return;
        event.preventDefault();
        const current = items.indexOf(document.activeElement as HTMLElement);
        const index = event.key === "Home" ? 0 : event.key === "End" ? items.length - 1 : current < 0 ? event.key === "ArrowUp" ? items.length - 1 : 0 : event.key === "ArrowDown" ? (current + 1) % items.length : (current - 1 + items.length) % items.length;
        items[index]?.focus();
      }
    };
    const outside = (event: PointerEvent) => { if (!root.current?.contains(event.target as Node)) close(); };
    document.addEventListener("keydown", key);
    document.addEventListener("pointerdown", outside);
    return () => { document.removeEventListener("keydown", key); document.removeEventListener("pointerdown", outside); };
  }, [open]);

  if (status !== "authenticated" || !user) return null;
  const go = () => { close(); onNavigate?.(); };
  const accountAction = async (switchAccount: boolean) => {
    setActionBusy(true);
    setActionError("");
    try {
      await signOut();
      close();
      onNavigate?.();
      const destination = accountExit(switchAccount, location.pathname, location.search);
      navigate(destination.path, { replace: true, state: destination.state });
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "Sign out failed. Check your connection and try again.");
      setOpen(true);
    } finally { setActionBusy(false); }
  };

  return <div ref={root} className="relative" onPointerDown={(event) => { lastPointer.current = event.pointerType; }} onPointerEnter={(event) => { if (event.pointerType !== "touch") enter(); }} onPointerLeave={(event) => { if (event.pointerType !== "touch") leave(); }} onKeyDownCapture={() => { lastPointer.current = "keyboard"; }} onFocusCapture={() => { if (lastPointer.current !== "touch") enter(); }} onBlurCapture={(event) => { if (!root.current?.contains(event.relatedTarget as Node)) leave(); }}>
    <button type="button" onClick={() => setOpen((value) => !value)} aria-expanded={open} aria-haspopup="menu" aria-controls="account-menu"
      className={cn("flex items-center gap-2.5 rounded-[3px] border border-line bg-paper py-1.5 pl-1.5 pr-2.5 transition-colors hover:border-brass/70 sm:gap-3 sm:pr-3", open && "border-brass/70")}>
      {avatar ? <img src={avatar} alt="" className="h-8 w-8 rounded-[2px] object-cover" /> : <span aria-hidden className="grid h-8 w-8 shrink-0 place-items-center rounded-[2px] bg-navy font-serif text-[13px] font-semibold text-ivory">{initialsOf(user.fullName)}</span>}
      <span className="hidden max-w-[13rem] text-left leading-tight sm:block"><span className="block truncate text-[13px] font-semibold text-ink">{user.fullName}</span><span className="block truncate text-[11px] text-muted">{ROLE_LABEL[user.role] ?? user.role}</span></span>
      <ChevronDown className={cn("h-3.5 w-3.5 text-muted transition-transform duration-200", open && "rotate-180")} aria-hidden />
    </button>
    <AnimatePresence>
      {open && <motion.div id="account-menu" role="menu" aria-label="Account" initial={reduceMotion ? false : { opacity: 0, y: -5 }} animate={{ opacity: 1, y: 0 }} exit={reduceMotion ? undefined : { opacity: 0, y: -5 }} transition={{ duration: reduceMotion ? 0 : 0.16 }}
        className="absolute right-0 z-50 mt-2 w-[min(20rem,calc(100vw-1.5rem))] rounded-[4px] border border-line bg-paper p-1.5 shadow-paper-lg">
        <div className="flex items-center gap-3 border-b border-line-soft px-3 py-3">
          {avatar ? <img src={avatar} alt="" className="h-10 w-10 rounded-full object-cover" /> : <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-navy font-serif font-semibold text-ivory">{initialsOf(user.fullName)}</span>}
          <div className="min-w-0"><p className="truncate text-[13.5px] font-semibold text-ink">{user.fullName}</p><p className="truncate text-[12px] text-muted">{user.email}</p><p className="mt-1 flex items-center gap-1 text-[11px] text-success"><ShieldCheck className="h-3 w-3" aria-hidden />{user.emailVerified ? "E-mail verified" : "Verification pending"} · {ROLE_LABEL[user.role] ?? user.role}</p></div>
        </div>
        <Link to="/dashboard" role="menuitem" onClick={go} className="block rounded-[2px] px-3 py-2.5 text-[13px] hover:bg-ivory">Overview</Link>
        <Link to="/profile" role="menuitem" onClick={go} className="flex items-center gap-2 rounded-[2px] px-3 py-2.5 text-[13px] hover:bg-ivory"><UserRound className="h-4 w-4" aria-hidden />View profile</Link>
        <Link to="/profile#personal-information" role="menuitem" onClick={go} className="block rounded-[2px] px-3 py-2.5 text-[13px] hover:bg-ivory">Edit profile</Link>
        <Link to="/settings" role="menuitem" onClick={go} className="flex items-center gap-2 rounded-[2px] px-3 py-2.5 text-[13px] hover:bg-ivory"><Settings2 className="h-4 w-4" aria-hidden />Account settings</Link>
        <Link to="/settings#security" role="menuitem" onClick={go} className="block rounded-[2px] px-3 py-2.5 text-[13px] hover:bg-ivory">Security settings</Link>
        <Link to="/settings#privacy" role="menuitem" onClick={go} className="block rounded-[2px] px-3 py-2.5 text-[13px] hover:bg-ivory">Privacy preferences</Link>
        <Link to="/#faq" role="menuitem" onClick={go} className="block rounded-[2px] px-3 py-2.5 text-[13px] hover:bg-ivory">Help &amp; support</Link>
        {user.role === "super_admin" && <Link to="/workspace/admin" role="menuitem" onClick={go} className="block rounded-[2px] px-3 py-2.5 text-[13px] hover:bg-ivory">Platform overview</Link>}
        {actionError && <p role="alert" className="px-3 py-2 text-xs text-danger">{actionError}</p>}
        <button type="button" role="menuitem" disabled={actionBusy} onClick={() => void accountAction(true)} className="mt-1 w-full border-t border-line-soft px-3 py-2.5 text-left text-[13px] text-muted hover:bg-ivory disabled:opacity-60">Use another account</button>
        <button type="button" role="menuitem" disabled={actionBusy} onClick={() => void accountAction(false)} className="flex w-full items-center gap-2 px-3 py-2.5 text-left text-[13px] font-semibold text-walnut hover:bg-ivory disabled:opacity-60"><LogOut className="h-4 w-4" aria-hidden />Log out</button>
      </motion.div>}
    </AnimatePresence>
  </div>;
}
