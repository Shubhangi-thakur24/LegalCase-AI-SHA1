import { Extension, mergeAttributes, Node } from "@tiptap/core";
import StarterKit from "@tiptap/starter-kit";
import { TextStyleKit } from "@tiptap/extension-text-style";
import Highlight from "@tiptap/extension-highlight";
import TextAlign from "@tiptap/extension-text-align";
import Subscript from "@tiptap/extension-subscript";
import Superscript from "@tiptap/extension-superscript";
import Image from "@tiptap/extension-image";
import { Table, TableCell, TableHeader, TableRow } from "@tiptap/extension-table";
import { OrderedList } from "@tiptap/extension-list";
import Placeholder from "@tiptap/extension-placeholder";
import { PaginationExtension, type PaginationMetrics } from "./PaginationPlugin";

declare module "@tiptap/core" {
  interface Commands<ReturnType> {
    paragraphStyle: {
      setLineHeightAttr: (lineHeight: string | null) => ReturnType;
      setParagraphSpacing: (opts: { spaceBefore?: number | null; spaceAfter?: number | null }) => ReturnType;
      setParagraphIndent: (opts: { firstLineIndent?: number | null; hangingIndent?: number | null }) => ReturnType;
      increaseIndent: () => ReturnType;
      decreaseIndent: () => ReturnType;
      toggleKeepWithNext: () => ReturnType;
      togglePageBreakBefore: () => ReturnType;
    };
    pageBreak: {
      insertPageBreak: () => ReturnType;
    };
    footnote: {
      insertFootnote: (opts: { noteKind: "footnote" | "endnote"; content: string }) => ReturnType;
    };
    legalOrderedList: {
      setLegalListStyle: (style: "decimal" | "lower-alpha" | "upper-alpha" | "lower-roman" | "upper-roman" | "legal-clause") => ReturnType;
    };
    legalTextBox: {
      insertTextBox: () => ReturnType;
    };
    legalSignatureBlock: {
      insertSignatureBlock: (opts?: { label?: string; imageSrc?: string }) => ReturnType;
    };
  }
}

