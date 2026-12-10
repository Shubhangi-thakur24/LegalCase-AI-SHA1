export type UserRole = 'member' | 'admin' | 'reviewer';

export interface User {
  id: string;
  email: string;
  fullName: string;
  role: UserRole;
  createdAt: string;
  updatedAt: string;
  isEmailVerified: boolean;
}

export interface AuthResponse {
  user: User;
  accessToken: string;
  expiresIn: number;
}

/* QA Dashboard */
export type QAStatus = 'passed' | 'failed' | 'warning' | 'running' | 'not_run' | 'not_configured' | 'needs_review' | 'blocked' | 'unknown';

export type QACategory =
  | 'frontend'
  | 'backend'
  | 'database'
  | 'infrastructure'
  | 'ai_services'
  | 'rag'
  | 'knowledge_graph'
  | 'legal_research'
  | 'voice_integration'
  | 'security'
  | 'end_to_end';

export interface QACheckResult {
  id: string;
  name: string;
  category: QACategory;
  status: QAStatus;
  mandatory: boolean;
  durationMs?: number | null;
  timestamp?: string | null;
  message?: string | null;
  details?: string | null;
  remediation?: string | null;
  command?: string | null;
  canRerun: boolean;
}

export interface QASummary {
  overallStatus: QAStatus;
  releaseReady: boolean;
  totalChecks: number;
  passed: number;
  failed: number;
  warnings: number;
  notRun: number;
  notConfigured: number;
  needsReview: number;
  blocked: number;
  unknown: number;
  mandatoryFailed: number;
}

export interface QAHistoryEntry {
  id: string;
  runAt: string;
  triggeredBy?: string | null;
  overallStatus: QAStatus;
  summary: QASummary;
}

export interface QARunResponse {
  runId: string;
  startedAt: string;
  status: 'running' | 'completed' | 'failed';
  summary: QASummary;
  checks: QACheckResult[];
  history?: QAHistoryEntry[];
  releaseGateReason?: string | null;
}

export interface QARunRequest {
  categories?: QACategory[];
  checkIds?: string[];
}
/* --------------------------------------------------------- legal research */

export type ResearchResultType = "judgment" | "statute" | "article" | "commentary" | "other";

export interface ResearchResult {
  id: string;
  type: ResearchResultType;
  title: string;
  court?: string | null;
  date?: string | null;
  citation?: string | null;
  source?: string | null;
  sourceId?: string | null;
  sourceDocumentId?: string | null;
  url?: string | null;
  official_reference_url?: string | null;
  excerpt?: string | null;
  full_text?: string | null;
  old_law_mapping?: string | null;
  language?: "en" | "hi" | "mixed" | null;
  relevance?: number | null;
  provisions?: string[];
  permitsImport?: boolean;
}

export type CitationKind = "evidence" | "legal_source" | "retrieved_case";

export interface Citation {
  id: string;
  kind?: CitationKind | string | null;
  label: string;
  documentId?: string | null;
  documentName?: string | null;
  chunkId?: string | null;
  page?: number | null;
  paragraph?: number | string | null;
  excerpt?: string | null;
  provision?: string | null;
  legalProvision?: string | null;
  statuteActId?: string | null;
  statuteSection?: string | null;
  sectionTitle?: string | null;
  corpus?: string | null;
  caseTitle?: string | null;
  caseName?: string | null;
  court?: string | null;
  judgmentDate?: string | null;
  date?: string | null;
  url?: string | null;
  retrievalMethod?: string | null;
  status?: string | null;
  supportStatus?: string | null;
  reason?: string | null;
  linkedEntities?: string[];
  verificationStatus?: string | null;
  verified?: boolean;
  supportExplanation?: string | null;
}

export interface EvidenceItem {
  id: string;
  label: string;
  documentId?: string | null;
  documentName?: string | null;
  page?: number | null;
  paragraph?: number | null;
  excerpt?: string | null;
}

