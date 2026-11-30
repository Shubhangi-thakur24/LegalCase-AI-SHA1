# Legal Evidence & Anti-Hallucination Protocol

**Document Version:** 1.0.0-M1  
**Classification:** Foundational Architecture Contract (Milestone 1)  
**System:** LegalCase AI

---

## 1. The Core Anti-Hallucination Principle

An LLM is a probabilistic token predictor, not an authoritative repository of law. In LegalCase AI:
1. **The LLM is Never the Source of Truth:** The language model acts solely as a query interpreter, syntactic extractor, and natural-language synthesizer.
2. **Unsupported Claims Are Withheld:** The system shall never present an unverified assertion as an established legal fact.
3. **No Fabricated Citations:** Every displayed judgment, reporter citation, statutory section, or paragraph reference must resolve to an authentic retrieved record.
4. **Honest Abstention:** When relevant evidence cannot be retrieved, the system must declare: *"No sufficient evidence found in the available sources."*

---

## 2. Claim-Level Taxonomy & Epistemological Boundaries

To prevent misleading legal summaries, every extracted or generated statement must be explicitly categorized:

| Claim Type | Legal Definition | System Presentation Rule |
|---|---|---|
| **`DOCUMENT_FACT`** | Objective fact stated in an uploaded document (e.g. date of filing, arrest time, FIR number). | "The document records that on [Date], ..." |
| **`PARTY_SUBMISSION`** | An allegation, plea, or contention raised by a party (Petitioner, Accused, State, Complainant). | **Must be prefixed:** "The petitioner contends that..." or "The FIR alleges that..." — **never** stated as fact. |
| **`JUDICIAL_FINDING`** | An observation, order, or final decision rendered by the presiding judge or bench. | **Must be prefixed:** "The Court held that..." or "The Court observed that..." |
| **`STATUTORY_RULE`** | The verbatim text or established legal scope of a statutory section enacted by legislature. | Must cite Act Name, Section Number, and effective date. |
| **`PRECEDENT_RATIO`** | The binding legal principle (*ratio decidendi*) formulated in a court decision. | Must cite Case Title, Citation, Coram, and specific paragraph number. |

---

## 3. The Claim Verification State Machine

```mermaid
flowchart TD
    Candidate["LLM Drafted Claim<br/>'The accused was arrested on 14 Jan 2024 at 10:00 PM.'"] --> Parse["Extract Claim & Proposed Passage Reference [S1]"]
    Parse --> Lookup["Lookup Source Passage via passage_id / document_id"]
    Lookup --> Exists{"Source Passage Exists in Database?"}
    
    Exists -->|"No (Hallucinated ID)"| Reject["Status: UNVERIFIED<br/>Action: Reject Claim & Flag Hallucination"]
    Exists -->|"Yes"| Containment{"Is Claim Substring or Direct Entailment of Passage?"}
    
    Containment -->|"Yes (Exact Match / Strong Entailment)"| Supported["Status: SUPPORTED<br/>Action: Allow Claim + Attach Verified Citation Chip"]
    Containment -->|"Partial / Inferred Meaning"| Inferred["Status: INFERRED<br/>Action: Allow Claim with Warning Label: 'Inferred by AI'"]
    Containment -->|"No / Contradicted by Passage"| Contradict["Status: CONTRADICTED<br/>Action: Block Claim or Surface Document Contradiction"]

    Reject --> AbstainGate{"Is Claim Critical to Answer?"}
    AbstainGate -->|"Yes"| Abstain["Trigger System Abstention:<br/>'No sufficient evidence found in the available sources.'"]
    AbstainGate -->|"No"| Withhold["Omit Sentence from Final Output"]
```

---

## 4. Structured Citation Object Schema

