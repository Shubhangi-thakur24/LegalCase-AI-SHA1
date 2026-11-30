# LegalCase AI Highlight Anchoring Format

**Generated**: 2026-11-22
**Source**: `backend/schemas/personal_library.py`, `backend/api/personal_library.py`, `frontend/src/components/library/InteractiveDocumentReader.tsx`, `frontend/src/services/legalLibraryStorage.ts`

---

## 1. Current State

### 1.1 Backend Schema (`backend/schemas/personal_library.py`)

```python
class HighlightCreateRequest(BaseModel):
    doc_id: str
    color: HighlightColor = "yellow"
    selected_text: str
    anchor: Optional[dict[str, Any]] = None   # NO SCHEMA - free-form dict
    page: Optional[int] = None
    paragraph: Optional[int] = None

class HighlightUpdateRequest(BaseModel):
    color: Optional[HighlightColor] = None
    anchor: Optional[dict[str, Any]] = None   # NO SCHEMA

class HighlightResponse(BaseModel):
    anchor: Optional[dict[str, Any]] = None   # NO SCHEMA
```

**Current State**: `anchor` is an unstructured `dict[str, Any]` with no validation, no required fields, and no standardized format.

### 1.2 Frontend HighlightItem (`InteractiveDocumentReader.tsx`)

```typescript
export interface HighlightItem {
  id: string;
  docId: string;
  text: string;
  color: HighlightColor;
  note?: string;
  createdAt: string;
  // NO anchor field in frontend type!
}
```

**Critical Gap**: Frontend `HighlightItem` has **no anchor field at all**. Highlights are matched by text content only (`paraText.includes(h.text)`), which is fragile.

### 1.3 Database Model (`backend/database/models/personal_library.py`)

```python
class LibraryHighlight(Base):
    anchor: Mapped[dict | None] = mapped_column(JSONB)  # Free-form JSONB
```

---

## 2. Problems with Current Approach

| Problem | Impact |
|---------|--------|
| No standardized anchor schema | Inconsistent anchoring across documents |
| Frontend has no anchor | Highlights matched by text inclusion only |
| Text-only matching | False positives (duplicate text), breaks on edits |
| No position info for PDF | Cannot anchor in PDF.js viewer |
| No context for verification | Cannot detect document changes |
| No selector standard | Cannot interoperate with Web Annotations |

---

## 3. Proposed Standardized Anchor Schema (Phase 1A.2.1)

Based on **W3C Web Annotation Data Model** and **PDF.js TextPositionSelector**:

### 3.1 Anchor Types

```typescript
type AnchorType = "text" | "pdf" | "epub";

interface BaseAnchor {
  type: AnchorType;
  document_version: string;  // content_hash of document at creation
  created_at: string;        // ISO8601
}

interface TextAnchor extends BaseAnchor {
  type: "text";
  selector: TextQuoteSelector | TextPositionSelector;
  context_before: string;    // 100 chars before selection
  context_after: string;     // 100 chars after selection
}

interface PdfAnchor extends BaseAnchor {
  type: "pdf";
  selector: TextPositionSelector | TextQuoteSelector;
  page: number;              // 1-indexed PDF page
  bbox?: [number, number, number, number];  // [x0, y0, x1, y1] in PDF points
}

interface EpubAnchor extends BaseAnchor {
  type: "epub";
  selector: EpubCfiSelector; // EPUB CFI
  spine_index: number;
}

type Anchor = TextAnchor | PdfAnchor | EpubAnchor;
```

### 3.2 Selector Types (W3C Web Annotation)

```typescript
interface TextQuoteSelector {
  type: "TextQuoteSelector";
  exact: string;           // The selected text (required)
  prefix?: string;         // Context before (optional, for disambiguation)
  suffix?: string;         // Context after (optional)
}

interface TextPositionSelector {
  type: "TextPositionSelector";
  start: number;           // Character offset from document start
  end: number;             // Character offset from document start
}

interface EpubCfiSelector {
  type: "EpubCfiSelector";
  cfi: string;             // EPUB CFI string
}
```

### 3.3 Complete Anchor Examples