export interface LegalCaseResearchSource {
  id: string;
  label?: string | null;
  title?: string | null;
  filename?: string | null;
  documentId?: string | null;
  chunkId?: string | null;
  page?: number | null;
  citation?: string | null;
  url?: string | null;
  retrievalMethod?: string | null;
  status?: string | null;
  supportStatus?: string | null;
  reason?: string | null;
  excerpt?: string | null;
  linkedEntities?: string[];
  kind?: string;
}

export interface VerifiedCitationItem {
  title: string;
  citation: string;
  sourceType: string;
  url?: string | null;
  documentId?: string | null;
  excerpt: string;
  verificationStatus: string;
}

export interface StatutoryCrosswalkItem {
  sourceStatute: string;
  sourceSection: string;
  targetStatute: string;
  targetSection: string;
  offenseTitle: string;
  equivalence: string;
}

export interface LegalCaseResearchResult {
  caseId: string;
  courtroomSessionId?: string | null;
  requestId?: string | null;
  query: string;
  language: string;
  status: string;
  outcome: string;
  userMessage?: string | null;
  answer?: string | null;
  shortAnswer?: string | null;
  legalPrinciples?: string | null;
  supportingSources?: string | null;
  conflictsAndGaps?: string | null;
  limitations?: string | null;
  sources: LegalCaseResearchSource[];
  verifiedCitations?: VerifiedCitationItem[];
  statutoryCrosswalk?: StatutoryCrosswalkItem[];
  evidenceCount: number;
  retrieval?: Record<string, unknown>;
  warnings: string[];
}


/* --------------------------------------------------------- case chat */

export type ChatRole = "user" | "assistant";

export interface LatencyMetrics {
  ttftMs?: number;
  totalLatencyMs?: number;
  retrievalMs?: number;
  tokenCount?: number;
  tokensPerSecond?: number;
}

export interface ChatMessage {
  id: string;
  role: ChatRole;
  content: string;
  language: string;
  createdAt: string;
  status?: "pending" | "failed" | null;
  citations?: Citation[];
  suggestedQueries?: string[];
  agent?: string | null;
  confidence?: number | null;
  thoughtDurationSeconds?: number | null;
  thinkingProcess?: string[] | null;
  rolePersona?: string | null;
  attachedFiles?: Array<{ name: string; size?: number; type?: string }> | null;
  attachedImages?: Array<{ name: string; url?: string }> | null;
  latencyMetrics?: LatencyMetrics | null;
}

/* --------------------------------------------------------- legal document search */

export type SearchMode = "ai" | "keyword" | "advanced" | "citation" | "act_section";

export interface SearchResultSource {
  id: string;
  document_id?: string | null;
  document_name?: string | null;
  filename?: string | null;
  case_id?: string | null;
  case_title?: string | null;
  court?: string | null;
  judgment_date?: string | null;
  citation?: string | null;
  document_type?: string | null;
  language?: string | null;
  page_number?: number | null;
  paragraph_index?: number | null;
  excerpt: string;
  score?: number | null;
  rank?: number | null;
  retrieval_method?: string | null;
  match_terms: string[];
  relevance_explanation?: string | null;
}

export interface SearchResponse {
  query: string;
  mode: string;
  language: string;
  case_id?: string | null;
  total: number;
  results: SearchResultSource[];
  unsupported_filters: string[];
  warnings: string[];
  retrieval: Record<string, unknown>;
  capabilities: SearchCapability[];
}

export interface SearchRequest {
  mode?: SearchMode;
  query: string;
  language?: string;
  top_k?: number;
  case_id?: string;
  document_ids?: string[];
  filters?: Record<string, unknown>;
}

/* --------------------------------------------------------- search capability disclosure */

export interface SearchCapability {
  mode: SearchMode;
  supported: boolean;
  implementation: "native" | "text_pattern_fallback";
  data_source_required?: string | null;
  licensing_note?: string | null;
  warning?: string | null;
}


