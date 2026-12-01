"""Errors raised by the eCourtsIndia provider client.

The hierarchy separates the failures that must never be retried from
the ones that may be retried. The messages are deliberately short: they
are written for a log or an API response and never carry the API key,
the search text or the body of a provider response.
"""

from __future__ import annotations


class ECourtsError(RuntimeError):
    """Base class for every eCourtsIndia provider error."""


class ECourtsConfigurationError(ECourtsError):
    """The provider is not configured or is switched off.

    Configuration failures are permanent: repeating the same request
    produces the same result.
    """


class ECourtsProviderDisabled(ECourtsConfigurationError):
    """The provider is switched off in the current configuration."""


class ECourtsNotConfigured(ECourtsConfigurationError):
    """The provider has no API key."""


class ECourtsAuthenticationError(ECourtsError):
    """The provider rejected the supplied credentials."""


class ECourtsRequestError(ECourtsError):
    """The provider rejected the request itself."""


class ECourtsRateLimitedError(ECourtsError):
    """The provider asked the caller to slow down."""


class ECourtsUnavailableError(ECourtsError):
    """The provider could not be reached."""


class ECourtsTimeoutError(ECourtsUnavailableError):
    """The provider did not answer in time.

    A timeout is a form of unavailability, so the error is also an
    ``ECourtsUnavailableError``. It is kept separate because the caller
    reports a timeout differently from a refused connection.
    """


class ECourtsResponseError(ECourtsError):
    """The provider returned a response that could not be used."""