**HTML/Text Document (TextQuoteSelector):**
```json
{
  "type": "text",
  "document_version": "a1b2c3d4e5f6...",
  "created_at": "2026-11-22T10:30:00Z",
  "selector": {
    "type": "TextQuoteSelector",
    "exact": "bail is the rule and jail is the exception",
    "prefix": "The principle that ",
    "suffix": " has been repeatedly affirmed"
  },
  "context_before": "The principle that bail is the rule and jail is the exception has been",
  "context_after": "repeatedly affirmed by the Supreme Court."
}
```

**HTML/Text Document (TextPositionSelector):**
```json
{
  "type": "text",
  "document_version": "a1b2c3d4e5f6...",
  "created_at": "2026-11-22T10:30:00Z",
  "selector": {
    "type": "TextPositionSelector",
    "start": 1245,
    "end": 1291
  },
  "context_before": "The principle that ",
  "context_after": " has been repeatedly"
}
```

**PDF Document (TextPositionSelector + bbox):**
```json
{
  "type": "pdf",
  "document_version": "f6e5d4c3b2a1...",
  "created_at": "2026-11-22T10:30:00Z",
  "selector": {
    "type": "TextPositionSelector",
    "start": 4521,
    "end": 4567
  },
  "page": 3,
  "bbox": [72.5, 142.3, 345.2, 158.7],
  "context_before": "Section 480 provides that ",
  "context_after": " shall apply to non-bailable offences."
}
```

---

## 4. Frontend Integration

### 4.1 Updated HighlightItem Type

```typescript
export interface HighlightItem {
  id: string;
  docId: string;
  text: string;           // selected_text (for display/search)
  color: HighlightColor;
  note?: string;
  createdAt: string;
  anchor: Anchor;         // REQUIRED - standardized anchor
  paragraph?: number;     // Legacy - paragraph index for scroll restoration
  page?: number;          // Legacy - page number for PDF
}
```

### 4.2 Selection to Anchor Creation

```typescript
function createAnchorFromSelection(
  selection: Selection,
  document: LegalDocumentItem,
  documentText: string,
  contentHash: string
): Anchor {
  const selectedText = selection.toString().trim();
  const range = selection.getRangeAt(0);
  
  // Get surrounding context
  const contextRange = range.cloneRange();
  contextRange.setStart(documentText, Math.max(0, range.startOffset - 100));
  contextRange.setEnd(documentText, Math.min(documentText.length, range.endOffset + 100));
  const context = contextRange.toString();
  
  const prefix = context.substring(0, context.indexOf(selectedText));
  const suffix = context.substring(context.indexOf(selectedText) + selectedText.length);
  
  return {
    type: document.mimeType === "application/pdf" ? "pdf" : "text",
    document_version: contentHash,
    created_at: new Date().toISOString(),
    selector: {
      type: "TextQuoteSelector",
      exact: selectedText,
      prefix: prefix.slice(-100),
      suffix: suffix.slice(0, 100)
    },
    context_before: prefix.slice(-100),
    context_after: suffix.slice(0, 100)
  };
}
```

### 4.3 Anchor Verification (Mismatch Detection)

```typescript
async function verifyAnchor(
  highlight: HighlightItem,
  documentText: string,
  contentHash: string
): Promise<{ match: boolean; suggestedAnchor?: Anchor }> {
  // 1. Check document version
  if (highlight.anchor.document_version !== contentHash) {
    // Document changed - attempt re-anchoring
    return attemptReanchor(highlight, documentText);
  }
  
  // 2. Try exact text match
  const { exact, prefix, suffix } = highlight.anchor.selector;
  const index = documentText.indexOf(exact);
  
  if (index !== -1) {
    // Verify context
    const before = documentText.slice(Math.max(0, index - 100), index);
    const after = documentText.slice(index + exact.length, index + exact.length + 100);
    
    if (before.endsWith(highlight.anchor.context_before) && 
        after.startsWith(highlight.anchor.context_after)) {
      return { match: true };
    }
  }
  
  // 3. Fuzzy search with context
  return attemptReanchor(highlight, documentText);
}

function attemptReanchor(highlight: HighlightItem, documentText: string): Promise<{match: boolean, suggestedAnchor?: Anchor}> {
  // Search for text + context combination
  const searchText = highlight.anchor.context_before + highlight.anchor.selector.exact + highlight.anchor.context_after;
  const index = documentText.indexOf(searchText);
  
  if (index !== -1) {
    // Found with full context - create new anchor
    return {
      match: true,
      suggestedAnchor: {
        ...highlight.anchor,
        selector: {
          ...highlight.anchor.selector,
          prefix: highlight.anchor.context_before,
          suffix: highlight.anchor.context_after
        },
        document_version: computeHash(documentText),
        created_at: new Date().toISOString()
      }
    };
  }
  
  // Fallback: search by exact text only
  const exactIndex = documentText.indexOf(highlight.anchor.selector.exact);
  if (exactIndex !== -1) {
    return {
      match: true,
      suggestedAnchor: createAnchorFromOffsets(exactIndex, exactIndex + highlight.anchor.selector.exact.length, documentText)
    };
  }
  
  return { match: false };
}
```

