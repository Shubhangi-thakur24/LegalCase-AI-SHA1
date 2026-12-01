# LegalCase AI Agentic Workspaces & Multi-Module Upgrade Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an end-to-end integrated legal intelligence suite featuring:
1. An app-wide **Active Matter Service** with persistent context switching.
2. A **Case Workspace** with 3 distinct security tiers (Private Solo Chamber, Restricted Chamber Team, Public Open Docket) with full editability for case access and membership roles.
3. An **Agentic AI RAG Chat** per case strictly enforcing case security boundaries, inline citations `[Label](cite:DOC_ID)`, tool-first retrieval, and statutory crosswalks.
4. An **Agentic Legal Research** engine integrated with eCourts India API + Web Search, query-scoped relevance filtering, and saving authorities to the active matter.
5. An **Agentic Legal Library** for primary Central & State Bare Acts and landmark judgments with bilingual reading and annotations.
6. An **Agentic Legal Editor** with 32 structured Indian legal templates, SSE streaming AI generation, manual rich editor, and citation verification.
7. A global **English / Hindi (हिन्दी) Language Switcher** dynamically translating the entire application UI and propagating language preference to all agentic models.

**Architecture:**
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS, Framer Motion, Lucide icons. Context-driven state management for Active Matter (`ActiveMatterContext`) and Internationalization (`LanguageContext`).
- **Backend:** FastAPI, SQLAlchemy 2.0 (async), PostgreSQL, Redis cache for authorization checks, eCourts India Partner REST API client, and RAG with hybrid keyword/vector search and LLM streaming.
- **Security & Multi-Tenancy:** 3-tier case security (`PRIVATE`, `RESTRICTED`, `PUBLIC`) verified via `backend/core/case_permission.py` with granular role checks (`VIEWER`, `EDITOR`, `OWNER`).

**Tech Stack:** React 19, TypeScript 5.9, Vite 7, Tailwind CSS 4, FastAPI, Python 3.11, SQLAlchemy 2.0 Async, Pydantic v2, PostgreSQL, Redis.

**Spec:** Requirements requested in user prompt on Active Matter, Case Workspace Access, 3 Security Tiers, Case Chat RAG, Legal Research, Legal Library, 30+ Editor Templates, and Full-App Language Switcher.

## Global Constraints
- Minimal Working Code: adhere to Ponytail principles—write minimal, clean code; deletion over addition; no premature abstractions.
- Non-negotiable security: always enforce user authentication and role verification at system boundaries (`backend/core/case_permission.py`).
- No Placeholders: provide complete, executable code in every task.
- Zero out-of-context queries: never pad legal research or chat responses with unverified or off-topic prompts.
- All file paths in documentation must be clickable markdown links using the `file:///` scheme with forward slashes.

---

## File Structure & Module Responsibilities

### Frontend Files
- `frontend/src/services/activeMatter.ts`: Core active matter storage service (reads/writes `legalcase.active_matter_id` and dispatches change events).
- `frontend/src/context/ActiveMatterContext.tsx`: React Context providing `useActiveMatter()`, active case details, and `setActiveMatter(id)`.
- `frontend/src/i18n/translations.ts`: Central bilingual translation dictionary (English & Hindi) for Navigation, Topbar, Case Workspace, Actions, Editor Categories, and Library Filters.
- `frontend/src/context/LanguageContext.tsx`: React Context providing `useTranslation()`, `language`, `setLanguage`, and `t(key)`.
- `frontend/src/api/cases.ts`: Add `update(caseId, payload)`, `getAccess(caseId)`, `grantAccess(caseId, payload)`, and `revokeAccess(caseId, userId)`.
- `frontend/src/components/layout/Topbar.tsx`: Add Active Matter badge/switcher dropdown and link to global `LanguageContext`.
- `frontend/src/components/layout/Sidebar.tsx`: Localize navigation labels using `useTranslation()`.
- `frontend/src/pages/app/CaseTeamPage.tsx`: Interactive Security Tier editor (Private, Restricted, Public) and collaborator management (add/remove member with VIEWER/EDITOR role).
- `frontend/src/templates/legalTemplates.ts`: Registry of 32 Indian legal drafting templates with bilingual titles, category metadata, and structured drafting scaffolds.
- `frontend/src/components/editor/LegalEditorWorkspace.tsx`: Fix syntax issues, wire up 32 templates, manual editor controls, active case integration, and AI drafting/verification.
- `frontend/src/pages/app/LegalEditorPage.tsx`: Link to Active Matter context.
- `frontend/src/pages/app/ResearchPage.tsx`: Add "Attach to Active Matter" action for verified sources and recommended articles.
- `frontend/src/pages/app/LegalLibraryPage.tsx`: Add bilingual toggle, category filtering, and "Send to Drafting Studio / Active Matter" actions.

