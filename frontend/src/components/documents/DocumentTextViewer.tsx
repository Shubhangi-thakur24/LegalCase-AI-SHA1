import { useEffect, useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import type { DocumentDetail } from "@/api/types";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/States";

/** Renders one backend-provided page at a time to keep large documents responsive. */
export function DocumentTextViewer({ document }: { document: DocumentDetail }) {
  const [pageIndex, setPageIndex] = useState(0);
  const pages = document.pagesText ?? [];

  useEffect(() => {
    setPageIndex((current) => Math.min(current, Math.max(0, pages.length - 1)));
  }, [pages.length]);

  if (pages.length > 0) {
    const current = pages[pageIndex];
    return (
      <section className="paper-sheet overflow-hidden" aria-labelledby="extracted-text-heading">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-ivory px-4 py-2.5 sm:px-6">
          <div>
            <p id="extracted-text-heading" className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted">Extracted text</p>
            <p className="mt-0.5 text-[11.5px] text-muted">Page context supplied by the document service</p>
          </div>
          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="sm"
              iconOnly
              aria-label="Previous extracted page"
              disabled={pageIndex === 0}
              onClick={() => setPageIndex((currentIndex) => Math.max(0, currentIndex - 1))}
            >
              <ChevronLeft className="h-4 w-4" aria-hidden />
            </Button>
            <span className="min-w-[92px] text-center font-serif text-[13px] italic text-ink">
              Page {current.page}
              <span className="sr-only">, item {pageIndex + 1} of {pages.length}</span>
            </span>
            <Button
              variant="ghost"
              size="sm"
              iconOnly
              aria-label="Next extracted page"
              disabled={pageIndex >= pages.length - 1}
              onClick={() => setPageIndex((currentIndex) => Math.min(pages.length - 1, currentIndex + 1))}
            >
              <ChevronRight className="h-4 w-4" aria-hidden />
            </Button>
          </div>
        </header>

        <div className="grid max-h-[72vh] grid-cols-[42px_minmax(0,1fr)] overflow-y-auto sm:grid-cols-[62px_minmax(0,1fr)]">
          <div className="border-r border-line-soft bg-ivory/60 px-2 py-7 text-center font-serif text-[12px] italic text-muted/80">
            {current.page}
          </div>
          <p className="min-w-0 whitespace-pre-wrap break-words px-5 py-7 font-serif text-[16px] leading-[1.85] text-ink/90 sm:px-8 sm:text-[17px]">
            {current.text}
          </p>
        </div>
      </section>
    );
  }

  if (document.extractedText?.trim()) {
    return (
      <section className="paper-sheet overflow-hidden" aria-labelledby="extracted-text-heading">
        <header className="border-b border-line bg-ivory px-4 py-2.5 sm:px-6">
          <p id="extracted-text-heading" className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted">Extracted text</p>
          <p className="mt-0.5 text-[11.5px] text-muted">Continuous text; page boundaries were not supplied</p>
        </header>
        <p className="max-h-[72vh] min-w-0 overflow-y-auto whitespace-pre-wrap break-words px-5 py-7 font-serif text-[16px] leading-[1.85] text-ink/90 sm:px-8 sm:text-[17px]">
          {document.extractedText}
        </p>
      </section>
    );
  }

  return (
    <section className="paper-sheet px-5 py-8 sm:px-8" aria-labelledby="extracted-text-heading">
      <h2 id="extracted-text-heading" className="sr-only">Extracted text</h2>
      <EmptyState
        compact
        title="No extracted text"
        description={
          document.status === "queued" || document.status === "processing"
            ? "No extracted text is available yet."
            : "The document service did not provide extracted text for this document."
        }
      />
    </section>
  );
}