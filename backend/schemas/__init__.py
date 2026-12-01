"""Centralized schema exports for LegalCase AI backend."""

from backend.schemas.ai_case import AICaseDraftRequest, AICaseDraftResponse
from backend.schemas.auth import (
    FirebaseLinkRequest,
    FirebaseLoginRequest,
    ForgotPasswordRequest,
    LoginRequest,
    OTPRequest,
    OTPSendDelivery,
    OTPSendResponse,
    PatchProfileRequest,
    PhoneNumberRequest,
    PhoneOTPVerifyRequest,
    RefreshResponse,
    RegisterRequest,
    RegisterResponse,
    ResendVerificationRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserResponse,
    VerifyEmailRequest,
)
from backend.schemas.case import CaseCreate, CaseListResponse, CaseResponse, CaseUpdate
from backend.schemas.case_analysis import (
    AnalysisCitationResponse,
    AnalysisEvidenceResponse,
    CaseAnalysisReportResponse,
    CaseAnalysisRequest,
    RelevantSectionResponse,
    SimilarCaseResponse,
)
from backend.schemas.case_chat import CaseChatCitation, CaseChatRequest
from backend.schemas.courtroom import (
    CourtroomArgumentCreate,
    CourtroomPosition,
    CourtroomSessionCreate,
    CourtroomSourceReference,
    CourtroomStatus,
)
from backend.schemas.document import DocumentResponse
from backend.schemas.ecourts import ECourtsCaseResponse, ECourtsSearchRequest
from backend.schemas.important_facts import ImportantFact, ImportantFactsResponse
from backend.schemas.legal_research import (
    LegalResearchRequest,
    LegalResearchResponse,
    ResearchSourceResponse,
)
from backend.schemas.legal_sources import LegalSourceListResponse, LegalSourceResponse
from backend.schemas.search import (
    SearchCapability,
    SearchMode,
    SearchRequest,
    SearchResponse,
    SearchResultSource,
)
from backend.schemas.web_research import (
    WebResearchRequest,
    WebResearchResponse,
    WebResearchSource,
)

__all__ = [
    "AICaseDraftRequest",
    "AICaseDraftResponse",
    "FirebaseLinkRequest",
    "FirebaseLoginRequest",
    "ForgotPasswordRequest",
    "LoginRequest",
    "OTPRequest",
    "OTPSendDelivery",
    "OTPSendResponse",
    "PatchProfileRequest",
    "PhoneNumberRequest",
    "PhoneOTPVerifyRequest",
    "RefreshResponse",
    "RegisterRequest",
    "RegisterResponse",
    "ResendVerificationRequest",
    "ResetPasswordRequest",
    "TokenResponse",
    "UserResponse",
    "VerifyEmailRequest",
    "CaseCreate",
    "CaseListResponse",
    "CaseResponse",
    "CaseUpdate",
    "AnalysisCitationResponse",
    "AnalysisEvidenceResponse",
    "CaseAnalysisReportResponse",
    "CaseAnalysisRequest",
    "RelevantSectionResponse",
    "SimilarCaseResponse",
    "CaseChatCitation",
    "CaseChatRequest",
    "CourtroomArgumentCreate",
    "CourtroomPosition",
    "CourtroomSessionCreate",
    "CourtroomSourceReference",
    "CourtroomStatus",
    "DocumentResponse",
    "ECourtsCaseResponse",
    "ECourtsSearchRequest",
    "ImportantFact",
    "ImportantFactsResponse",
    "LegalResearchRequest",
    "LegalResearchResponse",
    "ResearchSourceResponse",
    "LegalSourceListResponse",
    "LegalSourceResponse",
    "SearchCapability",
    "SearchMode",
    "SearchRequest",
    "SearchResponse",
    "SearchResultSource",
    "WebResearchRequest",
    "WebResearchResponse",
    "WebResearchSource",
]