/* --------------------------------------------------------- document entity */
export interface DocumentEntity {
  id: string;
  name: string;
  type: string;
  page?: number | null;
  value: string;
  status?: string | null;
  updatedAt?: string | null;
}

/* --------------------------------------------------------- pagination */
export type PrivacyLevel = "private" | "shared" | "public";
export type CaseSecurityLevel = "PRIVATE" | "RESTRICTED" | "PUBLIC";

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
  totalPages: number;
}

/* --------------------------------------------------------- case types */
export type CaseLanguage = "en" | "hi" | "mixed";
export type CaseStatusValue = "open" | "closed" | "archived" | "draft" | "active" | "under_review";

export interface CaseParty {
  name: string;
  role: string;
}

export interface CaseSummary {
  id: string;
  title: string;
  status: CaseStatusValue;
  language?: CaseLanguage | null;
  privacy?: PrivacyLevel | null;
  securityLevel?: CaseSecurityLevel | null;
  security_level?: CaseSecurityLevel | null;
  updatedAt?: string | null;
  caseNumber?: string | null;
  court?: string | null;
  caseType?: string | null;
  courtName?: string | null;
  documentCount?: number;
  citation?: string | null;
  bench?: string | null;
  judges?: string | null;
  judgmentDate?: string | null;
  judgment_date?: string | null;
  legalProvisions?: string[];
  legal_provisions?: string[];
  outcome?: string | null;
  hasJudgmentDocument?: boolean;
  has_judgment_document?: boolean;
}

export interface CaseDetail extends CaseSummary {
  security_level?: CaseSecurityLevel;
  description?: string | null;
  caseNumber?: string | null;
  court?: string | null;
  caseType?: string | null;
  parties?: CaseParty[];
  partiesText?: string | null;
  facts?: string | null;
  legalIssues?: string | null;
  filingDate?: string | null;
  incidentDate?: string | null;
  proceduralHistory?: string | null;
  procedural_history?: string | null;
  tags?: string[];
  createdAt?: string | null;
  ownerId?: string | null;
  nextHearing?: string | null;
  jurisdiction?: string | null;
}

/* --------------------------------------------------------- document types */
export type ProcessingStatusValue = "queued" | "processing" | "processed" | "failed" | "needs_review";

export interface DocumentPrecedentItem {
  case_id: string;
  title: string;
  citation?: string | null;
  relevance_score?: number;
  old_law_mapping?: string | null;
  source_url?: string | null;
  supporting_text?: string | null;
}

export interface DocumentAIAnalysis {
  summary?: string;
  legal_issues?: string[];
  risk_flags?: string[];
  recommended_actions?: string[];
  model_id?: string;
}

export interface CaseDocument {
  id: string;
  caseId: string;
  name: string;
  status: ProcessingStatusValue;
  language?: CaseLanguage | null;
  pages?: number | null;
  sizeBytes?: number | null;
  type?: string | null;
  caseTitle?: string | null;
  uploadedAt?: string | null;
  processedAt?: string | null;
  tags?: string[];
  aiAnalysis?: DocumentAIAnalysis | null;
  ai_analysis?: DocumentAIAnalysis | null;
  precedents?: DocumentPrecedentItem[];
  statutory_crosswalks?: Array<{ provision: string; old_law_mapping?: string }>;
  metadata?: Record<string, unknown> | null;
}

export interface DocumentDetail extends CaseDocument {
  extractedText?: string | null;
  pagesText?: Array<{ page: number; text: string }> | null;
  entities?: Array<{ type: string; value: string }> | null;
  evidence?: Array<{ id: string; excerpt: string; documentId?: string | null }> | null;
  metadata?: Record<string, unknown> | null;
}

export interface ImportantFactsResponse {
  facts: string[];
  pageReferences: Array<{ page: number; excerpt: string }>;
}

