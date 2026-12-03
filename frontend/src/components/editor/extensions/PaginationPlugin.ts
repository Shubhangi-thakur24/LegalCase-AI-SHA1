import { Extension } from "@tiptap/core";
import { Plugin, PluginKey } from "@tiptap/pm/state";
import { Decoration, DecorationSet, type EditorView } from "@tiptap/pm/view";

export interface PaginationMetrics {
  pageWidthPx: number;
  pageHeightPx: number;
  marginTopPx: number;
  marginBottomPx: number;
  marginLeftPx: number;
  marginRightPx: number;
  headerHeightPx: number;
  footerHeightPx: number;
  pageGapPx: number;
}

export const paginationPluginKey = new PluginKey<{
  decorations: DecorationSet;
  signature: string;
  pageCount: number;
}>("legalPagination");

export interface PaginationExtensionOptions {
  getMetrics: () => PaginationMetrics;
  onPageCountChange?: (pageCount: number) => void;
}

function measureElementHeight(el: HTMLElement | null): number {
  if (!el) return 24;
  const rect = el.getBoundingClientRect();
  const style = window.getComputedStyle(el);
  const mt = parseFloat(style.marginTop || "0") || 0;
  const mb = parseFloat(style.marginBottom || "0") || 0;
  return Math.max(12, rect.height + mt + mb);
}

function createBreakWidget(height: number, nextPageNum: number, isManual: boolean): HTMLElement {
  const wrapper = document.createElement("div");
  wrapper.className = "legal-page-break-spacer select-none pointer-events-none";
  wrapper.setAttribute("contenteditable", "false");
  wrapper.setAttribute("aria-hidden", "true");
  wrapper.style.height = `${Math.max(16, Math.round(height))}px`;
  wrapper.style.display = "flex";
  wrapper.style.alignItems = "center";
  wrapper.style.justifyContent = "center";
  wrapper.style.position = "relative";

  if (isManual) {
    const tag = document.createElement("span");
    tag.textContent = `Page Break → Page ${nextPageNum}`;
    tag.style.fontSize = "10px";
    tag.style.fontFamily = "var(--font-sans, sans-serif)";
    tag.style.color = "#94a3b8";
    tag.style.letterSpacing = "0.06em";
    tag.style.textTransform = "uppercase";
    tag.style.position = "absolute";
    tag.style.top = "4px";
    wrapper.appendChild(tag);
  }
  return wrapper;
}

function computePagination(view: EditorView, metrics: PaginationMetrics): {
  decorations: DecorationSet;
  signature: string;
  pageCount: number;
} {
  const { state } = view;
  const contentAreaHeight = Math.max(
    180,
    metrics.pageHeightPx -
      metrics.marginTopPx -
      metrics.marginBottomPx -
      metrics.headerHeightPx -
      metrics.footerHeightPx
  );
  const breakGapHeight =
    metrics.marginBottomPx +
    metrics.footerHeightPx +
    metrics.pageGapPx +
    metrics.headerHeightPx +
    metrics.marginTopPx;

  const nodes: Array<{ node: any; pos: number; height: number }> = [];
  state.doc.forEach((node, offset) => {
    const dom = view.nodeDOM(offset) as HTMLElement | null;
    const height = node.type.name === "pageBreak" ? 4 : measureElementHeight(dom);
    nodes.push({ node, pos: offset, height });
  });

  let currentPage = 1;
  let yOnPage = 0;
  const widgets: Decoration[] = [];
  const sigParts: string[] = [];

  for (let i = 0; i < nodes.length; i++) {
    const { node, pos, height } = nodes[i];

    if (node.type.name === "pageBreak") {
      const remaining = Math.max(0, contentAreaHeight - yOnPage - height);
      const spacer = remaining + breakGapHeight;
      const widgetPos = pos + node.nodeSize;
      const nextPage = currentPage + 1;
      widgets.push(
        Decoration.widget(widgetPos, () => createBreakWidget(spacer, nextPage, true), {
          side: -1,
          key: `pb-${widgetPos}-${Math.round(spacer)}`,
        })
      );
      sigParts.push(`${widgetPos}:${Math.round(spacer)}:m`);
      currentPage = nextPage;
      yOnPage = 0;
      continue;
    }

    const forceBreakBefore = Boolean(node.attrs?.pageBreakBefore) && yOnPage > 4;
    const nextItem = nodes[i + 1];
    const keepWithNextBreak =
      Boolean(node.attrs?.keepWithNext) &&
      nextItem &&
      yOnPage > 4 &&
      height + nextItem.height <= contentAreaHeight &&
      yOnPage + height + nextItem.height > contentAreaHeight;
    const overflowBreak = yOnPage > 4 && yOnPage + height > contentAreaHeight;

    if (forceBreakBefore || keepWithNextBreak || overflowBreak) {
      const remaining = Math.max(0, contentAreaHeight - yOnPage);
      const spacer = remaining + breakGapHeight;
      const nextPage = currentPage + 1;
      widgets.push(
        Decoration.widget(pos, () => createBreakWidget(spacer, nextPage, forceBreakBefore), {
          side: -1,
          key: `pg-${pos}-${Math.round(spacer)}`,
        })
      );
      sigParts.push(`${pos}:${Math.round(spacer)}:${forceBreakBefore ? "f" : "o"}`);
      currentPage = nextPage;
      yOnPage = 0;
    }

    yOnPage += height;
    while (yOnPage > contentAreaHeight + 2) {
      currentPage += 1;
      yOnPage -= contentAreaHeight;
    }
  }

  const pageCount = Math.max(1, currentPage);
  const signature = `${pageCount}|${Math.round(contentAreaHeight)}|${sigParts.join(",")}`;
  return {
    decorations: DecorationSet.create(state.doc, widgets),
    signature,
    pageCount,
  };
}