export const ParagraphStyle = Extension.create({
  name: "paragraphStyle",

  addGlobalAttributes() {
    return [
      {
        types: ["paragraph", "heading"],
        attributes: {
          lineHeight: {
            default: null,
            parseHTML: (el) => el.style.lineHeight || null,
            renderHTML: (attrs) => (attrs.lineHeight ? { style: `line-height: ${attrs.lineHeight}` } : {}),
          },
          spaceBefore: {
            default: null,
            parseHTML: (el) => (el.dataset.spaceBefore ? Number(el.dataset.spaceBefore) : null),
            renderHTML: (attrs) =>
              attrs.spaceBefore !== null && attrs.spaceBefore !== undefined
                ? { "data-space-before": String(attrs.spaceBefore), style: `margin-top: ${attrs.spaceBefore}pt` }
                : {},
          },
          spaceAfter: {
            default: null,
            parseHTML: (el) => (el.dataset.spaceAfter ? Number(el.dataset.spaceAfter) : null),
            renderHTML: (attrs) =>
              attrs.spaceAfter !== null && attrs.spaceAfter !== undefined
                ? { "data-space-after": String(attrs.spaceAfter), style: `margin-bottom: ${attrs.spaceAfter}pt` }
                : {},
          },
          indentLevel: {
            default: 0,
            parseHTML: (el) => (el.dataset.indentLevel ? Number(el.dataset.indentLevel) : 0),
            renderHTML: (attrs) =>
              attrs.indentLevel > 0
                ? { "data-indent-level": String(attrs.indentLevel), style: `margin-left: ${attrs.indentLevel * 24}pt` }
                : {},
          },
          firstLineIndent: {
            default: null,
            parseHTML: (el) => (el.dataset.firstLineIndent ? Number(el.dataset.firstLineIndent) : null),
            renderHTML: (attrs) =>
              attrs.firstLineIndent
                ? { "data-first-line-indent": String(attrs.firstLineIndent), style: `text-indent: ${attrs.firstLineIndent}pt` }
                : {},
          },
          hangingIndent: {
            default: null,
            parseHTML: (el) => (el.dataset.hangingIndent ? Number(el.dataset.hangingIndent) : null),
            renderHTML: (attrs) =>
              attrs.hangingIndent
                ? {
                    "data-hanging-indent": String(attrs.hangingIndent),
                    style: `padding-left: ${attrs.hangingIndent}pt; text-indent: -${attrs.hangingIndent}pt`,
                  }
                : {},
          },
          keepWithNext: {
            default: false,
            parseHTML: (el) => el.dataset.keepWithNext === "true",
            renderHTML: (attrs) =>
              attrs.keepWithNext ? { "data-keep-with-next": "true", style: "break-after: avoid; page-break-after: avoid" } : {},
          },
          pageBreakBefore: {
            default: false,
            parseHTML: (el) => el.dataset.pageBreakBefore === "true",
            renderHTML: (attrs) =>
              attrs.pageBreakBefore
                ? {
                    "data-page-break-before": "true",
                    style: "break-before: page; page-break-before: always",
                  }
                : {},
          },
        },
      },
    ];
  },

  addCommands() {
    const updateBlockAttr =
      (attrsFn: (current: Record<string, any>) => Record<string, any>) =>
      ({ state, dispatch }: any) => {
        const { tr, selection } = state;
        let updated = false;
        state.doc.nodesBetween(selection.from, selection.to, (node: any, pos: number) => {
          if (node.type.name === "paragraph" || node.type.name === "heading") {
            const nextAttrs = { ...node.attrs, ...attrsFn(node.attrs) };
            tr.setNodeMarkup(pos, undefined, nextAttrs);
            updated = true;
          }
        });
        if (updated && dispatch) dispatch(tr);
        return updated;
      };

    return {
      setLineHeightAttr: (lineHeight) => updateBlockAttr(() => ({ lineHeight })),
      setParagraphSpacing: (opts) => updateBlockAttr(() => opts),
      setParagraphIndent: (opts) => updateBlockAttr(() => opts),
      increaseIndent:
        () =>
        ({ editor, state, dispatch }) => {
          if (editor.isActive("listItem")) {
            return editor.commands.sinkListItem("listItem");
          }
          return updateBlockAttr((cur) => ({ indentLevel: Math.min(8, Number(cur.indentLevel || 0) + 1) }))({
            state,
            dispatch,
          });
        },
      decreaseIndent:
        () =>
        ({ editor, state, dispatch }) => {
          if (editor.isActive("listItem")) {
            return editor.commands.liftListItem("listItem");
          }
          return updateBlockAttr((cur) => ({ indentLevel: Math.max(0, Number(cur.indentLevel || 0) - 1) }))({
            state,
            dispatch,
          });
        },
      toggleKeepWithNext: () => updateBlockAttr((cur) => ({ keepWithNext: !cur.keepWithNext })),
      togglePageBreakBefore: () => updateBlockAttr((cur) => ({ pageBreakBefore: !cur.pageBreakBefore })),
    };
  },
});

export const LegalOrderedList = OrderedList.extend({
  addAttributes() {
    return {
      ...this.parent?.(),
      listStyleType: {
        default: "decimal",
        parseHTML: (el) => el.getAttribute("data-list-style") || el.style.listStyleType || "decimal",
        renderHTML: (attrs) => {
          const styleType = attrs.listStyleType || "decimal";
          return {
            "data-list-style": styleType,
            style: `list-style-type: ${styleType === "legal-clause" ? "decimal" : styleType}`,
            class: styleType === "legal-clause" ? "legal-clause-list" : undefined,
          };
        },
      },
    };
  },

  addCommands() {
    return {
      ...this.parent?.(),
      setLegalListStyle:
        (style) =>
        ({ editor, chain }) => {
          if (!editor.isActive("orderedList")) {
            return chain().focus().toggleOrderedList().updateAttributes("orderedList", { listStyleType: style }).run();
          }
          return chain().focus().updateAttributes("orderedList", { listStyleType: style }).run();
        },
    };
  },
});

export const PageBreakNode = Node.create({
  name: "pageBreak",
  group: "block",
  atom: true,
  selectable: true,

  parseHTML() {
    return [{ tag: 'div[data-page-break="true"]' }];
  },

  renderHTML({ HTMLAttributes }) {
    return [
      "div",
      mergeAttributes(HTMLAttributes, {
        "data-page-break": "true",
        class: "legal-manual-page-break border-t border-dashed border-slate-300 my-1",
      }),
    ];
  },

  addCommands() {
    return {
      insertPageBreak:
        () =>
        ({ chain }) =>
          chain().focus().insertContent([{ type: "pageBreak" }, { type: "paragraph" }]).run(),
    };
  },
});