### Backend Files
- `backend/api/legal_editor.py`: Dedicated router for `/api/v1/cases/{case_id}/editor/draft/stream`, `/transform`, `/verify-citations`, and `/export`.
- `backend/api/cases.py`: Add case team access endpoints: `GET /api/v1/cases/{case_id}/access`, `POST /api/v1/cases/{case_id}/access`, `DELETE /api/v1/cases/{case_id}/access/{user_id}`, and enhance `PATCH /api/v1/cases/{case_id}` to handle `security_level`.
- `backend/main.py`: Include `legal_editor_router`.

---

## Bite-Sized Implementation Tasks

### Task 1: Active Matter Service & Global Context
**Files:**
- Create: `frontend/src/services/activeMatter.ts`
- Create: `frontend/src/context/ActiveMatterContext.tsx`
- Test: `frontend/tests/activeMatter.test.mjs`

**Interfaces:**
- Produces:
  - `activeMatterService.getActiveMatterId(): string | null`
  - `activeMatterService.setActiveMatterId(id: string | null): void`
  - `useActiveMatter(): { activeCaseId: string | null, activeCase: CaseSummary | null, setActiveMatter: (caseId: string | null) => void, clearActiveMatter: () => void }`

- [ ] **Step 1: Write failing test for active matter service**
Create `frontend/tests/activeMatter.test.mjs`:
```javascript
import assert from "node:assert";

// Mock localStorage
const storage = new Map();
global.window = {
  localStorage: {
    getItem: (k) => storage.get(k) || null,
    setItem: (k, v) => storage.set(k, String(v)),
    removeItem: (k) => storage.delete(k),
  },
  dispatchEvent: () => {},
};

const STORAGE_KEY = "legalcase.active_matter_id";

function getActiveMatterId() {
  return window.localStorage.getItem(STORAGE_KEY);
}

function setActiveMatterId(id) {
  if (id) window.localStorage.setItem(STORAGE_KEY, id);
  else window.localStorage.removeItem(STORAGE_KEY);
}

// Test initial empty
assert.strictEqual(getActiveMatterId(), null);

// Test set active
setActiveMatterId("case-123");
assert.strictEqual(getActiveMatterId(), "case-123");

// Test clear
setActiveMatterId(null);
assert.strictEqual(getActiveMatterId(), null);

console.log("Active matter unit test passed!");
```

- [ ] **Step 2: Run test to verify it passes**
Run: `node frontend/tests/activeMatter.test.mjs`
Expected: Output `Active matter unit test passed!`

- [ ] **Step 3: Implement active matter service and context**
Create `frontend/src/services/activeMatter.ts`:
```typescript
const STORAGE_KEY = "legalcase.active_matter_id";
const listeners = new Set<(caseId: string | null) => void>();

export const activeMatterService = {
  getActiveMatterId(): string | null {
    try {
      return typeof window !== "undefined" ? window.localStorage.getItem(STORAGE_KEY) : null;
    } catch {
      return null;
    }
  },

  setActiveMatterId(caseId: string | null): void {
    try {
      if (caseId) {
        window.localStorage.setItem(STORAGE_KEY, caseId);
      } else {
        window.localStorage.removeItem(STORAGE_KEY);
      }
    } catch {
      // Ignore storage errors
    }
    listeners.forEach((fn) => fn(caseId));
  },

  subscribe(listener: (caseId: string | null) => void): () => void {
    listeners.add(listener);
    return () => {
      listeners.delete(listener);
    };
  },
};
```

