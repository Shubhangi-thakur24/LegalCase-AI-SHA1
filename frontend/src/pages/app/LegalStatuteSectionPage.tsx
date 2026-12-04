import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { fetchVerifiedStatuteSection, type VerifiedStatuteSection } from "@/api/library";
import { LoadingState } from "@/components/ui/States";

export default function LegalStatuteSectionPage() {
  const { actId = "", section = "" } = useParams();
  const [data, setData] = useState<VerifiedStatuteSection | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    fetchVerifiedStatuteSection(actId, section).then((result) => active && setData(result)).catch((e: Error) => active && setError(e.message));
    return () => { active = false; };
  }, [actId, section]);

  if (error) return <main className="mx-auto max-w-3xl p-8"><p className="text-muted">{error}</p><Link to="/library" className="link-brass mt-4 inline-block">Back to Legal Library</Link></main>;
  if (!data) return <main className="mx-auto max-w-3xl p-8"><LoadingState label="Loading statute section" /></main>;
  return (
    <main className="mx-auto max-w-3xl p-8">
      <Link to="/library" className="text-sm text-muted hover:text-ink">Legal Library</Link>
      <p className="mt-6 text-xs font-semibold uppercase tracking-widest text-brass">{data.corpus} · Verified statute</p>
      <h1 className="mt-2 font-serif text-3xl text-ink">{data.actTitle}</h1>
      <h2 className="mt-3 font-serif text-xl text-ink">Section {data.sectionNumber}: {data.sectionTitle}</h2>
      <div className="mt-6 whitespace-pre-wrap border-t border-line pt-6 font-serif text-base leading-8 text-ink">{data.text}</div>
      <a className="mt-6 inline-block text-sm text-brass underline" href={data.sourceUrl} target="_blank" rel="noreferrer">Open source record ↗</a>
    </main>
  );
}
