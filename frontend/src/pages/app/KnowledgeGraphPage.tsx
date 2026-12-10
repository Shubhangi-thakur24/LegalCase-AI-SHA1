import { useMemo, useState } from "react";
import { useParams } from "react-router-dom";
import { GitFork, RefreshCw, Search } from "lucide-react";
import { request } from "@/api/client";
import { useResource } from "@/hooks/useResource";
import { useCase } from "@/components/layout/CaseWorkspaceLayout";
import { EmptyState, ResourceBoundary } from "@/components/ui/States";
import { Button } from "@/components/ui/Button";
import { Pill, type Tone } from "@/components/legal/Badges";

interface GraphNode {
  id: string;
  label: string;
  type: string;
}

interface GraphLink {
  source: string;
  target: string;
  type: string;
}

interface CaseGraphResponse {
  nodes: GraphNode[];
  links: GraphLink[];
}

interface CaseAIServices {
  status: string;
  rag: {
    status: string;
    embedding_model?: string | null;
    vector_database: string;
    indexed_chunks: number | null;
    hybrid_retrieval: string;
  };
  knowledge_graph: { status: string; database?: string | null };
  documents: { total: number; processed: number; processing: number; queued: number; failed: number; needs_review: number };
}

const NODE_COLORS: Record<string, { fill: string; stroke: string; tone: Tone }> = {
  case: { fill: "#1A2B4C", stroke: "#B5945B", tone: "navy" },
  document: { fill: "#F5F0E6", stroke: "#7A5C38", tone: "walnut" },
  person: { fill: "#EDE7DC", stroke: "#5C4738", tone: "brass" },
  section: { fill: "#EBF3FA", stroke: "#2B5B84", tone: "navy" },
  statute: { fill: "#E8F4EE", stroke: "#2C6B4F", tone: "success" },
  police_station: { fill: "#FDF2E9", stroke: "#A85624", tone: "warning" },
};

function colorForType(type: string) {
  return NODE_COLORS[type?.toLowerCase()] ?? { fill: "#F7F4EE", stroke: "#8C8275", tone: "neutral" as Tone };
}