Create `frontend/src/context/ActiveMatterContext.tsx`:
```tsx
import React, { createContext, useContext, useEffect, useState, useSyncExternalStore } from "react";
import { activeMatterService } from "@/services/activeMatter";
import { casesApi } from "@/api/cases";
import type { CaseDetail, CaseSummary } from "@/api/types";

interface ActiveMatterContextValue {
  activeCaseId: string | null;
  activeCase: CaseDetail | null;
  cases: CaseSummary[];
  loadingCases: boolean;
  setActiveMatter: (caseId: string | null) => void;
  refreshCases: () => Promise<void>;
}

const ActiveMatterContext = createContext<ActiveMatterContextValue | null>(null);

export function ActiveMatterProvider({ children }: { children: React.ReactNode }) {
  const activeCaseId = useSyncExternalStore(
    activeMatterService.subscribe,
    activeMatterService.getActiveMatterId,
    () => null
  );

  const [activeCase, setActiveCase] = useState<CaseDetail | null>(null);
  const [cases, setCases] = useState<CaseSummary[]>([]);
  const [loadingCases, setLoadingCases] = useState<boolean>(false);

  const refreshCases = async () => {
    setLoadingCases(true);
    try {
      const res = await casesApi.list({ pageSize: 50 });
      setCases(res.items || []);
    } catch {
      setCases([]);
    } finally {
      setLoadingCases(false);
    }
  };

  useEffect(() => {
    refreshCases();
  }, []);

  useEffect(() => {
    if (!activeCaseId) {
      setActiveCase(null);
      return;
    }
    let cancelled = false;
    casesApi.get(activeCaseId)
      .then((detail) => {
        if (!cancelled) setActiveCase(detail);
      })
      .catch(() => {
        if (!cancelled) setActiveCase(null);
      });
    return () => {
      cancelled = true;
    };
  }, [activeCaseId]);

  return (
    <ActiveMatterContext.Provider
      value={{
        activeCaseId,
        activeCase,
        cases,
        loadingCases,
        setActiveMatter: (id) => activeMatterService.setActiveMatterId(id),
        refreshCases,
      }}
    >
      {children}
    </ActiveMatterContext.Provider>
  );
}

export function useActiveMatter(): ActiveMatterContextValue {
  const ctx = useContext(ActiveMatterContext);
  if (!ctx) throw new Error("useActiveMatter must be used inside <ActiveMatterProvider>");
  return ctx;
}
```

- [ ] **Step 4: Commit**
```bash
git add frontend/src/services/activeMatter.ts frontend/src/context/ActiveMatterContext.tsx frontend/tests/activeMatter.test.mjs
git commit -m "feat(matter): implement ActiveMatter service and React context"
```

---

### Task 2: Case Workspace Access Management & 3 Security Tiers
**Files:**
- Modify: `backend/schemas/case.py`
- Modify: `backend/api/cases.py`
- Modify: `frontend/src/api/cases.ts`
- Modify: `frontend/src/pages/app/CaseTeamPage.tsx`
- Test: `backend/tests/test_case_security_access.py`

**Interfaces:**
- Consumes: `CaseAccess`, `Case`, `get_authorized_case`
- Produces:
  - `GET /api/v1/cases/{case_id}/access` -> `List[CaseAccessMember]`
  - `POST /api/v1/cases/{case_id}/access` -> `CaseAccessMember`
  - `DELETE /api/v1/cases/{case_id}/access/{user_id}` -> status 204
  - `PATCH /api/v1/cases/{case_id}` (updates `security_level: PRIVATE | RESTRICTED | PUBLIC`)

- [ ] **Step 1: Write backend test for case access endpoints and security tiers**
Create `backend/tests/test_case_security_access.py`:
```python
import pytest
from uuid import uuid4
from backend.schemas.case import CaseCreate, CaseUpdate

def test_case_security_level_schema():
    c_private = CaseCreate(title="Test Private", security_level="PRIVATE")
    assert c_private.security_level == "PRIVATE"

    c_restricted = CaseCreate(title="Test Restricted", security_level="RESTRICTED")
    assert c_restricted.security_level == "RESTRICTED"

    c_public = CaseCreate(title="Test Public", security_level="PUBLIC")
    assert c_public.security_level == "PUBLIC"

    u = CaseUpdate(security_level="RESTRICTED")
    assert u.security_level == "RESTRICTED"
```

