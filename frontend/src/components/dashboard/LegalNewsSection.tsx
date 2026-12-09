import { useCallback, useEffect, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { ArrowUpRight, ChevronLeft, ChevronRight, Copy, Landmark, Pause, Play, RefreshCw } from "lucide-react";
import { legalNewsApi, type LegalNewsResponse } from "@/api/legalNews";
import { useAuth } from "@/hooks/useAuth";
import { LoadingState, WorkingIndicator } from "@/components/ui/States";
import { nextNewsIndex, safeNewsImageUrl } from "@/utils/legalNewsCarousel";
import { singleFlight } from "@/utils/singleFlight";
import { useLanguage } from "@/services/preferences";

const REFRESH_MS = 5 * 60_000;
const CATEGORY_HI: Record<string, string> = {
  "Supreme Court": "सर्वोच्च न्यायालय",
  "High Courts": "उच्च न्यायालय",
  "Legislation & policy": "विधान और नीति",
};

export function LegalNewsSection() {
  const { user } = useAuth();
  const [language] = useLanguage();
  const hindi = language === "hi";
  const reduce = useReducedMotion();
  const [data, setData] = useState<LegalNewsResponse | null>(null);
  const [error, setError] = useState(false);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [index, setIndex] = useState(0);
  const [paused, setPaused] = useState(false);
  const [failedImage, setFailedImage] = useState<string | null>(null);
  const load = useCallback(singleFlight<void, [signal?: AbortSignal, retry?: boolean]>(async (signal, retry = false) => {
    try {
      const result = await legalNewsApi.latest(signal, retry);
      if (signal?.aborted) return;
      setData(result);
      setError(!result.items.length && result.status !== "refreshing");
    } catch { if (!signal?.aborted) setError(true); }
    finally { if (!signal?.aborted) setLoading(false); }
  }), []);

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    const timer = window.setInterval(() => void load(), data?.status === "refreshing" || (!data && !error) ? 2500 : REFRESH_MS);
    return () => { controller.abort(); window.clearInterval(timer); };
  }, [data, error, load]);

  const items = data?.items ?? [];
  const article = items[index];
  const imageUrl = safeNewsImageUrl(article?.imageUrl);
  useEffect(() => setIndex((current) => items.length ? current % items.length : 0), [items.length]);
  useEffect(() => setFailedImage(null), [article?.id]);
  useEffect(() => {
    if (paused || reduce || items.length < 2) return;
    const timer = window.setInterval(() => setIndex((current) => nextNewsIndex(current, items.length)), 8000);
    return () => window.clearInterval(timer);
  }, [items.length, paused, reduce]);

  const move = (direction: number) => setIndex((current) => nextNewsIndex(current, items.length, direction));
  const refresh = async () => {
    setRefreshing(true);
    try { await legalNewsApi.refresh(); await load(); }
    catch { setError(true); }
    finally { setRefreshing(false); }
  };

  return <section aria-labelledby="legal-news-heading" className="rounded-[6px] border border-line bg-paper p-3 shadow-paper sm:p-4" onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)} onFocus={() => setPaused(true)} onBlur={(event) => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setPaused(false); }}>
    <div className="mb-2 flex items-center justify-between gap-3">
      <div className="min-w-0"><p className="eyebrow">{hindi ? "भारत · न्यायालय · विधान" : "India · Courts · Legislation"}</p><h2 id="legal-news-heading" className="mt-0.5 truncate font-serif text-lg text-ink">{hindi ? "ताज़ा विधिक समाचार" : "Latest legal news"}</h2></div>
      <div className="flex shrink-0 items-center gap-1.5">
        {user?.role === "super_admin" && <button type="button" onClick={() => void refresh()} disabled={refreshing} aria-label={hindi ? "विधिक समाचार ताज़ा करें" : "Refresh legal news"} className="grid h-8 w-8 place-items-center rounded border border-line text-muted hover:text-ink disabled:opacity-50">{refreshing ? <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden /> : <RefreshCw className="h-3.5 w-3.5" aria-hidden />}</button>}
        {items.length > 1 && <>
          <button type="button" onClick={() => move(-1)} aria-label={hindi ? "पिछली खबर" : "Previous legal news story"} className="grid h-8 w-8 place-items-center rounded border border-line text-muted hover:text-ink"><ChevronLeft className="h-4 w-4" aria-hidden /></button>
          <button type="button" onClick={() => setPaused((value) => !value)} aria-label={paused ? (hindi ? "समाचार बदलना फिर शुरू करें" : "Resume automatic news rotation") : (hindi ? "समाचार बदलना रोकें" : "Pause automatic news rotation")} className="grid h-8 w-8 place-items-center rounded border border-line text-muted hover:text-ink">{paused ? <Play className="h-3.5 w-3.5" aria-hidden /> : <Pause className="h-3.5 w-3.5" aria-hidden />}</button>
          <button type="button" onClick={() => move(1)} aria-label={hindi ? "अगली खबर" : "Next legal news story"} className="grid h-8 w-8 place-items-center rounded border border-line text-muted hover:text-ink"><ChevronRight className="h-4 w-4" aria-hidden /></button>
        </>}
      </div>
    </div>
    {((loading && !data) || (!items.length && data?.status === "refreshing")) ? <LoadingState label={hindi ? "ताज़ा विधिक समाचार लोड हो रहा है" : "Loading legal news"} detail={hindi ? "न्यायालय और विधान के नवीन स्रोत जाँचे जा रहे हैं।" : "Checking current court and legislation sources."} compact /> : article ? <AnimatePresence mode="wait" initial={false}>
      <motion.article key={article.id} initial={reduce ? false : { opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={reduce ? undefined : { opacity: 0, y: -5 }} transition={{ duration: reduce ? 0 : 0.22 }} className="grid min-h-[148px] gap-3 sm:grid-cols-[minmax(150px,0.8fr)_2fr]">
        <div className="relative min-h-[110px] overflow-hidden rounded-[4px] bg-ivory sm:min-h-[148px]">
          {imageUrl && failedImage !== article.id ? <img src={imageUrl} alt={`News image for ${article.headline}`} loading="lazy" referrerPolicy="no-referrer" onError={() => setFailedImage(article.id)} className="absolute inset-0 h-full w-full object-cover" /> : <div aria-label="Story image unavailable" className="grid h-full min-h-[110px] place-items-center text-brass sm:min-h-[148px]"><Landmark className="h-10 w-10" aria-hidden /></div>}
        </div>
        <div className="flex min-w-0 flex-col justify-center">
          <div className="flex items-center gap-2 text-[10px] font-semibold uppercase tracking-wide text-walnut"><span>{hindi ? CATEGORY_HI[article.category] ?? article.category : article.category}</span><span aria-hidden>·</span><span>{article.publisher}</span></div>
          <h3 className="mt-1 line-clamp-2 font-serif text-lg font-semibold leading-snug text-ink sm:text-xl">{article.headline}</h3>
          <p className="mt-1 line-clamp-2 text-[12px] leading-relaxed text-muted">{article.summary || article.description || (hindi ? "पूरी रिपोर्ट के लिए मूल स्रोत खोलें।" : "Open the original source for the full report.")}</p>
          <div className="mt-2 flex items-center justify-between gap-3">
            <a href={article.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-xs font-semibold text-walnut hover:text-brass">{hindi ? "स्रोत खोलें" : "Read source"} <ArrowUpRight className="h-3 w-3" aria-hidden /></a>
            <button type="button" title="Copy source link" aria-label={`Copy link to ${article.headline}`} onClick={() => void navigator.clipboard?.writeText(article.url)} className="rounded p-1 text-muted hover:bg-ivory hover:text-ink"><Copy className="h-3.5 w-3.5" aria-hidden /></button>
          </div>
        </div>
      </motion.article>
    </AnimatePresence> : error ? <div role="alert" className="flex items-center justify-between gap-3 py-3 text-sm text-muted"><span>{hindi ? "अभी समाचार उपलब्ध नहीं हैं। स्रोतों को फिर से जाँचने के लिए पुनः प्रयास करें।" : "No legal news stories are available right now. Retry to check the sources again."}</span><button type="button" onClick={() => { setLoading(true); void load(undefined, true); }} disabled={loading} className="rounded border border-line px-3 py-1.5 font-medium text-walnut disabled:opacity-50">{hindi ? "पुनः प्रयास" : "Retry"}</button></div> : <WorkingIndicator label={hindi ? "विधिक समाचार अपडेट हो रहे हैं" : "Updating legal news"} />}
    {article && (refreshing || data?.status === "refreshing") && <div className="mt-2 flex items-center gap-2 text-xs text-muted"><WorkingIndicator label={hindi ? "विधिक समाचार अपडेट हो रहे हैं" : "Updating legal news"} size="xs" /><span>{hindi ? "नए समाचार खोजे जा रहे हैं; तब तक सहेजे गए अपडेट दिख रहे हैं।" : "Showing saved updates while current stories are fetched."}</span></div>}
    {article && (error || data?.status === "unavailable") && <div role="status" className="mt-2 flex items-center justify-between gap-3 text-xs text-muted"><span>{hindi ? "सहेजे गए अपडेट दिख रहे हैं; नवीनतम अपडेट विफल हुआ।" : "Showing saved updates; the latest refresh failed."}</span><button type="button" onClick={() => { setLoading(true); void load(undefined, true); }} disabled={loading} className="rounded border border-line px-2 py-1 font-medium text-walnut disabled:opacity-50">{hindi ? "पुनः प्रयास" : "Retry"}</button></div>}
  </section>;
}
