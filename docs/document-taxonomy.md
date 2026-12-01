# LegalCase AI Document Taxonomy

**Generated**: 2026-11-22
**Source**: `backend/database/models/document.py`, `frontend/src/utils/authenticLegalData.ts`, `backend/legal_research/repository_service.py`

---

## 1. Database Document Model (`backend/database/models/document.py`)

### Core Table: `documents`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PK, default=uuid4 | Primary identifier |
| `case_id` | UUID | FK→cases.id, CASCADE, NOT NULL, INDEX | Case association |
| `uploaded_by` | UUID | FK→users.id, CASCADE, NOT NULL, INDEX | Uploader |
| `filename` | String(255) | NOT NULL | Original filename |
| `mime_type` | String(100) | NOT NULL | MIME type (application/pdf, text/html, etc.) |
| `file_size` | Integer | NOT NULL | Bytes |
| `storage_path` | String(500) | NOT NULL | Object storage path |
| `document_type` | String(50) | NULLABLE | **Free-text** - no enum/taxonomy |
| `language` | String(20) | NULLABLE | Language code (en, hi) |
| `status` | String(30) | NOT NULL, default=UPLOADED | Processing state |
| `raw_text` | Text | NULLABLE | Extracted raw text |
| `normalized_text` | Text | NULLABLE | Normalized/cleaned text |
| `processing_metadata` | JSONB | NULLABLE | Processing metadata |
| `created_at` | DateTime(TZ) | NOT NULL, server_default=now() | Creation timestamp |
| `updated_at` | DateTime(TZ) | NOT NULL, server_default=now(), onupdate=now() | Last update |

### Indexes
- `ix_documents_case_id_status` (case_id, status)
- `ix_documents_status_updated_at` (status, updated_at)
- `ix_documents_case_id_created_at` (case_id, created_at)

### Relationships
- `case` → `Case` (many-to-one, back_populates=documents)
- `uploader` → `User` (many-to-one, back_populates=uploaded_documents)

### Status Values (observed in codebase)
- `UPLOADED` - Initial state
- `PROCESSING` - Text extraction in progress
- `PROCESSED` - Completed
- `REVIEW_REQUIRED` - Manual review needed
- `FAILED` - Processing failed

### Document Types (free-text, no enum)
Observed in codebase:
- `bare_act` / `statute`
- `judgment` / `court_order`
- `book` / `treatise`
- `paper` / `journal_article`
- `commentary` / `explainer`

---

## 2. Frontend Legal Library Sections (`frontend/src/pages/app/LegalLibraryPage.tsx`)

### 8 Main Tabs

| Tab Key | Display Name | Source Data | Document Count (Hardcoded) |
|---------|-------------|-------------|----------------------------|
| `my_library` | My Library | User-scoped personal library | N/A (user-specific) |
| `supreme_court` | Supreme Court | `AUTHENTIC_LANDMARK_PRECEDENTS` | 10 landmark judgments |
| `high_courts` | High Courts | HC judgments from repository | 12 judgments across 7 HCs |
| `bare_acts` | Bare Acts | `AUTHENTIC_BARE_ACTS` | 28+ statutes |
| `law_books` | Law Books | Open-access treatises | 8 books |
| `scholarly_papers` | Law Journals | OpenAlex/Crossref/DOAJ | 10 papers |
| `commentaries` | Commentaries | Editorial explainers | 3 items |
| `coverage_audit` | Coverage Audit | Dashboard | Stats view |

### Tab Categories (from `ContentCoverageDashboard.tsx`)

```typescript
const coverageCategories = [
  { key: "supreme_court", label: "Supreme Court Judgments", target: 200 },
  { key: "high_courts", label: "High Court Judgments", target: 200 },
  { key: "bare_acts", label: "Bare Acts & Legislation", target: 200 },
  { key: "law_books", label: "Legal Books & Textbooks", target: 200 },
  { key: "scholarly_papers", label: "Law Journals & Research Papers", target: 200 },
  { key: "commentaries", label: "Legal Articles & Commentaries", target: 200 },
  { key: "legal_history", label: "Legal History & Case Studies", target: 200 },
];
```

---

## 3. Bare Acts Taxonomy (28+ Statutes)

### From `frontend/src/utils/authenticLegalData.ts` - `AUTHENTIC_BARE_ACTS`