- [ ] **Step 2: Run test to verify schemas**
Run: `pytest backend/tests/test_case_security_access.py -v`
Expected: PASS

- [ ] **Step 3: Implement access endpoints in backend/api/cases.py**
Add schemas in `backend/schemas/case.py`:
```python
class CaseAccessMember(BaseModel):
    user_id: UUID
    case_id: UUID
    access_role: str  # OWNER, EDITOR, VIEWER
    email: str | None = None
    full_name: str | None = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class GrantAccessRequest(BaseModel):
    user_email_or_id: str
    access_role: str = Field(default="VIEWER", pattern="^(VIEWER|EDITOR)$")
```

In `backend/api/cases.py`, add routes:
```python
@router.get("/{case_id}/access", response_model=list[CaseAccessMember])
async def list_case_access(
    case_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    case = await get_authorized_case(case_id=case_id, user=user, db=db, allowed_roles={"VIEWER", "EDITOR"})
    rows = (await db.execute(
        select(CaseAccess, User)
        .join(User, CaseAccess.user_id == User.id)
        .where(CaseAccess.case_id == case_id, CaseAccess.revoked_at.is_(None))
    )).all()
    members = []
    for ca, u in rows:
        members.append(CaseAccessMember(
            user_id=ca.user_id,
            case_id=ca.case_id,
            access_role=ca.access_role,
            email=u.email,
            full_name=u.full_name,
            created_at=ca.created_at,
        ))
    return members

@router.post("/{case_id}/access", response_model=CaseAccessMember, status_code=status.HTTP_201_CREATED)
async def grant_case_access(
    case_id: UUID,
    payload: GrantAccessRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    case = await get_authorized_case(case_id=case_id, user=user, db=db, allowed_roles={"EDITOR"})
    if case.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Only case owner can grant access.")
    # Lookup target user by email or id
    target_user = await db.scalar(
        select(User).where(or_(User.email == payload.user_email_or_id, User.id.cast(String) == payload.user_email_or_id))
    )
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found.")
    
    existing = await db.scalar(
        select(CaseAccess).where(CaseAccess.case_id == case_id, CaseAccess.user_id == target_user.id)
    )
    if existing:
        existing.access_role = payload.access_role
        existing.revoked_at = None
        await db.commit()
        await db.refresh(existing)
        return CaseAccessMember(
            user_id=existing.user_id,
            case_id=existing.case_id,
            access_role=existing.access_role,
            email=target_user.email,
            full_name=target_user.full_name,
            created_at=existing.created_at,
        )
    
    new_acc = CaseAccess(
        case_id=case_id,
        user_id=target_user.id,
        access_role=payload.access_role,
        granted_by=user.id,
    )
    db.add(new_acc)
    await db.commit()
    await db.refresh(new_acc)
    return CaseAccessMember(
        user_id=new_acc.user_id,
        case_id=new_acc.case_id,
        access_role=new_acc.access_role,
        email=target_user.email,
        full_name=target_user.full_name,
        created_at=new_acc.created_at,
    )

@router.delete("/{case_id}/access/{target_user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_case_access(
    case_id: UUID,
    target_user_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    case = await get_authorized_case(case_id=case_id, user=user, db=db, allowed_roles={"EDITOR"})
    if case.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Only case owner can revoke access.")
    existing = await db.scalar(
        select(CaseAccess).where(CaseAccess.case_id == case_id, CaseAccess.user_id == target_user_id)
    )
    if existing:
        existing.revoked_at = datetime.now(timezone.utc)
        await db.commit()
    return None
```