export default function KnowledgeGraphPage() {
  const { caseId: routeCaseId } = useParams<{ caseId: string }>();
  const detail = useCase();
  const caseId = detail?.id || routeCaseId || "";

  const [query, setQuery] = useState("");
  const [selectedType, setSelectedType] = useState<string>("all");
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  const graph = useResource<CaseGraphResponse>(
    (signal) => request<CaseGraphResponse>(`/knowledge-graph/cases/${encodeURIComponent(caseId)}`, { signal }),
    [caseId],
    { enabled: Boolean(caseId), subject: "case knowledge graph" }
  );
  const services = useResource<CaseAIServices>(
    (signal) => request<CaseAIServices>(`/cases/${encodeURIComponent(caseId)}/ai-services`, { signal }),
    [caseId],
    { enabled: Boolean(caseId), subject: "case AI service status", pollMs: 20000 }
  );

  const data = graph.data;

  const nodeTypes = useMemo(() => {
    if (!data?.nodes) return [];
    return Array.from(new Set(data.nodes.map((n) => (n.type || "entity").toLowerCase()))).sort();
  }, [data]);

  const filteredNodes = useMemo(() => {
    if (!data?.nodes) return [];
    const q = query.trim().toLowerCase();
    return data.nodes.filter((n) => {
      const matchesType = selectedType === "all" || (n.type || "entity").toLowerCase() === selectedType;
      const matchesQuery = !q || n.label.toLowerCase().includes(q) || n.id.toLowerCase().includes(q);
      return matchesType && matchesQuery;
    });
  }, [data, query, selectedType]);

  const positioned = useMemo(() => {
    const nodes = filteredNodes;
    const width = 820;
    const height = 500;
    const cx = width / 2;
    const cy = height / 2;
    const coords = new Map<string, { x: number; y: number }>();
    if (nodes.length === 0) return { coords, width, height };

    const centerNode = nodes.find((n) => n.type === "case") ?? nodes[0];
    coords.set(centerNode.id, { x: cx, y: cy });

    const ringNodes = nodes.filter((n) => n.id !== centerNode.id);
    const innerCount = Math.min(8, ringNodes.length);
    ringNodes.forEach((node, idx) => {
      const isInner = idx < innerCount;
      const ringIdx = isInner ? idx : idx - innerCount;
      const ringTotal = isInner ? innerCount : Math.max(1, ringNodes.length - innerCount);
      const radius = isInner ? 135 : 225;
      const angle = (2 * Math.PI * ringIdx) / ringTotal - Math.PI / 2;
      coords.set(node.id, {
        x: Math.round(cx + radius * Math.cos(angle) * 1.28),
        y: Math.round(cy + radius * Math.sin(angle) * 0.88),
      });
    });
    return { coords, width, height };
  }, [filteredNodes]);

  const visibleIds = useMemo(() => new Set(filteredNodes.map((n) => n.id)), [filteredNodes]);

  const visibleLinks = useMemo(() => {
    if (!data?.links) return [];
    return data.links.filter((l) => visibleIds.has(l.source) && visibleIds.has(l.target));
  }, [data, visibleIds]);

  const selectedNode = useMemo(
    () => data?.nodes.find((n) => n.id === selectedNodeId) ?? null,
    [data, selectedNodeId]
  );

  const selectedLinks = useMemo(() => {
    if (!selectedNode || !data?.links) return [];
    return data.links.filter((l) => l.source === selectedNode.id || l.target === selectedNode.id);
  }, [data, selectedNode]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-line pb-5">
        <div>
          <p className="eyebrow">Knowledge Graph</p>
          <h2 className="mt-1.5 font-serif text-[1.6rem] font-medium leading-tight text-ink">
            Case entities, statutes &amp; document links
          </h2>
          <p className="mt-1.5 text-[13.5px] text-muted">
            Visualizing extracted parties, statutory provisions, and document relationships for{" "}
            <span className="font-medium text-ink">{detail?.title || "this matter"}</span>.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={() => graph.reload()} loading={graph.status === "loading"}>
          <RefreshCw className="mr-1.5 h-3.5 w-3.5" aria-hidden />
          Refresh graph
        </Button>
      </div>

      <section aria-label="Case AI service status" className="rounded-[4px] border border-line bg-paper p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-[13px] font-semibold text-ink">RAG &amp; Knowledge Graph</h3>
            <p className="mt-1 text-[12px] text-muted">
              {services.status === "success"
                ? `${services.data.documents.processed} of ${services.data.documents.total} documents processed · ${services.data.documents.queued} queued · ${services.data.documents.failed} failed`
                : services.status === "error"
                  ? "Service status is unavailable. Refresh to check the case services."
                  : "Checking embeddings, vector storage, retrieval, and graph storage…"}
            </p>
          </div>
          {services.status === "success" && (
            <div className="flex flex-wrap gap-2">
              <Pill dot tone={services.data.rag.status === "ready" ? "success" : services.data.rag.status === "initializing" ? "warning" : "danger"}>
                RAG {services.data.rag.status}
              </Pill>
              <Pill dot tone={services.data.knowledge_graph.status === "ready" ? "success" : services.data.knowledge_graph.status === "disabled" ? "neutral" : services.data.knowledge_graph.status === "initializing" ? "warning" : "danger"}>
                Graph {services.data.knowledge_graph.status}
              </Pill>
            </div>
          )}
        </div>
        {services.status === "success" && (
          <p className="mt-2 text-[11px] text-muted">
            Retrieval: {services.data.rag.hybrid_retrieval} · Vector chunks: {services.data.rag.indexed_chunks ?? "unavailable"}
            {services.data.rag.embedding_model ? ` · Embeddings: ${services.data.rag.embedding_model}` : ""}
          </p>
        )}
      </section>

      <ResourceBoundary resource={graph} loadingLabel="Loading knowledge graph">
        {(graphData) => {
          if (!graphData.nodes.length) {
            return (
              <EmptyState
                icon={<GitFork className="h-6 w-6" />}
                title="No graph entities yet"
                description="Upload and process case documents to extract entities, statutory sections, and relationships into the Knowledge Graph."
              />
            );
          }

          return (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="relative min-w-[220px] flex-1 max-w-sm">
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted" />
                  <input
                    type="search"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="Filter entities, sections, documents..."
                    className="h-9 w-full rounded-[4px] border border-line bg-paper pl-8 pr-3 text-[13px] text-ink outline-none focus:border-brass"
                  />
                </div>
                <div className="flex flex-wrap items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => setSelectedType("all")}
                    className={`rounded-full px-2.5 py-1 text-[11px] font-medium transition ${
                      selectedType === "all" ? "bg-navy text-ivory" : "border border-line bg-paper text-muted hover:text-ink"
                    }`}
                  >
                    All ({graphData.nodes.length})
                  </button>
                  {nodeTypes.map((t) => (
                    <button
                      key={t}
                      type="button"
                      onClick={() => setSelectedType(t)}
                      className={`rounded-full px-2.5 py-1 text-[11px] font-medium capitalize transition ${
                        selectedType === t ? "bg-navy text-ivory" : "border border-line bg-paper text-muted hover:text-ink"
                      }`}
                    >
                      {t.replace("_", " ")}
                    </button>
                  ))}
                </div>
              </div>

              <div className="grid gap-5 lg:grid-cols-[1fr_290px]">
                <div className="overflow-hidden rounded-[4px] border border-line bg-ivory p-2">
                  <svg
                    viewBox={`0 0 ${positioned.width} ${positioned.height}`}
                    className="h-[480px] w-full select-none"
                    role="img"
                    aria-label="Case knowledge graph visualization"
                  >
                    <defs>
                      <marker id="kg-arrow" viewBox="0 0 10 10" refX="22" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                        <path d="M 0 1 L 10 5 L 0 9 z" fill="#B5A999" />
                      </marker>
                    </defs>

                    {visibleLinks.map((link, idx) => {
                      const src = positioned.coords.get(link.source);
                      const dst = positioned.coords.get(link.target);
                      if (!src || !dst) return null;
                      const isHighlighted = selectedNodeId === link.source || selectedNodeId === link.target;
                      const mx = (src.x + dst.x) / 2;
                      const my = (src.y + dst.y) / 2;
                      return (
                        <g key={`${link.source}-${link.target}-${idx}`}>
                          <line
                            x1={src.x}
                            y1={src.y}
                            x2={dst.x}
                            y2={dst.y}
                            stroke={isHighlighted ? "#B5945B" : "#D8CFC2"}
                            strokeWidth={isHighlighted ? 2 : 1.1}
                            markerEnd="url(#kg-arrow)"
                          />
                          {isHighlighted && (
                            <text x={mx} y={my - 4} textAnchor="middle" className="fill-walnut text-[9px] font-semibold">
                              {link.type}
                            </text>
                          )}
                        </g>
                      );
                    })}

                    {filteredNodes.map((node) => {
                      const pt = positioned.coords.get(node.id);
                      if (!pt) return null;
                      const style = colorForType(node.type);
                      const isSelected = selectedNodeId === node.id;
                      const isCase = node.type === "case";
                      const radius = isCase ? 22 : 14;
                      return (
                        <g
                          key={node.id}
                          transform={`translate(${pt.x}, ${pt.y})`}
                          onClick={() => setSelectedNodeId(node.id)}
                          className="cursor-pointer"
                        >
                          <circle
                            r={radius}
                            fill={style.fill}
                            stroke={isSelected ? "#B5945B" : style.stroke}
                            strokeWidth={isSelected ? 3 : 1.75}
                          />
                          <text
                            y={radius + 14}
                            textAnchor="middle"
                            className="fill-ink text-[11px] font-medium"
                          >
                            {node.label.length > 26 ? `${node.label.slice(0, 24)}…` : node.label}
                          </text>
                        </g>
                      );
                    })}
                  </svg>
                </div>

                <aside className="rounded-[4px] border border-line bg-paper p-4 space-y-4">
                  <div>
                    <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-muted">Graph summary</p>
                    <p className="mt-1 text-[13px] text-ink">
                      {filteredNodes.length} nodes · {visibleLinks.length} relationships
                    </p>
                  </div>

                  {selectedNode ? (
                    <div className="border-t border-line pt-3 space-y-2.5">
                      <div className="flex items-center justify-between gap-2">
                        <Pill tone={colorForType(selectedNode.type).tone}>{selectedNode.type.replace("_", " ")}</Pill>
                      </div>
                      <h3 className="font-serif text-[16px] font-medium text-ink break-words">{selectedNode.label}</h3>
                      <p className="text-[11px] text-muted break-all">ID: {selectedNode.id}</p>
                      <div className="pt-2">
                        <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-muted">
                          Connections ({selectedLinks.length})
                        </p>
                        <ul className="mt-2 max-h-60 space-y-1.5 overflow-y-auto text-[12px]">
                          {selectedLinks.map((l, idx) => {
                            const otherId = l.source === selectedNode.id ? l.target : l.source;
                            const other = graphData.nodes.find((n) => n.id === otherId);
                            return (
                              <li key={`${otherId}-${idx}`}>
                                <button
                                  type="button"
                                  onClick={() => setSelectedNodeId(otherId)}
                                  className="w-full rounded border border-line/70 bg-ivory/60 px-2.5 py-1.5 text-left hover:border-brass"
                                >
                                  <span className="block text-[10px] font-semibold text-walnut">{l.type}</span>
                                  <span className="block truncate text-ink">{other?.label || otherId}</span>
                                </button>
                              </li>
                            );
                          })}
                        </ul>
                      </div>
                    </div>
                  ) : (
                    <div className="border-t border-line pt-3 text-[12.5px] text-muted">
                      Click any node in the graph to inspect its extracted attributes and legal relationships.
                    </div>
                  )}
                </aside>
              </div>
            </div>
          );
        }}
      </ResourceBoundary>
    </div>
  );
}
