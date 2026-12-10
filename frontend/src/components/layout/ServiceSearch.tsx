import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { useNavigate } from "react-router-dom";
import { Search, X } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { findServices } from "./serviceRegistry";

export function ServiceSearch({ onClose }: { onClose: () => void }) {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const services = useMemo(() => findServices(query, user?.role === "super_admin"), [query, user?.role]);
  const recent = useMemo(() => {
    try { return JSON.parse(localStorage.getItem("legalcase_recent_destinations") || "[]") as string[]; } catch { return []; }
  }, []);
  const orderedServices = useMemo(() => {
    if (query || !recent.length) return services;
    return [...services].sort((left, right) => recent.indexOf(left.id) - recent.indexOf(right.id));
  }, [query, recent, services]);
  useEffect(() => { input.current?.focus(); }, []);
  useEffect(() => setActive(0), [query]);
  const open = (service: (typeof services)[number]) => {
    const next = [service.id, ...recent.filter((id) => id !== service.id)].slice(0, 5);
    localStorage.setItem("legalcase_recent_destinations", JSON.stringify(next));
    navigate(service.to);
    onClose();
  };
  const keyDown = (event: KeyboardEvent) => {
    if (event.key === "Escape") onClose();
    if (event.key === "ArrowDown" && orderedServices.length) { event.preventDefault(); setActive((value) => (value + 1) % orderedServices.length); }
    if (event.key === "ArrowUp" && orderedServices.length) { event.preventDefault(); setActive((value) => (value - 1 + orderedServices.length) % orderedServices.length); }
    if (event.key === "Enter" && orderedServices[active]) { event.preventDefault(); open(orderedServices[active]); }
  };
  const highlight = (label: string) => {
    const match = query.trim() && label.toLowerCase().indexOf(query.trim().toLowerCase());
    return typeof match === "number" && match >= 0 ? <>{label.slice(0, match)}<mark className="bg-brass/20 text-ink">{label.slice(match, match + query.trim().length)}</mark>{label.slice(match + query.trim().length)}</> : label;
  };

  return <div className="lc-backdrop fixed inset-0 z-[80] bg-courtroom/35 p-3 pt-[12vh] backdrop-blur-[2px]" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
    <section role="dialog" aria-modal="true" aria-label="Search services" onKeyDown={keyDown} className="lc-dialog mx-auto w-full max-w-xl overflow-hidden rounded-md border border-line bg-paper shadow-paper-lg">
      <div className="flex items-center gap-3 border-b border-line px-4"><Search className="h-4 w-4 text-muted" aria-hidden /><input ref={input} value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search services, tools and workspace..." aria-label="Search services and tools" className="h-14 min-w-0 flex-1 bg-transparent text-sm outline-none placeholder:text-muted" /><button type="button" onClick={onClose} aria-label="Close search" className="rounded p-1 text-muted hover:bg-ivory"><X className="h-4 w-4" /></button></div>
      {!query && recent.length > 0 && <p className="px-4 pt-3 text-[10px] font-semibold uppercase tracking-widest text-muted">Recent destinations</p>}
      <ul role="listbox" aria-label="Services" className="max-h-[min(60vh,28rem)] overflow-y-auto p-2">
        {orderedServices.map((service, index) => { const Icon = service.Icon; return <li key={service.id}><button type="button" role="option" aria-selected={active === index} onMouseEnter={() => setActive(index)} onClick={() => open(service)} className={`flex w-full items-center gap-3 rounded px-3 py-2.5 text-left ${active === index ? "bg-ivory" : "hover:bg-ivory/70"}`}><Icon className="h-4 w-4 shrink-0 text-brass" aria-hidden /><span className="min-w-0 flex-1"><span className="block text-[13px] font-medium text-ink">{highlight(service.name)}</span><span className="block truncate text-[11.5px] text-muted">{service.description}</span></span><kbd className="hidden rounded border border-line px-1.5 py-0.5 text-[10px] text-muted sm:block">↵</kbd></button></li>; })}
        {orderedServices.length === 0 && <li className="px-3 py-8 text-center text-sm text-muted">No services found for “{query}”.</li>}
      </ul>
      <div className="flex justify-between border-t border-line-soft px-4 py-2 text-[10.5px] text-muted"><span>↑↓ to navigate · Enter to open</span><span>Esc to close</span></div>
    </section>
  </div>;
}