| ID | Short Title | Full Title | Act Number | Year | Category | Sections (sample) |
|----|-------------|------------|------------|------|----------|-------------------|
| `constitution_india` | Constitution of India | The Constitution of India, 1950 | Constituent Assembly | 1950 | Constitutional Law | Arts. 14, 19, 21, 32, 226 |
| `bnss_2023` | BNSS, 2023 | Bharatiya Nagarik Suraksha Sanhita | Act No. 46 of 2023 | 2023 | Criminal Law & Procedure | §480, §482, §173, §528 |
| `bns_2023` | BNS, 2023 | Bharatiya Nyaya Sanhita | Act No. 45 of 2023 | 2023 | Substantive Criminal Law | §103, §109, §316, §318 |
| `bsa_2023` | BSA, 2023 | Bharatiya Sakshya Adhiniyam | Act No. 47 of 2023 | 2023 | Law of Evidence | §61, §63 |
| `cpc_1908` | CPC, 1908 | Code of Civil Procedure | Act No. 5 of 1908 | 1908 | Civil Procedure | §9, §11 |
| `contract_1872` | Indian Contract Act | The Indian Contract Act, 1872 | Act No. 9 of 1872 | 1872 | Commercial Law | §10, §73 |
| `companies_2013` | Companies Act | The Companies Act, 2013 | Act No. 18 of 2013 | 2013 | Corporate Law | §166, §212 |
| `it_act_2000` | IT Act, 2000 | Information Technology Act | Act No. 21 of 2000 | 2000 | Cyber Law | §66, §79 |
| `arb_act_1996` | Arbitration Act | Arbitration & Conciliation Act | Act No. 26 of 1996 | 1996 | Arbitration & ADR | §9, §11, §34 |
| `ibc_2016` | IBC, 2016 | Insolvency & Bankruptcy Code | Act No. 31 of 2016 | 2016 | Insolvency | §7, §9, §14 |
| `ni_act_1881` | NI Act, 1881 | Negotiable Instruments Act | Act No. 26 of 1881 | 1881 | Banking & Commercial | §138, §139 |
| `hma_1955` | Hindu Marriage Act | Hindu Marriage Act, 1955 | Act No. 25 of 1955 | 1955 | Family Law | §9, §13, §13B |
| `sma_1954` | Special Marriage Act | Special Marriage Act, 1954 | Act No. 43 of 1954 | 1954 | Family & Civil Law | §4 |
| `dv_act_2005` | Domestic Violence Act | Protection of Women from DV Act | Act No. 43 of 2005 | 2005 | Women & Child Rights | §12, §19 |
| `jj_act_2015` | Juvenile Justice Act | JJ (Care & Protection) Act | Act No. 2 of 2016 | 2015 | Criminal & Child Welfare | §15 |
| `pocso_2012` | POCSO Act, 2012 | Protection of Children from SO Act | Act No. 32 of 2012 | 2012 | Criminal & Child Protection | §3, §29 |
| `pmla_2002` | PMLA, 2002 | Prevention of Money Laundering Act | Act No. 15 of 2003 | 2002 | Financial Crime | §3, §45 |
| `competition_2002` | Competition Act | Competition Act, 2002 | Act No. 12 of 2003 | 2002 | Antitrust | §3, §4 |
| `copyright_1957` | Copyright Act | Copyright Act, 1957 | Act No. 14 of 1957 | 1957 | IP Law | §51, §52 |
| `trademarks_1999` | Trade Marks Act | Trade Marks Act, 1999 | Act No. 47 of 1999 | 1999 | IP Law | §29 |
| `patents_1970` | Patents Act | Patents Act, 1970 | Act No. 39 of 1970 | 1970 | IP Law | §3 |
| `tpa_1882` | Transfer of Property Act | TPA, 1882 | Act No. 4 of 1882 | 1882 | Property Law | §52, §54 |
| `sra_1963` | Specific Relief Act | SRA, 1963 | Act No. 47 of 1963 | 1963 | Civil & Commercial | §10, §20A |
| `limitation_1963` | Limitation Act | Limitation Act, 1963 | Act No. 36 of 1963 | 1963 | Civil & Procedural | §3, §5 |
| `consumer_2019` | Consumer Protection | Consumer Protection Act, 2019 | Act No. 35 of 2019 | 2019 | Consumer Protection | §35, §82 |
| `rti_2005` | RTI Act, 2005 | Right to Information Act | Act No. 22 of 2005 | 2005 | Administrative | §6, §8 |
| `epa_1986` | Environment Protection | Environment Protection Act | Act No. 29 of 1986 | 1986 | Environmental Law | §3, §15 |
| `mva_1988` | Motor Vehicles Act | Motor Vehicles Act, 1988 | Act No. 59 of 1988 | 1988 | Transport & Tort | §166 |

**Total**: 28 statutes (29 if counting Constitution separately)

