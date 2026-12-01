import React from "react";
import { LegalCatalogItem } from "../../api/library";

interface LegalLibraryAgenticProps {
  items: LegalCatalogItem[];
  onExploreKnowledgeGraph?: (item: LegalCatalogItem) => void;
  onImportDocument?: (item: LegalCatalogItem) => void;
}

export const LegalLibraryAgentic: React.FC<LegalLibraryAgenticProps> = ({
  items,
  onExploreKnowledgeGraph,
  onImportDocument,
}) => {
  return (
    <div className="space-y-4">
      {items.map((item) => (
        <div key={item.doc_id} className="paper-sheet p-4 rounded border">
          <h3 className="font-serif text-[18px] leading-snug text-ink">
            {item.source_url ? (
              <a
                href={item.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-brass underline hover:text-navy"
              >
                {item.title}
              </a>
            ) : (
              item.title
            )}
          </h3>
          <p className="mt-2 text-[12px] text-muted">
            {item.category} · {item.court_or_authority}
          </p>
          {item.source_url && (
            <a
              href={item.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-2 text-[11px] font-medium text-brass underline"
              title="Open official document"
            >
              📖 Official source
            </a>
          )}
          {onImportDocument && (
            <button
              onClick={() => onImportDocument(item)}
              className="mt-3 text-[11px] px-2 py-1 border border-line rounded bg-paper text-ink/80"
              title="Import this document into your case"
            >
              Import
            </button>
          )}
          {onExploreKnowledgeGraph && (
            <button
              onClick={() => onExploreKnowledgeGraph(item)}
              className="mt-2 text-[11px] px-2 py-1 border border-line rounded bg-paper text-ink/80"
              title="Explore in Knowledge Graph"
            >
              KG
            </button>
          )}
        </div>
      ))}
    </div>
  );
};