/* --------------------------------------------------------- history types */
export interface HistoryEntry {
  id: string;
  caseId: string;
  action: string;
  type: string;
  title: string;
  href?: string | null;
  detail?: string | null;
  caseTitle?: string | null;
  createdAt: string;
  userId?: string | null;
}

/* --------------------------------------------------------- similar cases */
export interface SimilarCase {
  id: string;
  title: string;
  similarity: number;
  status: CaseStatusValue;
  language?: CaseLanguage | null;
  url?: string | null;
  court?: string | null;
  date?: string | null;
  citation?: string | null;
  provisions?: (string | { provision?: string; section?: string; act?: string })[] | null;
  reason?: string | null;
  excerpt?: string | null;
  relevance?: number | string | null;
  source?: string | null;
  comparison?: { overall_assessment?: string | null; evidence_coverage?: string | null; limitations?: string[] } | null;
}

/* --------------------------------------------------------- courtroom types */
export type CourtroomSpeaker =
  | "user"
  | "opposing_counsel"
  | "judge"
  | "witness"
  | "legal_research"
  | "court_clerk"
  | "evaluator"
  | string;

export interface CourtroomVoicePreferences {
  languagePreference: "auto" | "en-IN" | "hi-IN" | "bilingual";
  accent: "en-IN" | "hi-IN" | "bilingual";
  voiceGender: "female" | "male" | "neutral";
  voiceStyle: "natural" | "formal" | "measured" | "slower_legal";
  speakingRate: number;
  agentVoiceVariation: boolean;
  cameraEnabled: boolean;
}

export interface CourtroomRound {
  id?: string;
  round?: number;
  stage?: string | null;
  speaker: CourtroomSpeaker;
  content: string;
  createdAt?: string | null;
  citations?: Citation[] | any[];
  agentResult?: any;
}

export interface CourtroomEvaluation {
  status?: string | null;
  errors: string[];
  warnings: string[];
  overall?: number | null;
  overallMax?: number | null;
  summary?: string | null;
  unresolvedContradictions?: string[] | null;
  missingInformation?: string[] | null;
  improvements?: string[] | null;
  limitations?: string[] | null;
  simulationDisclaimer?: string | null;
  language?: string | null;
  criteria: Array<{
    key: string;
    label: string;
    score: number | null;
    max?: number | null;
    feedback?: string | null;
    assessable?: boolean | null;
    deficiencies: string[];
  }>;
  strengths?: string[];
  weaknesses?: string[];
  unaddressedIssues?: string[];
  unsupportedClaims?: string[];
  unverifiedAuthorities?: string[];
}

export interface CourtroomSession {
  id: string;
  caseId: string;
  status: "setup" | "in_progress" | "completed" | "abandoned";
  position?: "petitioner" | "respondent" | null;
  completedAt?: string | null;
  awaiting?: string | null;
  voicePreferences?: CourtroomVoicePreferences | null;
  sessionConfig?: Record<string, any> | null;
  rounds: CourtroomRound[];
  evaluation?: CourtroomEvaluation | null;
  createdAt?: string | null;
  updatedAt?: string | null;
}

export type CourtroomQAResult = "passed" | "warning" | "failed" | "not_checked" | "unable_to_determine" | string;

export interface CourtroomQACheck {
  id?: string;
  key?: string;
  name?: string;
  label?: string;
  category?: string;
  result: CourtroomQAResult;
  status?: string;
  details?: string | null;
  message?: string | null;
  explanation?: string | null;
  findings?: string[];
  remediation?: string | null;
  relatedReference?: string | null;
  correctiveAction?: string | null;
  checkedAt?: string | null;
}

export interface CourtroomQA {
  sessionId?: string;
  sessionStatus?: string;
  evaluationStatus?: string;
  disclaimer?: string;
  provenance?: any;
  checks: CourtroomQACheck[];
  evidenceReferences: any[];
  auditEvents: any[];
  question?: string;
  answer?: string;
  confidence?: number | null;
  sources?: string[];
}