export const FootnoteNode = Node.create({
  name: "footnote",
  group: "inline",
  inline: true,
  atom: true,

  addAttributes() {
    return {
      noteId: {
        default: () => Math.random().toString(36).slice(2, 8),
        parseHTML: (el) => el.getAttribute("data-note-id") || Math.random().toString(36).slice(2, 8),
        renderHTML: (attrs) => ({ "data-note-id": attrs.noteId }),
      },
      noteKind: {
        default: "footnote",
        parseHTML: (el) => el.getAttribute("data-note-kind") || "footnote",
        renderHTML: (attrs) => ({ "data-note-kind": attrs.noteKind }),
      },
      content: {
        default: "",
        parseHTML: (el) => el.getAttribute("data-note-content") || "",
        renderHTML: (attrs) => ({ "data-note-content": attrs.content }),
      },
    };
  },

  parseHTML() {
    return [{ tag: "sup[data-note-id]" }];
  },

  renderHTML({ node, HTMLAttributes }) {
    const label = node.attrs.noteKind === "endnote" ? "[E]" : "[*]";
    return [
      "sup",
      mergeAttributes(HTMLAttributes, {
        class: "legal-note-ref mx-0.5 cursor-pointer rounded bg-amber-100/80 px-1 text-[11px] font-semibold text-courtroom",
        title: String(node.attrs.content || "Legal note"),
      }),
      label,
    ];
  },

  addCommands() {
    return {
      insertFootnote:
        (opts) =>
        ({ chain }) =>
          chain()
            .focus()
            .insertContent({
              type: "footnote",
              attrs: {
                noteId: Math.random().toString(36).slice(2, 9),
                noteKind: opts.noteKind,
                content: opts.content,
              },
            })
            .run(),
    };
  },
});

export const LegalTextBox = Node.create({
  name: "legalTextBox",
  group: "block",
  content: "block+",
  defining: true,

  parseHTML() {
    return [{ tag: 'div[data-type="legal-textbox"]' }];
  },

  renderHTML({ HTMLAttributes }) {
    return [
      "div",
      mergeAttributes(HTMLAttributes, {
        "data-type": "legal-textbox",
        class: "legal-textbox my-3 rounded border border-slate-400 border-l-4 border-l-brass bg-ivory/40 px-4 py-3",
      }),
      0,
    ];
  },

  addCommands() {
    return {
      insertTextBox:
        () =>
        ({ chain }) =>
          chain()
            .focus()
            .insertContent({
              type: "legalTextBox",
              content: [{ type: "paragraph", content: [{ type: "text", text: "Insert callout or statutory extract here..." }] }],
            })
            .run(),
    };
  },
});

export const LegalSignatureBlock = Node.create({
  name: "legalSignatureBlock",
  group: "block",
  content: "block+",
  defining: true,

  parseHTML() {
    return [{ tag: 'div[data-type="legal-signature-block"]' }];
  },

  renderHTML({ HTMLAttributes }) {
    return [
      "div",
      mergeAttributes(HTMLAttributes, {
        "data-type": "legal-signature-block",
        class: "legal-signature-block my-4 inline-block min-w-[240px] rounded border border-dashed border-slate-300 bg-white/80 px-4 py-3",
      }),
      0,
    ];
  },

  addCommands() {
    return {
      insertSignatureBlock:
        (opts) =>
        ({ chain }) => {
          const blocks: any[] = [];
          if (opts?.imageSrc) {
            blocks.push({ type: "image", attrs: { src: opts.imageSrc, alt: "Authorized Signature", width: "180px", align: "left" } });
          } else {
            blocks.push({ type: "paragraph", content: [{ type: "text", text: "_________________________" }] });
          }
          blocks.push({
            type: "paragraph",
            content: [{ type: "text", marks: [{ type: "bold" }], text: opts?.label || "Advocate / Authorized Signatory" }],
          });
          blocks.push({
            type: "paragraph",
            content: [{ type: "text", text: "Enrolment No.: __________  |  Place: __________" }],
          });
          return chain().focus().insertContent({ type: "legalSignatureBlock", content: blocks }).run();
        },
    };
  },
});

