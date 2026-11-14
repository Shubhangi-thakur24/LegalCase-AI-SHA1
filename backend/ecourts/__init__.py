"""Live court records from the eCourtsIndia Partner API.

The package holds the provider configuration, the provider client and
the shared schemas for normalized court records. The orchestration
agent that uses this client lives in
``backend.agent_orchestration.agents.ecourts_agent``.
"""

from backend.ecourts.client import (
    ECourtsClient,
    dedup_key,
    render_case_record,
    validate_record,
)
from backend.ecourts.config import (
    CAPABILITIES_PATH,
    ECourtsProviderConfig,
    LEGISLATION_PATH,
    SEARCH_PATH,
    VERIFIED_ENDPOINTS,
    get_ecourts_config,
    reset_ecourts_config,
)
from backend.ecourts.errors import (
    ECourtsAuthenticationError,
    ECourtsConfigurationError,
    ECourtsError,
    ECourtsNotConfigured,
    ECourtsProviderDisabled,
    ECourtsRateLimitedError,
    ECourtsRequestError,
    ECourtsResponseError,
    ECourtsTimeoutError,
    ECourtsUnavailableError,
)
from backend.ecourts.schemas import (
    CapabilitiesResponse,
    CaseRecord,
    CaseSearchResponse,
    DateRangeValidation,
)

__all__ = [
    "CAPABILITIES_PATH",
    "CapabilitiesResponse",
    "CaseRecord",
    "CaseSearchResponse",
    "DateRangeValidation",
    "ECourtsAuthenticationError",
    "ECourtsClient",
    "ECourtsConfigurationError",
    "ECourtsError",
    "ECourtsNotConfigured",
    "ECourtsProviderConfig",
    "ECourtsProviderDisabled",
    "ECourtsRateLimitedError",
    "ECourtsRequestError",
    "ECourtsResponseError",
    "ECourtsTimeoutError",
    "ECourtsUnavailableError",
    "LEGISLATION_PATH",
    "SEARCH_PATH",
    "VERIFIED_ENDPOINTS",
    "dedup_key",
    "get_ecourts_config",
    "render_case_record",
    "reset_ecourts_config",
    "validate_record",
]