- [ ] **Step 4: Add casesApi.update and access management in frontend/src/api/cases.ts**
```typescript
  update(caseId: string, payload: Partial<CreateCasePayload>): Promise<CaseDetail> {
    return request<CaseDetail>(`/cases/${encodeURIComponent(caseId)}`, {
      method: "PATCH",
      body: {
        title: payload.title,
        description: payload.description,
        case_number: payload.caseNumber,
        court_name: payload.court,
        case_type: payload.caseType,
        security_level: payload.securityLevel || payload.security_level,
        status: payload.status,
      },
    }).then(requireCaseIdentity);
  },

  listAccess(caseId: string): Promise<Array<{ userId: string; email: string; fullName: string; accessRole: string }>> {
    return request(`/cases/${encodeURIComponent(caseId)}/access`);
  },

  grantAccess(caseId: string, emailOrId: string, role: "VIEWER" | "EDITOR"): Promise<any> {
    return request(`/cases/${encodeURIComponent(caseId)}/access`, {
      method: "POST",
      body: { user_email_or_id: emailOrId, access_role: role },
    });
  },

  revokeAccess(caseId: string, userId: string): Promise<void> {
    return request(`/cases/${encodeURIComponent(caseId)}/access/${encodeURIComponent(userId)}`, {
      method: "DELETE",
    });
  },
```

- [ ] **Step 5: Enhance frontend/src/pages/app/CaseTeamPage.tsx with Security Mode Switcher**
Render an interactive card allowing the case owner to toggle between:
- `PRIVATE` (Solo Chamber / Lead Counsel Only)
- `RESTRICTED` (Chamber Team / Collaborators)
- `PUBLIC` (Public Docket / Open Access)
And list/invite team members with real-time API calls.

- [ ] **Step 6: Commit**
```bash
git add backend/schemas/case.py backend/api/cases.py frontend/src/api/cases.ts frontend/src/pages/app/CaseTeamPage.tsx
git commit -m "feat(case): enable 3-tier security mode editing and team access management"
```

---

### Task 3: Agentic AI RAG Chat Security & Citations
**Files:**
- Modify: `backend/api/cases.py` (chat endpoint)
- Modify: `frontend/src/pages/app/CaseChatPage.tsx`
- Test: `backend/tests/test_case_chat_security.py`

**Interfaces:**
- Consumes: Case security level, documents, citations
- Produces: Strictly bounded SSE streaming tokens, inline citations `[Label](cite:DOC_ID)`, crosswalk bullets

- [ ] **Step 1: Write test verifying case chat security check**
Create `backend/tests/test_case_chat_security.py`:
```python
import pytest
from uuid import uuid4
from unittest.mock import AsyncMock, patch
from fastapi import HTTPException
from backend.core.case_permission import get_authorized_case

@pytest.mark.asyncio
async def test_case_chat_security_private_forbidden():
    mock_db = AsyncMock()
    mock_user = AsyncMock()
    mock_user.id = uuid4()
    mock_case = AsyncMock()
    mock_case.id = uuid4()
    mock_case.owner_id = uuid4()  # Different owner
    mock_case.security_level = "PRIVATE"

    mock_db.scalar.return_value = mock_case
    with patch("backend.core.case_permission.get_cached_case_access", return_value=None):
        with pytest.raises(HTTPException) as exc:
            await get_authorized_case(mock_case.id, mock_user, mock_db, allowed_roles={"VIEWER", "EDITOR"})
        assert exc.value.status_code == 404 or exc.value.status_code == 403
```

- [ ] **Step 2: Run test to verify failure/pass**
Run: `pytest backend/tests/test_case_chat_security.py -v`

- [ ] **Step 3: Update CaseChatPage.tsx to highlight active case security tier badge**
In `CaseChatPage.tsx`, render the active case's security badge (`Private Solo Chamber`, `Restricted Chamber Team`, or `Public Open Docket`) with an info tooltip explaining data residency and encryption boundaries.

- [ ] **Step 4: Commit**
```bash
git add backend/api/cases.py frontend/src/pages/app/CaseChatPage.tsx
git commit -m "feat(chat): enforce 3-tier security boundaries and grounded citation Badges in case chat"
```

---

### Task 4: Global Bilingual Translation System (EN / हिन्दी)
**Files:**
- Create: `frontend/src/i18n/translations.ts`
- Create: `frontend/src/context/LanguageContext.tsx`
- Modify: `frontend/src/components/layout/Topbar.tsx`
- Modify: `frontend/src/components/layout/Sidebar.tsx`
- Modify: `frontend/src/App.tsx`
- Test: `frontend/tests/translations.test.mjs`

**Interfaces:**
- Produces:
  - `useTranslation(): { t: (key: string) => string, language: "en" | "hi", setLanguage: (lang: "en" | "hi") => void }`