Every answer emitted by the Case Chat API, Summary Service, or Courtroom Simulation must serialize its supporting evidence into typed citation objects:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "StructuredLegalCitation",
  "type": "object",
  "required": [
    "claim_id",
    "claim_text",
    "claim_type",
    "verification_status",
    "confidence_score",
    "evidence"
  ],
  "properties": {
    "claim_id": { "type": "string", "pattern": "^claim_[a-zA-Z0-9_-]+$" },
    "claim_text": { "type": "string", "minLength": 5 },
    "claim_type": {
      "type": "string",
      "enum": [
        "DOCUMENT_FACT",
        "PARTY_SUBMISSION",
        "JUDICIAL_FINDING",
        "STATUTORY_RULE",
        "PRECEDENT_RATIO"
      ]
    },
    "verification_status": {
      "type": "string",
      "enum": ["SUPPORTED", "INFERRED", "UNVERIFIED", "CONTRADICTED"]
    },
    "confidence_score": {
      "type": "number",
      "minimum": 0.0,
      "maximum": 1.0
    },
    "evidence": {
      "type": "array",
      "items": {
        "type": "object",
        "required": [
          "source_id",
          "source_type",
          "document_title",
          "page_number",
          "exact_quote",
          "start_offset",
          "end_offset"
        ],
        "properties": {
          "source_id": { "type": "string", "format": "uuid" },
          "source_type": {
            "type": "string",
            "enum": [
              "UPLOADED_DOCUMENT",
              "PRIMARY_STATUTE",
              "PRIMARY_JUDGMENT",
              "SECONDARY_PUBLICATION"
            ]
          },
          "document_title": { "type": "string" },
          "page_number": { "type": "integer", "minimum": 1 },
          "paragraph_number": { "type": ["integer", "null"] },
          "exact_quote": { "type": "string" },
          "start_offset": { "type": "integer", "minimum": 0 },
          "end_offset": { "type": "integer", "minimum": 0 },
          "source_url": { "type": ["string", "null"], "format": "uri" }
        }
      }
    }
  }
}
```

---

## 5. Conflict & Contradiction Detection

Legal cases frequently turn on internal inconsistencies (e.g. medical certificates contradicting police arrest times, or an FIR contradicting witness statements).

1. **Document-Level Conflict Tracking:**
   - If Document A claims: *"Incident occurred at 22:30 on 12 Jan"*, and Document B claims: *"Accused was in custody at 21:00 on 12 Jan"*, the system **must not attempt to synthesize an average or single narrative**.
   - Both assertions must be presented in juxtaposition with citations:
     > *"Contradiction detected: The FIR (p. 2, para 3) alleges the incident occurred at 22:30 [S1], whereas the remand application (p. 1, para 2) records custody at 21:00 [S2]."*
2. **Jurisprudential Precedent Conflicts:**
   - Where High Courts disagree on a legal interpretation (e.g. High Court of Delhi vs High Court of Bombay) and no Supreme Court ruling has settled the issue, the system must report the divergence rather than selecting one view.

---

## 6. The Mandatory Abstention Protocol

### 6.1 Trigger Conditions
Abstention is mandatory when:
1. The user's query asks for facts not mentioned in the uploaded case files.
2. Retrieved passages lack lexical or semantic relevance (similarity score < 0.60).
3. The query concerns an unindexed jurisdiction or foreign law outside Indian legal jurisdiction.
4. OCR confidence on the relevant pages is too low (< 40%) to establish authentic words.

### 6.2 Standard Abstention Responses
- **Private Case Inquiries:**
  > *"No sufficient evidence found in the uploaded documents. The documents do not record information regarding [Subject]."*
- **Public Legal Research Inquiries:**
  > *"No verified judicial precedents or statutory provisions were retrieved for this specific proposition from official legal sources."*

---

## 7. Legal Disclaimer & Human Review Boundaries

LegalCase AI is a technical decision-support and document-intelligence system for legal professionals. It does not provide legal representation or substitute for professional judgment:
- Complex conclusions of law are explicitly flagged: **"Requires Professional Legal Review"**.
- Citations establish that an authentic document contains the quoted passage; they do not guarantee that subsequent courts have not taken a divergent view on related propositions.