export interface CourtroomReport {
  sessionId: string;
  session?: any;
  summary?: string;
  score?: number | null;
  case?: any;
  agents?: any[];
  findings?: any;
  hearingTurns?: any[];
  evidenceRegister?: any[];
  limitations?: string[];
  applicationName?: string;
  title?: string;
  reportStatus?: string;
  evaluationAt?: string;
  executiveSummary?: string[];
  hearingSummary?: string | any;
  provenance?: any;
  disclaimer?: string;
  strengths?: string[];
  weaknesses?: string[];
  recommendations?: string[];
  generatedAt?: string;
}

/* --------------------------------------------------------- analysis types */
export interface AnalysisReport {
  caseId: string;
  query: string;
  status: string;
  outcome: string;
  summary?: string | null;
  facts?: Array<{ text: string; page?: number | null }> | null;
  legalIssues?: Array<string> | null;
  answer?: string | null;
  shortAnswer?: string | null;
  legalPrinciples?: string | null;
  supportingSources?: string | null;
  conflictsAndGaps?: string | null;
  limitations?: string | null;
  relevantSections?: Array<{ title: string; excerpt: string; page?: number | null; provision?: string | null; act?: string | null; note?: string | null }> | null;
  evidence?: Array<{ id: string; label: string; excerpt: string; page?: number | null }> | null;
  similarCases?: Array<{ id: string; title: string; court?: string | null; date?: string | null; citation?: string | null; url?: string | null; reason?: string | null }> | null;
  reasoning?: string | null;
  generatedAt?: string | null;
  failureReason?: string | null;
  agents?: Array<{ name: string; confidence?: number | null; role?: string | null }> | null;
  confidence?: number | null;
  sources: Array<{
    id: string;
    label?: string | null;
    title?: string | null;
    documentId?: string | null;
    chunkId?: string | null;
    page?: number | null;
    citation?: string | null;
    url?: string | null;
    retrievalMethod?: string | null;
    status?: string | null;
    supportStatus?: string | null;
    reason?: string | null;
    excerpt?: string | null;
  }>;
  evidenceCount: number;
  warnings: string[];
  documentTitle?: string | null;
  entities?: Array<{ type: string; value: string }> | null;
  documentReference?: string | null;
  documentClassification?: {
    label: string;
    category?: string;
    confidence: number;
    description?: string;
    needsReview?: boolean;
  } | null;
  overallRiskScore?: number | null;
  overallRiskLevel?: "high" | "medium" | "low" | null;
  favorabilityScore?: number | null;
  favorabilityLabel?: string | null;
  clauseDistribution?: {
    high: number;
    medium: number;
    low: number;
    total: number;
  } | null;
  topIssues?: Array<{
    id: number;
    title: string;
    detail: string;
    severity?: "high" | "medium" | "low";
  }> | null;
  missingChecklist?: Array<{
    id: number;
    title: string;
    expected?: string;
    severity?: "high" | "medium" | "low";
  }> | null;
  legalNerEntities?: Array<{
    text: string;
    label: string;
    confidence?: number;
    start?: number;
    end?: number;
  }> | null;
  precedentsWithConfidence?: Array<{
    id?: string;
    title: string;
    citation: string;
    court: string;
    year?: string;
    confidence: number;
    relevance: string;
    ratioDecidendi?: string;
    url?: string;
  }> | null;
  statutoryProvisionsWithConfidence?: Array<{
    act: string;
    provision: string;
    crosswalk2023?: string;
    title: string;
    confidence: number;
    rationale: string;
  }> | null;
  draftingSuggestions?: Array<{
    id: string;
    title: string;
    category: string;
    rationale: string;
    suggestedClause: string;
    severity: "critical" | "recommended" | "optional";
  }> | null;
  documentClauses?: Array<{
    id: string;
    title: string;
    category: string;
    severity: "high" | "medium" | "low";
    originalText: string;
    issueSummary?: string;
    recommendation?: string;
  }> | null;
  proactiveSuggestions?: Array<string> | null;
}

