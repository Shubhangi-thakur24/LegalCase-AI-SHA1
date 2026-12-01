import { useCallback, useEffect, useState } from "react";
import { ArrowUpRight, Copy, RefreshCw } from "lucide-react";
import { legalNewsApi, type LegalNewsResponse } from "@/api/legalNews";
import { useAuth } from "@/hooks/useAuth";

const dateLabel = (value: string | null) => value ? new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value)) : "Date unavailable";

export function LegalNewsSection() {
  const { user } = useAuth();
  const [data, setData] = useState<LegalNewsResponse | null>(null);
  const [error, setError] = useState(false);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [category, setCategory] = useState("All updates");
  const load = useCallback(async (signal?: AbortSignal) => {
    try { const next = await legalNewsApi.latest(signal); setData(next); setError(false); }
    catch { if (!signal?.aborted) setError(true); }
    finally { if (!signal?.aborted) setLoading(false); }
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    const timer = window.setInterval(() => void load(), 60_000);
    return () => { controller.abort(); window.clearInterval(timer); };
  }, [load]);
  const categories = ["All updates", ...new Set(data?.items.map((item) => item.category) ?? [])];
  const items = (data?.items ?? []).filter((item) => category === "All updates" || item.category === category);
  const refresh = async () => {
    setRefreshing(true);
    try { await legalNewsApi.refresh(); await load(); }
    catch { setError(true); }
    finally { setRefreshing(false); }
  };

  return <section aria-labelledby="legal-news-heading" className="border-t border-line pt-8">
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div><p className="eyebrow">India · Courts · Legislation</p><h2 id="legal-news-heading" className="mt-1 font-serif text-2xl text-ink">Latest Indian Legal &amp; Judiciary Updates</h2><p className="mt-1 text-sm text-muted">Recent developments from legal and official sources.</p></div>
      <div className="flex items-center gap-3 text-xs text-muted">
        <span>{data?.lastUpdated ? `Last updated ${dateLabel(data.lastUpdated)}` : data?.status === "refreshing" ? "Refreshing news…" : "Refresh time unavailable"}</span>
        {user?.role === "super_admin" && <button type="button" onClick={refresh} disabled={refreshing} className="inline-flex items-center gap-1.5 rounded border border-line bg-paper px-2.5 py-1.5 font-medium text-ink hover:border-brass disabled:opacity-50"><RefreshCw className={`h-3.5 w-3.5 ${refreshing ? "animate-spin motion-reduce:animate-none" : ""}`} aria-hidden />Refresh</button>}
      </div>
    </div>
    {categories.length > 1 && <div className="mt-4 flex gap-2 overflow-x-auto pb-1" role="group" aria-label="Filter news by category">{categories.map((item) => <button key={item} type="button" aria-pressed={category === item} onClick={() => setCategory(item)} className={`shrink-0 rounded-full border px-3 py-1 text-xs transition-colors ${category === item ? "border-navy bg-navy text-ivory" : "border-line bg-paper text-ink hover:border-brass"}`}>{item}</button>)}</div>}
    {loading && !data && <div className="mt-4 grid gap-3 md:grid-cols-3" aria-label="Loading legal news">{[1,2,3].map((n) => <div key={n} className="h-44 animate-pulse motion-reduce:animate-none rounded border border-line bg-paper" />)}</div>}
    {error && <p role="status" className="mt-4 rounded border border-line bg-paper px-4 py-3 text-sm text-muted">News service is temporarily unavailable. {data?.items.length ? "Showing the last cached updates." : "Please check back later."}</p>}
    {!loading && !items.length && <p className="mt-4 rounded border border-line bg-paper px-4 py-6 text-sm text-muted">{data?.items.length ? "No updates match this category." : "No cached legal updates are available yet."}</p>}
    {items.length > 0 && <div className="mt-4 grid gap-3 md:grid-cols-2 xl:grid-cols-3">{items.slice(0, 6).map((item) => <article key={item.id} className="flex min-h-48 flex-col rounded border border-line bg-paper p-4 transition-colors hover:border-brass/70">
      <div className="flex items-center justify-between gap-3"><span className="rounded-sm border border-line-soft bg-ivory px-2 py-1 text-[10px] font-semibold uppercase tracking-wide text-walnut">{item.category}</span><span className="text-[10px] uppercase tracking-wide text-muted">{item.sourceType === "official" ? "Official source" : item.publisher}</span></div>
      <h3 className="mt-3 font-serif text-lg leading-snug text-ink">{item.headline}</h3>
      <p className="mt-1 text-[11px] text-muted">{item.publisher} · {dateLabel(item.publishedAt)}</p>
      <p className="mt-3 line-clamp-3 text-[13px] leading-relaxed text-ink/80">{item.summary || item.description || "No source description was provided."}{item.summary && <span className="ml-1 text-[10px] font-semibold uppercase tracking-wide text-brass">AI summary</span>}</p>
      {item.whyItMatters && <p className="mt-2 line-clamp-2 text-xs text-muted"><strong className="text-ink">Why it matters:</strong> {item.whyItMatters}</p>}
      <div className="mt-auto flex items-center justify-between gap-3 pt-4"><a href={item.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-xs font-semibold text-walnut hover:text-brass">Read original source <ArrowUpRight className="h-3 w-3" aria-hidden /></a><button type="button" title="Copy source link" aria-label={`Copy link to ${item.headline}`} onClick={() => void navigator.clipboard?.writeText(item.url)} className="rounded p-1.5 text-muted hover:bg-ivory hover:text-ink"><Copy className="h-3.5 w-3.5" aria-hidden /></button></div>
    </article>)}</div>}
  </section>;
}