### Chapter/Section Structure (Frontend)
```typescript
interface BareActItem {
  id: string;
  shortTitle: string;
  fullTitle: string;
  actNumber: string;
  year: number;
  category: string;
  chapters: Array<{
    title: string;
    sections: Array<{
      id: string;
      sectionNumber: string;
      titleEn: string;
      titleHi: string;
      textEn: string;
      textHi: string;
    }>;
  }>;
}
```

---

## 4. Supreme Court Judgments Taxonomy

### From `frontend/src/utils/authenticLegalData.ts` - `AUTHENTIC_LANDMARK_PRECEDENTS`

| ID | Title | Court | Citation | Neutral Citation | Date | Bench | Category | Status |
|----|-------|-------|----------|------------------|------|-------|----------|--------|
| `antil_2022` | Satender Kumar Antil v. CBI | SC India | (2022) 10 SCC 51 | 2022 INSC 690 | 2022-07-11 | 2 judges | Criminal Law / Bail | UPHELD |
| `arnesh_2014` | Arnesh Kumar v. State of Bihar | SC India | (2014) 8 SCC 273 | 2014 INSC 492 | 2014-07-02 | 2 judges | Criminal Law / Arrest | UPHELD |
| `lalita_kumari_2014` | Lalita Kumari v. Govt of UP | SC India (Const. Bench) | (2014) 2 SCC 1 | 2013 INSC 790 | 2013-11-12 | 5 judges | Criminal Procedure / FIR | UPHELD |
| `puttaswamy_2017` | KS Puttaswamy v. Union of India | SC India (Const. Bench) | (2017) 10 SCC 1 | 2017 INSC 652 | 2017-08-24 | 9 judges | Constitutional / Privacy | UPHELD |
| `kesavananda_1973` | Kesavananda Bharati v. Kerala | SC India (Const. Bench) | (1973) 4 SCC 225 | 1973 INSC 258 | 1973-04-24 | 13 judges | Constitutional / Basic Structure | UPHELD |
| `maneka_gandhi_1978` | Maneka Gandhi v. Union of India | SC India (Const. Bench) | (1978) 1 SCC 248 | 1978 INSC 16 | 1978-01-25 | 7 judges | Constitutional / Due Process | UPHELD |
| `bhajan_lal_1992` | State of Haryana v. Bhajan Lal | SC India | 1992 Supp (1) SCC 335 | 1990 INSC 363 | 1990-11-21 | 2 judges | Criminal Procedure / Quashing | UPHELD |
| `dk_basu_1997` | DK Basu v. State of West Bengal | SC India | (1997) 1 SCC 416 | 1996 INSC 1551 | 1996-12-18 | 2 judges | Criminal Law / Custodial Rights | UPHELD |
| `sharad_birdhichand_1984` | Sharad Birdhichand Sarda v. Maharashtra | SC India | (1984) 4 SCC 116 | 1984 INSC 121 | 1984-07-17 | 3 judges | Criminal Law | UPHELD |
| `goolrukh_2024` | Goolrukh Gupta v. Burjor Pardiwala | SC India | (2024) INSC | 2024 INSC | 2024 | 2 judges | Family Law | UPHELD |

**Total**: 10 landmark judgments

### Judgment Data Structure
```typescript
interface LegalDocumentItem {
  id: string;
  title: string;
  court: string;
  citation: string;
  neutralCitation: string;
  date: string;
  bench: string;
  category: string;
  status: string; // UPHELD, OVERRULED, PARTIAL
  headnotes: string;
  textEn: string;
  textHi?: string;
  legalProvisions?: string[];
}
```

### From Backend Repository (`backend/legal_research/repository_service.py`)
Additional 10+ judgments with similar structure including:
- `legal_provisions` array (e.g., ["BNSS §480", "CrPC §436"])
- `source_url` pointing to Indian Kanoon / SCI

---

## 5. High Court Judgments Taxonomy

### From Backend Repository (`backend/legal_research/repository_service.py`)

| Court | Jurisdiction | Sample Count | Categories |
|-------|-------------|--------------|------------|
| Delhi High Court | Delhi | ~2 | Commercial, Constitutional |
| Bombay High Court | Maharashtra, Goa, DNH, DD | ~2 | Criminal, Civil |
| Calcutta High Court | West Bengal, A&N | ~1 | Constitutional |
| Madras High Court | Tamil Nadu, Puducherry | ~1 | Commercial |
| Allahabad High Court | Uttar Pradesh | ~2 | Criminal, Service |
| Karnataka High Court | Karnataka | ~1 | Constitutional |
| Gujarat High Court | Gujarat | ~1 | Service |

**Total**: ~12 judgments across 7 High Courts

