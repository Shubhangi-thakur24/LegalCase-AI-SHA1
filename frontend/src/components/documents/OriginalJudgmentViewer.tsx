import { useEffect, useRef, useState, useCallback } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  Search,
  X,
  Download,
  ExternalLink,
  FileText,
  Loader2,
  AlertCircle,
} from 'lucide-react';
import type { DocumentDetail } from '@/api/types';
import { documentsApi } from '@/api/documents';
import { tokenStorage } from '@/services/tokenStorage';
import { Button } from '@/components/ui/Button';

interface OriginalJudgmentViewerProps {
  document?: DocumentDetail | null;
  caseId: string;
  sourceUrl?: string | null;
  citation?: string | null;
}

export function OriginalJudgmentViewer({
  document,
  caseId,
  sourceUrl,
  citation,
}: OriginalJudgmentViewerProps) {
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(0);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<Array<{ page: number; matches: number }>>([]);
  const [currentSearchIndex, setCurrentSearchIndex] = useState(-1);
  const [showSearch, setShowSearch] = useState(false);
  const [downloadUrl, setDownloadUrl] = useState<string | null>(null);
  const [plainTextBody, setPlainTextBody] = useState<string | null>(null);

  const pdfViewerRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const pdfDocRef = useRef<any>(null);
  const iframeRef = useRef<HTMLIFrameElement>(null);

  const isPdf = document?.type?.toLowerCase().includes('pdf') || document?.name?.toLowerCase().endsWith('.pdf');
  const isHtml = document?.type?.toLowerCase().includes('html') || document?.name?.toLowerCase().endsWith('.html') || document?.name?.toLowerCase().endsWith('.htm');
  const isText = document?.type?.toLowerCase().includes('text') || document?.name?.toLowerCase().endsWith('.txt');

  const fetchDocumentUrl = useCallback(async () => {
    if (!document) return;
    try {
      const url = await documentsApi.getViewUrl(caseId, document.id);
      return url;
    } catch {
      return null;
    }
  }, [document, caseId]);

  const loadPdf = useCallback(async (url: string) => {
    try {
      setIsLoading(true);
      const pdfjsLib = await import('pdfjs-dist');
      pdfjsLib.GlobalWorkerOptions.workerSrc = '//cdnjs.cloudflare.com/ajax/libs/pdf.js/' + pdfjsLib.version + '/pdf.worker.min.mjs';

      const loadingTask = pdfjsLib.getDocument({ url });
      const pdfDoc = await loadingTask.promise;
      pdfDocRef.current = pdfDoc;
      setTotalPages(pdfDoc.numPages);

      await renderPage(currentPage);
      setIsLoading(false);
    } catch (err) {
      setError('Failed to load PDF document');
      setIsLoading(false);
      console.error('PDF loading error:', err);
    }
  }, [currentPage]);

  const renderPage = useCallback(async (pageNum: number) => {
    if (!pdfDocRef.current || !canvasRef.current) return;

    try {
      const page = await pdfDocRef.current.getPage(pageNum);
      const viewport = page.getViewport({ scale: 1.5 });

      const canvas = canvasRef.current;
      const context = canvas.getContext('2d');
      if (!context) return;

      canvas.height = viewport.height;
      canvas.width = viewport.width;

      const renderContext = {
        canvasContext: context,
        viewport: viewport,
      };

      await page.render(renderContext).promise;

      if (searchQuery.trim()) {
        await highlightSearchTerm(page, pageNum);
      }
    } catch (err) {
      console.error('Page rendering error:', err);
    }
  }, [searchQuery]);

  const highlightSearchTerm = useCallback(async (page: any, pageNum: number) => {
    if (!searchQuery.trim()) return;

    try {
      const textContent = await page.getTextContent();
      const text = textContent.items.map((item: any) => item.str).join(' ');
      const regex = new RegExp(searchQuery, 'gi');
      const matches = text.match(regex);

      if (matches) {
        setSearchResults((prev) => {
          const existing = prev.find((r) => r.page === pageNum);
          if (existing) {
            return prev.map((r) => (r.page === pageNum ? { ...r, matches: matches.length } : r));
          }
          return [...prev, { page: pageNum, matches: matches.length }];
        });
      }
    } catch (err) {
      console.error('Search highlighting error:', err);
    }
  }, [searchQuery]);

  const searchPdf = useCallback(async () => {
    if (!pdfDocRef.current || !searchQuery.trim()) return;

    setSearchResults([]);
    for (let i = 1; i <= totalPages; i++) {
      try {
        const page = await pdfDocRef.current.getPage(i);
        const textContent = await page.getTextContent();
        const text = textContent.items.map((item: any) => item.str).join(' ');
        const regex = new RegExp(searchQuery, 'gi');
        const matches = text.match(regex);

        if (matches) {
          setSearchResults((prev) => [...prev, { page: i, matches: matches.length }]);
        }
      } catch (err) {
        console.error('Search error on page ' + i + ':', err);
      }
    }
    if (searchResults.length > 0) {
      setCurrentSearchIndex(0);
      goToSearchResult(0);
    }
  }, [searchQuery, totalPages, searchResults]);

  const goToSearchResult = useCallback((index: number) => {
    if (index < 0 || index >= searchResults.length) return;
    const result = searchResults[index];
    setCurrentSearchIndex(index);
    setCurrentPage(result.page);
  }, [searchResults]);

  const goToPage = useCallback((pageNum: number) => {
    if (pageNum < 1 || pageNum > totalPages) return;
    setCurrentPage(pageNum);
  }, [totalPages]);

  const handleDownload = async () => {
    if (!document) return;
    try {
      const url = await fetchDocumentUrl();
      if (url) {
        const link = globalThis.document.createElement('a');
        link.href = url;
        link.download = document.name;
        link.click();
      }
    } catch (err) {
      console.error('Download error:', err);
    }
  };

  const handleSourceUrlClick = () => {
    if (sourceUrl) {
      window.open(sourceUrl, '_blank', 'noopener,noreferrer');
    }
  };

  useEffect(() => {
    if (!document) {
      setIsLoading(false);
      return;
    }

    let revokedUrl: string | null = null;
    let cancelled = false;

    const initViewer = async () => {
      setError(null);
      setPlainTextBody(null);
      setIsLoading(true);
      const fallbackText =
        document.extractedText ||
        (document.pagesText && document.pagesText.length > 0
          ? document.pagesText.map((p) => p.text).filter(Boolean).join('\n\n')
          : null);

      const url = await fetchDocumentUrl();
      if (!url) {
        if (fallbackText) {
          if (!cancelled) {
            setPlainTextBody(fallbackText);
            setIsLoading(false);
          }
          return;
        }
        if (!cancelled) {
          setError('Unable to generate document URL');
          setIsLoading(false);
        }
        return;
      }

      try {
        const token = tokenStorage.get();
        const res = await fetch(url, {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
          credentials: 'include',
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);

        if (isText) {
          const txt = await res.text();
          if (!cancelled) {
            setPlainTextBody(txt || fallbackText || '');
            setDownloadUrl(url);
            setIsLoading(false);
          }
          return;
        }

        const blob = await res.blob();
        const blobUrl = URL.createObjectURL(blob);
        revokedUrl = blobUrl;
        if (cancelled) return;
        setDownloadUrl(blobUrl);

        if (isPdf) {
          await loadPdf(blobUrl);
        } else if (isHtml) {
          setIsLoading(false);
        } else if (fallbackText) {
          setPlainTextBody(fallbackText);
          setIsLoading(false);
        } else {
          const txt = await blob.text();
          setPlainTextBody(txt || null);
          setIsLoading(false);
        }
      } catch {
        if (fallbackText && !cancelled) {
          setPlainTextBody(fallbackText);
          setIsLoading(false);
        } else if (!cancelled) {
          setError('Original file could not be loaded.');
          setIsLoading(false);
        }
      }
    };

    void initViewer();
    return () => {
      cancelled = true;
      if (revokedUrl) URL.revokeObjectURL(revokedUrl);
    };
  }, [document, caseId, fetchDocumentUrl, isPdf, isHtml, isText, loadPdf]);

  useEffect(() => {
    if (isPdf && pdfDocRef.current) {
      renderPage(currentPage);
    }
  }, [currentPage, isPdf, renderPage]);

  useEffect(() => {
    if (searchQuery.trim()) {
      const timer = setTimeout(() => {
        if (isPdf) {
          searchPdf();
        }
      }, 300);
      return () => clearTimeout(timer);
    }
  }, [searchQuery, isPdf, searchPdf]);

  if (!document) {
    return (
      <div className='paper-sheet px-5 py-8 sm:px-8' aria-labelledby='viewer-heading'>
        <h2 id='viewer-heading' className='sr-only'>Original judgment viewer</h2>
        <div className='flex items-center justify-center h-[72vh]'>
          <div className='text-center text-muted'>
            <Loader2 className='h-8 w-8 animate-spin mx-auto mb-3' aria-hidden />
            <p role="status">Preparing document viewer…</p>
          </div>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className='paper-sheet px-5 py-8 sm:px-8' aria-labelledby='viewer-heading'>
        <h2 id='viewer-heading' className='sr-only'>Original judgment viewer</h2>
        <div className='flex items-center justify-center h-[72vh]'>
          <div className='text-center text-muted'>
            <AlertCircle className='h-8 w-8 mx-auto mb-3 text-warning' aria-hidden />
            <p className='text-ink'>{error}</p>
            {downloadUrl && (
              <Button variant='secondary' size='sm' className='mt-3' onClick={handleDownload} leadingIcon={<Download className='h-3.5 w-3.5' aria-hidden />}>
                Download instead
              </Button>
            )}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className='paper-sheet overflow-hidden' aria-labelledby='viewer-heading'>
      <header className='flex flex-wrap items-center justify-between gap-3 border-b border-line bg-ivory px-4 py-2.5 sm:px-6'>
        <div className='flex items-center gap-4'>
          <p id='viewer-heading' className='text-[10px] font-semibold uppercase tracking-[0.16em] text-muted'>
            Original judgment
          </p>
          <span className='inline-flex items-center gap-1.5 px-2.5 py-1 text-[11px] font-medium rounded-full bg-green-100 text-green-800'>
            <FileText className='h-3 w-3' aria-hidden />
            {isPdf ? 'PDF' : isHtml ? 'HTML' : 'Document'}
          </span>
        </div>

        <div className='flex items-center gap-2'>
          {isPdf && (
            <div className='relative'>
              <Button
                variant='ghost'
                size='sm'
                onClick={() => setShowSearch(!showSearch)}
                aria-label={showSearch ? 'Hide search' : 'Search in document'}
                leadingIcon={<Search className='h-3.5 w-3.5' aria-hidden />}
              >
                {showSearch ? 'Hide' : 'Search'}
              </Button>
              {showSearch && (
                <div className='absolute right-0 top-full mt-1 z-10 flex items-center gap-2 bg-white border border-line rounded-lg shadow-lg p-2'>
                  <input
                    type='text'
                    placeholder='Search in document...'
                    value={searchQuery}
                    onChange={(e: React.ChangeEvent<HTMLInputElement>) => setSearchQuery(e.target.value)}
                    className='w-[200px] px-2 py-1 border border-line rounded text-sm'
                    onKeyDown={(e: React.KeyboardEvent<HTMLInputElement>) => e.key === 'Enter' && searchPdf()}
                  />
                  {searchResults.length > 0 && (
                    <>
                      <span className='text-[12px] text-muted'>
                        {currentSearchIndex + 1} / {searchResults.length}
                      </span>
                      <Button
                        variant='ghost'
                        size='sm'
                        iconOnly
                        aria-label='Previous match'
                        disabled={currentSearchIndex <= 0}
                        onClick={() => goToSearchResult(currentSearchIndex - 1)}
                      >
                        <ChevronLeft className='h-3.5 w-3.5' aria-hidden />
                      </Button>
                      <Button
                        variant='ghost'
                        size='sm'
                        iconOnly
                        aria-label='Next match'
                        disabled={currentSearchIndex >= searchResults.length - 1}
                        onClick={() => goToSearchResult(currentSearchIndex + 1)}
                      >
                        <ChevronRight className='h-3.5 w-3.5' aria-hidden />
                      </Button>
                    </>
                  )}
                  <Button
                    variant='ghost'
                    size='sm'
                    iconOnly
                    onClick={() => {
                      setSearchQuery('');
                      setSearchResults([]);
                      setCurrentSearchIndex(-1);
                    }}
                    aria-label='Clear search'
                  >
                    <X className='h-3.5 w-3.5' aria-hidden />
                  </Button>
                </div>
              )}
            </div>
          )}

          {isPdf && totalPages > 0 && (
            <div className='flex items-center gap-2'>
              <Button
                variant='ghost'
                size='sm'
                iconOnly
                aria-label='Previous page'
                disabled={currentPage <= 1}
                onClick={() => goToPage(currentPage - 1)}
              >
                <ChevronLeft className='h-4 w-4' aria-hidden />
              </Button>
              <span className='min-w-[92px] text-center font-serif text-[13px] italic text-ink'>
                Page {currentPage} of {totalPages}
              </span>
              <Button
                variant='ghost'
                size='sm'
                iconOnly
                aria-label='Next page'
                disabled={currentPage >= totalPages}
                onClick={() => goToPage(currentPage + 1)}
              >
                <ChevronRight className='h-4 w-4' aria-hidden />
              </Button>
            </div>
          )}

          <Button variant='secondary' size='sm' onClick={handleDownload} leadingIcon={<Download className='h-3.5 w-3.5' aria-hidden />}>
            Download
          </Button>

          {sourceUrl && (
            <Button variant='secondary' size='sm' onClick={handleSourceUrlClick} leadingIcon={<ExternalLink className='h-3.5 w-3.5' aria-hidden />}>
              View Source
            </Button>
          )}
        </div>
      </header>

      <div className='relative h-[72vh] overflow-auto'>
        {isPdf && (
          <div ref={pdfViewerRef} className='flex justify-center p-4'>
            <canvas ref={canvasRef} className='shadow-lg' />
          </div>
        )}

        {isHtml && downloadUrl && (
          <iframe
            ref={iframeRef}
            src={downloadUrl}
            className='w-full h-full border-0'
            title={document.name}
            sandbox='allow-same-origin allow-scripts'
          />
        )}

        {!isPdf && !isHtml && (plainTextBody !== null ? (
          <div className='h-full overflow-y-auto bg-paper p-6 sm:p-10'>
            <article className='mx-auto max-w-3xl whitespace-pre-wrap font-serif text-[15.5px] leading-[1.8] text-ink'>
              {plainTextBody}
            </article>
          </div>
        ) : (
          <div className='flex items-center justify-center h-full text-center text-muted p-8'>
            <FileText className='h-12 w-12 mx-auto mb-4 text-muted/40' aria-hidden />
            <p className='text-ink'>Preview not available for this document type</p>
            <p className='text-sm mt-1'>Use the Download button to view the original file</p>
          </div>
        ))}

        {isLoading && (
          <div className='absolute inset-0 flex items-center justify-center bg-white/80 z-10'>
            <Loader2 className='h-8 w-8 animate-spin text-primary' aria-hidden />
          </div>
        )}
      </div>

      {(citation || sourceUrl) && (
        <footer className='border-t border-line bg-ivory/50 px-4 py-3 sm:px-6'>
          <div className='flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between'>
            <div className='text-[12px] text-muted'>
              {citation && (
                <>
                  <span className='font-medium'>Citation: </span>
                  <span>{citation}</span>
                </>
              )}
            </div>
            {sourceUrl && (
              <a
                href={sourceUrl}
                target='_blank'
                rel='noopener noreferrer'
                className='inline-flex items-center gap-1.5 text-[12px] font-medium text-primary hover:underline'
              >
                <ExternalLink className='h-3.5 w-3.5' aria-hidden />
                Original source
              </a>
            )}
          </div>
        </footer>
      )}
    </div>
  );
}