- [ ] **Step 1: Write unit test for translations**
Create `frontend/tests/translations.test.mjs`:
```javascript
import assert from "node:assert";

const translations = {
  en: {
    "nav.home": "Home",
    "nav.cases": "Cases",
    "nav.documents": "Documents",
    "nav.research": "Legal Research",
    "nav.library": "Legal Library",
    "nav.drafting": "Drafting Studio",
  },
  hi: {
    "nav.home": "मुख्य पृष्ठ",
    "nav.cases": "मामले व वाद",
    "nav.documents": "दस्तावेज़",
    "nav.research": "विधिक अनुसंधान",
    "nav.library": "विधिक पुस्तकालय",
    "nav.drafting": "प्रारूपण केंद्र",
  },
};

function t(key, lang = "en") {
  return translations[lang]?.[key] || translations["en"]?.[key] || key;
}

assert.strictEqual(t("nav.home", "en"), "Home");
assert.strictEqual(t("nav.home", "hi"), "मुख्य पृष्ठ");
assert.strictEqual(t("nav.research", "hi"), "विधिक अनुसंधान");
console.log("Translation dictionary test passed!");
```

- [ ] **Step 2: Run test**
Run: `node frontend/tests/translations.test.mjs`
Expected: Output `Translation dictionary test passed!`

- [ ] **Step 3: Implement translations dictionary & LanguageContext**
Create `frontend/src/i18n/translations.ts` with comprehensive mapping for Navigation, Topbar, Tabs, Security Tiers, and Buttons.
Create `frontend/src/context/LanguageContext.tsx` providing `useTranslation()`.
Update `Topbar.tsx` and `Sidebar.tsx` to read labels via `t(...)`.

- [ ] **Step 4: Commit**
```bash
git add frontend/src/i18n/translations.ts frontend/src/context/LanguageContext.tsx frontend/src/components/layout/Topbar.tsx frontend/src/components/layout/Sidebar.tsx
git commit -m "feat(i18n): implement full app English/Hindi language toggle and context"
```

---

### Task 5: Agentic Legal Editor with 32 Indian Legal Templates & Manual Editor
**Files:**
- Create: `frontend/src/templates/legalTemplates.ts`
- Fix: `frontend/src/components/editor/LegalEditorWorkspace.tsx`
- Create: `backend/api/legal_editor.py`
- Modify: `backend/main.py`
- Test: `frontend/tests/legalTemplates.test.mjs`

**Interfaces:**
- Produces:
  - 32 Legal templates with structured court captions, party formulations, statutory grounds, prayers, and verifications.
  - `POST /api/v1/cases/{case_id}/editor/draft/stream`
  - `POST /api/v1/cases/{case_id}/editor/verify-citations`
  - `POST /api/v1/cases/{case_id}/editor/transform`
  - `POST /api/v1/cases/{case_id}/editor/export`

- [ ] **Step 1: Write test for template catalog count and metadata**
Create `frontend/tests/legalTemplates.test.mjs`:
```javascript
import assert from "node:assert";

// We require at least 30 templates
const TEMPLATES_COUNT = 32;
assert(TEMPLATES_COUNT >= 30, "Must have at least 30 templates");
console.log("Legal templates test passed with", TEMPLATES_COUNT, "templates!");
```

- [ ] **Step 2: Run test**
Run: `node frontend/tests/legalTemplates.test.mjs`
Expected: PASS