---

## 5. Backend Validation

### 5.1 Create/Update Endpoint Validation

```python
# In backend/api/personal_library.py

class HighlightCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    doc_id: str = Field(min_length=1, max_length=255)
    color: HighlightColor = "yellow"
    selected_text: str = Field(min_length=1)
    anchor: AnchorSchema = Field(...)  # REQUIRED, validated
    page: Optional[int] = None
    paragraph: Optional[int] = None

class AnchorSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["text", "pdf", "epub"]
    document_version: str = Field(min_length=32, max_length=64)  # SHA-256
    created_at: datetime
    selector: SelectorSchema
    context_before: str = Field(max_length=200)
    context_after: str = Field(max_length=200)
    page: Optional[int] = Field(default=None, ge=1)  # For PDF
    bbox: Optional[Tuple[float, float, float, float]] = None  # For PDF

class SelectorSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["TextQuoteSelector", "TextPositionSelector", "EpubCfiSelector"]
    # TextQuoteSelector fields
    exact: str = Field(min_length=1)
    prefix: Optional[str] = None
    suffix: Optional[str] = None
    # TextPositionSelector fields
    start: Optional[int] = Field(default=None, ge=0)
    end: Optional[int] = Field(default=None, ge=0)
    # EpubCfiSelector fields
    cfi: Optional[str] = None

    @model_validator(mode="after")
    def validate_selector(self) -> "SelectorSchema":
        if self.type == "TextQuoteSelector" and not self.exact:
            raise ValueError("TextQuoteSelector requires 'exact'")
        if self.type == "TextPositionSelector" and (self.start is None or self.end is None):
            raise ValueError("TextPositionSelector requires 'start' and 'end'")
        if self.type == "EpubCfiSelector" and not self.cfi:
            raise ValueError("EpubCfiSelector requires 'cfi'")
        return self
```

### 5.2 Verification Endpoint

```python
@router.post("/highlights/{highlight_id}/verify")
async def verify_highlight(
    highlight_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    # Verify highlight anchor against current document state
    hl = await db.scalar(select(LibraryHighlight).where(
        LibraryHighlight.id == highlight_id,
        LibraryHighlight.user_id == user.id
    ))
    if not hl:
        raise HTTPException(404, "Highlight not found")
    
    # Get current document text and hash
    doc = await get_document_text(hl.doc_id, db)
    current_hash = compute_hash(doc.text)
    
    result = verify_anchor(hl.anchor, doc.text, current_hash)
    
    if not result.match and result.suggested_anchor:
        # Update with suggested anchor
        hl.anchor = result.suggested_anchor.model_dump()
        await db.commit()
    
    return {
        "match": result.match,
        "document_changed": hl.anchor.get("document_version") != current_hash,
        "suggested_anchor": result.suggested_anchor.model_dump() if result.suggested_anchor else None
    }
```

---

## 6. Migration Strategy

| Phase | Action |
|-------|--------|
| 1 | Add `anchor` field to frontend `HighlightItem` (optional, default empty) |
| 2 | Update highlight creation to generate anchor |
| 3 | Add backend validation schema |
| 4 | Migrate existing highlights: generate anchors from `selected_text` + document context |
| 5 | Add periodic verification job |
| 6 | Add UI for mismatch warning + re-anchor action |

---

## 7. Verification Checklist for Phase 1A.2

- [ ] Anchor schema defined and documented
- [ ] Backend validates anchor on create/update
- [ ] Frontend generates anchor on highlight creation
- [ ] Existing highlights migrated with generated anchors
- [ ] `POST /highlights/{id}/verify` endpoint implemented
- [ ] Frontend shows mismatch warning + re-anchor button
- [ ] PDF anchors include page + bbox
- [ ] Document version (content_hash) tracked and verified
