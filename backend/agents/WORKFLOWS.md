# Backend agent workflows

Generative agents receive the configured provider through `AgentContext.llm` or `LLMFactory.create()` (KodeKey/Gemini failover). Retrieval, extraction, validation, and scoring agents stay deterministic where that keeps sources and outcomes auditable.

| Agent | Task workflow | Project assignment |
| --- | --- | --- |
| Dox (`doc`) | Check document scope → extract text/pages → assess extraction quality → hand off extracted text | `backend/documents/processing_service.py` on document processing; reusable wrapper in `backend/agents/document_intelligence/agent.py` |
| Varg (`document_classification`) | Check scope → reuse/read text → classify with bounded retries → validate taxonomy and evidence spans | Upload/document processing handoff |
| Pehchaan (`pehchaan`) | Check scope → reuse extraction → identify legal entities/relations → persist authorized graph links | Upload/document processing handoff |
| Milaan (`case_retrieval`, alias `ecourts`) | Resolve permitted court query → call eCourts → apply supported filters → rank/deduplicate registry metadata | Khoj retrieval when a workflow supplies a court-register agent |
| Khoj (`legal_research`) | Plan query → retrieve case documents, legal sources, graph and optional court records → generate from retrieved evidence → bind citations | Legal research API and case-analysis workflow |
| Satya (`citation_verification`) | Normalize citation → check syntax/source reference and passage support → report limits | Case-analysis workflow after Khoj; results are checks, not proof of current legal validity |
| Saar (`summarization`) | Validate language/options → summarize supplied answer/text → return structured overview and limitations | Case-analysis workflow after grounded research |
| Saman (`similar_case`) | Compare target with retrieved candidate excerpt → return similarities, differences, coverage and limitations | Case-analysis similar-case enrichment (top three retrieved candidates) |
| Vakil (`opposing_counsel`) | Read supplied position/brief → draft evidence-bounded counterarguments → report assumptions and gaps | First courtroom turn |
| Sakshi (`witness`) | Read hypothetical hearing record → produce explicitly fictional testimony or state no basis | Courtroom turn after Vakil |
| Nyaya (`judge`) | Review the position, counterarguments and hypothetical testimony → assess issues and unresolved facts | Courtroom turn after Sakshi |
| Tula (`hearing_evaluator`) | Review persisted hearing turns → score assessable rubric dimensions → report deficiencies and limits | Courtroom conclusion |
| Sutradhar (`orchestrator`) | Run Khoj → verify returned citation references → summarize the grounded answer → aggregate stages, sources, warnings and provider | Case-analysis API |

The courtroom sequence is executed by `backend/api/courtroom.py`; the document pipeline owns extraction/classification/entity handoffs so the same document is not processed twice during case analysis.