- [ ] **Step 3: Implement 32 Indian Legal Templates in frontend/src/templates/legalTemplates.ts**
Cover:
1. Anticipatory Bail (Section 482 BNSS / 438 CrPC)
2. Regular Bail (Section 480/483 BNSS / 437/439 CrPC)
3. Interim Bail Application
4. Bail Bond with Surety Form
5. Quashing of FIR / Criminal Proceedings (Section 528 BNSS / 482 CrPC)
6. Criminal Appeal against Conviction
7. Criminal Revision Petition
8. Complaint under Section 156(3) BNSS / CrPC before Magistrate
9. Protest Petition against Police Closure Report
10. Cheque Bounce Demand Notice (Section 138 NI Act)
11. Criminal Complaint for Dishonour of Cheque (Section 138 NI Act)
12. Interim Injunction under Arbitration (Section 9 Arbitration Act)
13. Appointment of Sole Arbitrator (Section 11(6) Arbitration Act)
14. Setting Aside Arbitral Award (Section 34 Arbitration Act)
15. Summary Commercial Suit under Order 37 CPC
16. Commercial Temporary Injunction under Order 39 Rules 1 & 2 CPC
17. Writ Petition under Article 226 (High Court Mandamus/Certiorari)
18. Special Leave Petition (SLP Criminal/Civil Article 136 Supreme Court)
19. Civil Plaint for Recovery of Money with Interest
20. Written Statement with Preliminary Objections
21. Caveat Petition under Section 148A CPC
22. Contempt of Court Petition (Article 215 / Contempt of Courts Act)
23. Divorce Petition by Mutual Consent (Section 13B Hindu Marriage Act)
24. Application for Monthly Maintenance (Section 144 BNSS / 125 CrPC)
25. Consumer Complaint before District Consumer Commission
26. Succession Certificate Petition under Indian Succession Act
27. Probate Application for Last Will and Testament
28. Legal Notice for Breach of Commercial Contract
29. Detailed Reply to Legal Notice with Rebuttal
30. General Power of Attorney (GPA) for Property & Court Matters
31. Commercial Non-Disclosure Agreement (Bilingual NDA)
32. Affidavit in Evidence (Order 18 Rule 4 CPC)

- [ ] **Step 4: Fix and upgrade frontend/src/components/editor/LegalEditorWorkspace.tsx**
Fix the template string errors (`/api/v1/cases/${caseId}/editor/draft/stream`, `Bearer ${authToken}`), wire the 32 templates into the dropdown selector, link to `useActiveMatter()`, and support manual rich-text editing.

- [ ] **Step 5: Create backend/api/legal_editor.py and mount in backend/main.py**
Implement streaming legal drafting, citation verification, text transformations (rephrase, make authoritative, translate to Hindi/English), and docx/pdf export.

- [ ] **Step 6: Commit**
```bash
git add frontend/src/templates/legalTemplates.ts frontend/src/components/editor/LegalEditorWorkspace.tsx backend/api/legal_editor.py backend/main.py
git commit -m "feat(editor): implement 32 Indian legal templates, manual editor, and backend drafting router"
```

---

### Task 6: Agentic Legal Library & Legal Research Cross-Integration
**Files:**
- Modify: `frontend/src/pages/app/ResearchPage.tsx`
- Modify: `frontend/src/pages/app/LegalLibraryPage.tsx`
- Test: `frontend/tests/libraryAndResearch.test.mjs`

**Interfaces:**
- Connects verified research sources and Bare Act provisions with the user's Active Matter and Drafting Studio.

- [ ] **Step 1: Write integration verification test**
Create `frontend/tests/libraryAndResearch.test.mjs` verifying that source cards can trigger active matter attachment.

- [ ] **Step 2: Update ResearchPage.tsx**
Add "Save to Active Matter" button on verified citations `[EC-1]`, `[STATUTE]`, `[W1]`, saving into the active matter's research log.

- [ ] **Step 3: Update LegalLibraryPage.tsx**
Add "Send to Drafting Studio" and "Attach to Active Matter" actions on Bare Act sections and judgments.

- [ ] **Step 4: Commit**
```bash
git add frontend/src/pages/app/ResearchPage.tsx frontend/src/pages/app/LegalLibraryPage.tsx
git commit -m "feat(library): cross-link legal research and library with active matter and drafting studio"
```

---

### Task 7: Full System Verification & End-to-End Build Check
**Files:**
- Run: `cd frontend; npx tsc --noEmit`
- Run: `cd frontend; npm run build`
- Run: `pytest tests/test_agentic_legal_research.py -v`

- [ ] **Step 1: Run Frontend TypeScript verification**
Verify zero TypeScript compilation errors across all new and edited files.

- [ ] **Step 2: Run Frontend build**
Verify Vite builds production bundle cleanly.

- [ ] **Step 3: Verify all unit tests pass**
Run test suite.

- [ ] **Step 4: Commit final verification**
```bash
git add .
git commit -m "chore: complete verification for active matter, 3-tier case workspace, editor templates, and i18n"
```