export const PaginationExtension = Extension.create<PaginationExtensionOptions>({
  name: "legalPagination",

  addOptions() {
    return {
      getMetrics: () => ({
        pageWidthPx: 794,
        pageHeightPx: 1123,
        marginTopPx: 96,
        marginBottomPx: 96,
        marginLeftPx: 96,
        marginRightPx: 96,
        headerHeightPx: 0,
        footerHeightPx: 44,
        pageGapPx: 28,
      }),
      onPageCountChange: undefined,
    };
  },

  addProseMirrorPlugins() {
    const extension = this;
    let rafId: number | null = null;
    let lastReportedPages = 1;

    return [
      new Plugin({
        key: paginationPluginKey,
        state: {
          init() {
            return { decorations: DecorationSet.empty, signature: "", pageCount: 1 };
          },
          apply(tr, prev) {
            const meta = tr.getMeta(paginationPluginKey);
            if (meta) return meta;
            if (tr.docChanged) {
              return { ...prev, decorations: prev.decorations.map(tr.mapping, tr.doc) };
            }
            return prev;
          },
        },
        props: {
          decorations(state) {
            return paginationPluginKey.getState(state)?.decorations ?? DecorationSet.empty;
          },
        },
        view(editorView) {
          const schedule = () => {
            if (rafId !== null) window.cancelAnimationFrame(rafId);
            rafId = window.requestAnimationFrame(() => {
              rafId = null;
              if (editorView.isDestroyed) return;
              const current = paginationPluginKey.getState(editorView.state);
              const next = computePagination(editorView, extension.options.getMetrics());
              if (!current || current.signature !== next.signature) {
                const tr = editorView.state.tr.setMeta(paginationPluginKey, next);
                tr.setMeta("addToHistory", false);
                editorView.dispatch(tr);
                if (next.pageCount !== lastReportedPages) {
                  lastReportedPages = next.pageCount;
                  extension.options.onPageCountChange?.(next.pageCount);
                }
              }
            });
          };

          const resizeObs =
            typeof ResizeObserver !== "undefined"
              ? new ResizeObserver(() => schedule())
              : null;
          resizeObs?.observe(editorView.dom);
          schedule();

          return {
            update(view, prevState) {
              if (!view.state.doc.eq(prevState.doc) || view.state.tr.getMeta("recomputePagination")) {
                schedule();
              }
            },
            destroy() {
              if (rafId !== null) window.cancelAnimationFrame(rafId);
              resizeObs?.disconnect();
            },
          };
        },
      }),
    ];
  },
});