**Note**: No per-court document count tracking currently exists.

---

## 6. Other Content Categories

### Law Books (Open Access)
| Title | Author | Category | Source |
|-------|--------|----------|--------|
| Constitutional Law of India | Seervai | Constitutional Law | Public Domain |
| Jurisprudence | Dias | Jurisprudence | Open Access |
| Law of Evidence | Rattan Lal | Evidence Law | Open Access |
| ... | ... | ... | ... |

**Total**: 8 books (hardcoded in frontend)

### Scholarly Papers (OpenAlex/Crossref/DOAJ)
**Total**: 10 peer-reviewed papers with DOIs

### Legal Commentaries
**Total**: 3 editorial explainers

---

## 7. Document Chunk Model (`backend/database/models/document_chunk.py`)

```python
class DocumentChunk(Base):
    __tablename__ = "document_chunks"
    id: UUID PK
    document_id: UUID FK → documents.id
    case_id: UUID FK → cases.id
    chunk_index: Integer
    page_number: Integer | None
    text: Text
    metadata: JSONB  # embedding_model, vector_id, etc.
```

---

## 8. Gaps & Inconsistencies

| Issue | Location | Impact |
|-------|----------|--------|
| `document_type` is free-text String(50) | `document.py:58` | No validation, inconsistent values |
| No `verification_status` enum | Missing from `document.py` | Cannot distinguish verified/unverified |
| No `full_text_status` enum | Missing from `document.py` | Cannot distinguish complete/partial/metadata-only |
| No `content_hash` for deduplication | Missing from `document.py` | Duplicate detection unreliable |
| Bare Acts hardcoded in TypeScript & Python | `authenticLegalData.ts`, `repository_service.py` | Not queryable via API, no versioning |
| SC/HC judgments hardcoded | Same as above | Not searchable via unified API |
| No per-High Court document counts | LegalLibraryPage.tsx | Cannot show progress per court |
| Coverage dashboard uses hardcoded fallbacks | `ContentCoverageDashboard.tsx` | Shows fake numbers when API fails |
| No full-text search index | Missing on `normalized_text` | Keyword search not available |
| Highlight anchor format not standardized | `legalLibraryStorage.ts`, `InteractiveDocumentReader.tsx` | Inconsistent anchoring |

---

## 9. Proposed Taxonomy Extensions (Phase 1C.2)

### New Model: `LegalBook` (extends Document)
```python
class LegalBook(Base):
    __tablename__ = "legal_books"
    id: UUID PK, FK → documents.id
    isbn: String(13) | None
    edition: String(50) | None
    publisher: String(200) | None
    publication_year: Integer | None
    table_of_contents: JSONB  # structured TOC
    total_chapters: Integer
    total_pages: Integer | None
    subject_category: String(100)  # e.g., "Constitutional Law"
    language: String(20)
    copyright_status: String(50)  # PUBLIC_DOMAIN, CC_BY, LICENSED, RESTRICTED
```

### Document Type Enum (to replace free-text)
```python
class DocumentType(enum.Enum):
    BARE_ACT = "bare_act"
    STATUTE = "statute"
    SUPREME_COURT_JUDGMENT = "supreme_court_judgment"
    HIGH_COURT_JUDGMENT = "high_court_judgment"
    TRIBUNAL_ORDER = "tribunal_order"
    LEGAL_BOOK = "legal_book"
    LAW_JOURNAL_ARTICLE = "law_journal_article"
    LEGAL_COMMENTARY = "legal_commentary"
    LEGAL_HISTORY = "legal_history"
    CASE_STUDY = "case_study"
    EDITORIAL_EXPLAINER = "editorial_explainer"
```

### Verification Status Enum
```python
class VerificationStatus(enum.Enum):
    VERIFIED_OFFICIAL = "verified_official"       # Official government source
    VERIFIED_AUTHORIZED = "verified_authorized"   # Authorized publisher
    VERIFIED_REPUTABLE_SECONDARY = "verified_reputable_secondary"  # Reputable secondary
    UNVERIFIED = "unverified"                      # Not yet verified
    SOURCE_UNAVAILABLE = "source_unavailable"     # Source no longer accessible
    REQUIRES_REVIEW = "requires_review"            # Flagged for review
    REJECTED = "rejected"                          # Failed verification
```

### Full Text Status Enum
```python
class FullTextStatus(enum.Enum):
    COMPLETE = "complete"              # Full text available
    PARTIAL = "partial"                # Partial text (preview, selected chapters)
    METADATA_ONLY = "metadata_only"    # Only metadata, no content
    PREVIEW_ONLY = "preview_only"      # Preview/abstract only
```
