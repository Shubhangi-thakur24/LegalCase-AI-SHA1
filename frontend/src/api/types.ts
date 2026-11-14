/**
 * Domain types for the LegalCase case service.
 * Responses are converted from snake_case to camelCase by `api/client.ts`.
 */

export type CaseStatusValue = "draft" | "active" | "under_review" | "closed" | "archived";
export type CaseLanguage = "en" | "hi" | "mixed";
export type PrivacyLevel = "private" | "shared";
export type ProcessingStatusValue = "queued" | "processing" | "processed" | "failed" | "needs_review";

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
}

export interface CaseParty {
  role: string;
  name: string;
}

export interface CaseSummary {
  id: string;
  title: string;
  caseNumber?: string;
  court?: string;
  caseType?: string;
  status: CaseStatusValue;
  language?: CaseLanguage;
  privacy?: PrivacyLevel;
  documentCount?: number;
  attentionCount?: number;
  nextHearing?: string;
  createdAt?: string;
  updatedAt?: string;
}

export interface CaseDetail extends CaseSummary {
  description?: string;
  parties?: CaseParty[];
  jurisdiction?: string;
  filingDate?: string;
  tags?: string[];
}

export interface CaseDocument {
  id: string;
  caseId: string;
  caseTitle?: string;
  name: string;
  type?: string;
  language?: CaseLanguage;
  status: ProcessingStatusValue;
  pages?: number;
  sizeBytes?: number;
  uploadedAt?: string;
  processedAt?: string;
  failureReason?: string;
}

export type EntityType = "person" | "organisation" | "date" | "provision" | "court" | "amount" | "location" | "other";

export interface DocumentEntity {
  id?: string;
  type: EntityType | string;
  value: string;
  page?: number;
}

export interface EvidenceItem {
  id: string;
  documentId?: string;
  documentName?: string;
  page?: number;
  paragraph?: number | string;
  excerpt: string;
  label?: string;
}

export interface DocumentPage {
  page: number;
  text: string;
}

export interface DocumentDetail extends CaseDocument {
  extractedText?: string;
  pagesText?: DocumentPage[];
  entities?: DocumentEntity[];
  metadata?: Record<string, string | number | boolean | null>;
  evidence?: EvidenceItem[];
}

export type CitationKind = "evidence" | "legal_source" | "retrieved_case";

export interface Citation {
  id: string;
  kind: CitationKind;
  label: string;
  documentId?: string;
  documentName?: string;
  page?: number;
  paragraph?: number | string;
  provision?: string;
  caseTitle?: string;
  excerpt?: string;
  url?: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  language?: CaseLanguage;
  createdAt?: string;
  citations?: Citation[];
  confidence?: number | null;
  agent?: string;
  /** Client-side delivery state for messages the user has just sent. */
  status?: "pending" | "failed";
}

export interface ChatThread {
  caseId: string;
  messages: ChatMessage[];
}

export interface RelevantSection {
  provision: string;
  act?: string;
  note?: string;
  citationId?: string;
}

export interface SimilarCase {
  id: string;
  title: string;
  court?: string;
  date?: string;
  citation?: string;
  provisions?: string[];
  relevance?: number | null;
  source?: string;
  url?: string;
  reason?: string;
  excerpt?: string;
}

export interface AnalysisReport {
  caseId: string;
  status: "pending" | "ready" | "failed";
  generatedAt?: string;
  summary?: string;
  facts?: string[];
  legalIssues?: string[];
  relevantSections?: RelevantSection[];
  evidence?: EvidenceItem[];
  similarCases?: SimilarCase[];
  reasoning?: string;
  limitations?: string[];
  sources?: Citation[];
  confidence?: number | null;
  agents?: string[];
  failureReason?: string;
}

export type ResearchResultType = "judgment" | "statute" | "article" | "commentary" | "other";

export interface ResearchResult {
  id: string;
  type: ResearchResultType | string;
  title: string;
  court?: string;
  date?: string;
  citation?: string;
  source?: string;
  url?: string;
  excerpt?: string;
  provisions?: string[];
  relevance?: number | null;
  language?: CaseLanguage;
}

export type CourtroomSpeaker = "user" | "opposing_counsel" | "judge" | "evaluator";

export interface CourtroomRound {
  id?: string;
  round?: number;
  stage?: string;
  speaker: CourtroomSpeaker;
  content: string;
  citations?: Citation[];
  createdAt?: string;
}

export interface EvaluationCriterion {
  key: string;
  label: string;
  score: number | null;
  max?: number;
  feedback?: string;
}

export interface CourtroomEvaluation {
  overall?: number | null;
  overallMax?: number;
  criteria?: EvaluationCriterion[];
  strengths?: string[];
  improvements?: string[];
  summary?: string;
}

export interface CourtroomSession {
  id: string;
  caseId: string;
  status: "setup" | "in_progress" | "completed" | "abandoned";
  position?: "petitioner" | "respondent";
  rounds: CourtroomRound[];
  createdAt?: string;
  completedAt?: string;
  evaluation?: CourtroomEvaluation | null;
  /** Who the service expects to speak next, when it reports it. */
  awaiting?: CourtroomSpeaker;
}

export interface HistoryEntry {
  id: string;
  type: string;
  title: string;
  detail?: string;
  caseId?: string;
  caseTitle?: string;
  href?: string;
  createdAt: string;
}
