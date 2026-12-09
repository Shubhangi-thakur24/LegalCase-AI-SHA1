import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { fetchVerifiedStatuteSection, type VerifiedStatuteSection } from "@/api/library";
import { LoadingState } from "@/components/ui/States";
import { useLanguage } from "@/services/preferences";

export default function LegalStatuteSectionPage() {
  const { actId = "", section = "" } = useParams();
  const [language] = useLanguage();
  const hindi = language === "hi";
  const [data, setData] = useState<VerifiedStatuteSection | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    setData(null);
    setError("");
    fetchVerifiedStatuteSection(actId, section).then((result) => active && setData(result)).catch((e: Error) => active && setError(e.message));
    return () => { active = false; };
  }, [actId, section]);

  if (error) return <main className="mx-auto max-w-3xl p-8"><p className="text-muted">{error}</p><Link to="/library" className="link-brass mt-4 inline-block">{hindi ? "विधिक पुस्तकालय पर लौटें" : "Back to Legal Library"}</Link></main>;
  if (!data) return <main className="mx-auto max-w-3xl p-8"><LoadingState label={hindi ? "धारा का सत्यापित पाठ लोड हो रहा है" : "Loading verified statute text"} detail={hindi ? "पुस्तकालय से अधिनियम, धारा और मूल स्रोत प्राप्त किए जा रहे हैं।" : "Retrieving the act, section text, and source record from the Legal Library."} /></main>;
  const textIsHindi = /[\u0900-\u097f]/.test(data.text);
  return (
    <main className="mx-auto max-w-3xl p-8">
      <Link to="/library" className="text-sm text-muted hover:text-ink">{hindi ? "विधिक पुस्तकालय" : "Legal Library"}</Link>
      <p className="mt-6 text-xs font-semibold uppercase tracking-widest text-brass">{data.corpus} · {hindi ? "सत्यापित अधिनियम" : "Verified statute"}</p>
      <h1 className="mt-2 font-serif text-3xl text-ink">{data.actTitle}</h1>
      <h2 className="mt-3 font-serif text-xl text-ink">{hindi ? "धारा" : "Section"} {data.sectionNumber}: {data.sectionTitle}</h2>
      <p className="mt-2 text-xs text-muted">{hindi ? "सत्यापन स्थिति" : "Verification"}: {data.verificationStatus}</p>
      <div lang={textIsHindi ? "hi" : "en"} className={`mt-6 whitespace-pre-wrap border-t border-line pt-6 font-serif text-base leading-8 text-ink ${textIsHindi ? "font-devanagari" : ""}`}>{data.text}</div>
      <a className="mt-6 inline-block text-sm text-brass underline" href={data.sourceUrl} target="_blank" rel="noreferrer">{hindi ? "मूल स्रोत रिकॉर्ड खोलें" : "Open original source record"} ↗</a>
    </main>
  );
}