export const ResizableImage = Image.extend({
  addAttributes() {
    return {
      ...this.parent?.(),
      width: {
        default: "60%",
        parseHTML: (el) => el.getAttribute("data-width") || el.style.width || "60%",
        renderHTML: (attrs) => ({
          "data-width": attrs.width || "60%",
          style: `width: ${attrs.width || "60%"}; max-width: 100%; height: auto;`,
        }),
      },
      align: {
        default: "left",
        parseHTML: (el) => el.getAttribute("data-align") || "left",
        renderHTML: (attrs) => {
          const margin =
            attrs.align === "center" ? "margin-left: auto; margin-right: auto;" : attrs.align === "right" ? "margin-left: auto; margin-right: 0;" : "";
          return {
            "data-align": attrs.align || "left",
            style: `display: block; ${margin}`,
          };
        },
      },
    };
  },
});

const StyledTableCell = TableCell.extend({
  addAttributes() {
    return {
      ...this.parent?.(),
      backgroundColor: {
        default: null,
        parseHTML: (el) => el.style.backgroundColor || null,
        renderHTML: (attrs) => (attrs.backgroundColor ? { style: `background-color: ${attrs.backgroundColor}` } : {}),
      },
      textAlign: {
        default: null,
        parseHTML: (el) => el.style.textAlign || null,
        renderHTML: (attrs) => (attrs.textAlign ? { style: `text-align: ${attrs.textAlign}` } : {}),
      },
      cellPadding: {
        default: null,
        parseHTML: (el) => (el.dataset.cellPadding ? Number(el.dataset.cellPadding) : null),
        renderHTML: (attrs) =>
          attrs.cellPadding ? { "data-cell-padding": String(attrs.cellPadding), style: `padding: ${attrs.cellPadding}px` } : {},
      },
      borderColor: {
        default: null,
        parseHTML: (el) => el.style.borderColor || null,
        renderHTML: (attrs) => (attrs.borderColor ? { style: `border-color: ${attrs.borderColor}` } : {}),
      },
    };
  },
});

const StyledTableHeader = TableHeader.extend({
  addAttributes() {
    return {
      ...this.parent?.(),
      backgroundColor: {
        default: "#f1f5f9",
        parseHTML: (el) => el.style.backgroundColor || "#f1f5f9",
        renderHTML: (attrs) => ({ style: `background-color: ${attrs.backgroundColor || "#f1f5f9"}` }),
      },
      textAlign: {
        default: null,
        parseHTML: (el) => el.style.textAlign || null,
        renderHTML: (attrs) => (attrs.textAlign ? { style: `text-align: ${attrs.textAlign}` } : {}),
      },
      cellPadding: {
        default: null,
        parseHTML: (el) => (el.dataset.cellPadding ? Number(el.dataset.cellPadding) : null),
        renderHTML: (attrs) =>
          attrs.cellPadding ? { "data-cell-padding": String(attrs.cellPadding), style: `padding: ${attrs.cellPadding}px` } : {},
      },
      borderColor: {
        default: null,
        parseHTML: (el) => el.style.borderColor || null,
        renderHTML: (attrs) => (attrs.borderColor ? { style: `border-color: ${attrs.borderColor}` } : {}),
      },
    };
  },
});

export function buildLegalEditorExtensions(opts: {
  getMetrics: () => PaginationMetrics;
  onPageCountChange?: (pageCount: number) => void;
  placeholder?: string;
}) {
  return [
    StarterKit.configure({
      orderedList: false,
      heading: { levels: [1, 2, 3, 4] },
      link: {
        openOnClick: false,
        autolink: true,
        validate: (href) => /^(https?:\/\/|mailto:|#)/i.test(href),
        HTMLAttributes: {
          rel: "noopener noreferrer",
          class: "text-blue-700 underline cursor-pointer",
        },
      },
    }),
    LegalOrderedList,
    TextStyleKit.configure({
      backgroundColor: false,
      lineHeight: false,
    }),
    ParagraphStyle,
    Highlight.configure({ multicolor: true }),
    TextAlign.configure({ types: ["heading", "paragraph"] }),
    Subscript,
    Superscript,
    ResizableImage.configure({ allowBase64: true }),
    Table.configure({ resizable: true }),
    TableRow,
    StyledTableCell,
    StyledTableHeader,
    PageBreakNode,
    FootnoteNode,
    LegalTextBox,
    LegalSignatureBlock,
    Placeholder.configure({
      placeholder: opts.placeholder || "Start drafting your legal document...",
    }),
    PaginationExtension.configure({
      getMetrics: opts.getMetrics,
      onPageCountChange: opts.onPageCountChange,
    }),
  ];
}
