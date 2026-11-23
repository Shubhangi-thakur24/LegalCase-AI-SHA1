import React, { useCallback, useEffect, useState } from "react";
import { LegalCatalogItem, searchOpenLawCatalog } from "../../api/library";
import { LegalCatalogBrowser } from "../../components/library/LegalCatalogBrowser";
import { LegalDocumentReader } from "../../components/library/LegalDocumentReader";

export const LegalLibraryPage: React.FC = () => {
  const [query, setQuery] = useState<string>("");
  const [selectedCategory, setSelectedCategory] = useState<string>("all");
  const [selectedCourt, setSelectedCourt] = useState<string>("");
  const [items, setItems] = useState<LegalCatalogItem[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [activeReaderItem, setActiveReaderItem] = useState<LegalCatalogItem | null>(null);

  const loadCatalog = useCallback(async () => {
    setLoading(true);
    try {
      const res = await searchOpenLawCatalog(query, {
        category: selectedCategory,
        court: selectedCourt || undefined,
        limit: 24,
      });
      setItems(res.items);
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, [query, selectedCategory, selectedCourt]);

  useEffect(() => {
    loadCatalog();
  }, [loadCatalog]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    loadCatalog();
  };

  const handleExploreKnowledgeGraph = (item: LegalCatalogItem) => {
    const focusParam = encodeURIComponent(item.neutral_citation || item.doc_id);
    window.location.href = `/app/knowledge-graph?focus=${focusParam}`;
  };

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6 lg:px-8">
      <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Indian Primary Legal Library
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Central & State Bare Acts, Supreme Court, 25 High Courts, and Tribunals (CC BY 4.0) —
            read, highlight, attach margin notes & exhibits, or inspect citations in the Knowledge Graph.
          </p>
        </div>
      </div>

      <LegalCatalogBrowser
        items={items}
        loading={loading}
        query={query}
        selectedCategory={selectedCategory}
        selectedCourt={selectedCourt}
        onQueryChange={setQuery}
        onCategoryChange={setSelectedCategory}
        onCourtChange={setSelectedCourt}
        onSearchSubmit={handleSearchSubmit}
        onOpenReader={setActiveReaderItem}
        onExploreKnowledgeGraph={handleExploreKnowledgeGraph}
      />

      {activeReaderItem && (
        <LegalDocumentReader
          item={activeReaderItem}
          onClose={() => setActiveReaderItem(null)}
          onExploreKnowledgeGraph={handleExploreKnowledgeGraph}
        />
      )}
    </div>
  );
};

export default LegalLibraryPage;