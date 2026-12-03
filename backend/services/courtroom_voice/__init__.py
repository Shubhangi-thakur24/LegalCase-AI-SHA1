"""
Courtroom Voice Package

Real-time voice interaction using Gemini Live API with non-blocking function calling.
"""

from .agent import (
    CourtroomVoiceAgent,
    GeminiLiveClient,
    LiveAgentConfig,
    FunctionSchema,
    AudioChunk,
    ToolCall,
    create_courtroom_voice_agent,
)
from .provider import (
    CourtroomVoiceProvider,
    DEFAULT_VOICE_CONFIG,
    VERIFIED_INDIAN_VOICES,
    courtroom_voice_provider,
    detect_indian_language,
    normalize_voice_config,
)

__all__ = [
    "CourtroomVoiceAgent",
    "GeminiLiveClient",
    "LiveAgentConfig",
    "FunctionSchema",
    "AudioChunk",
    "ToolCall",
    "create_courtroom_voice_agent",
    "CourtroomVoiceProvider",
    "DEFAULT_VOICE_CONFIG",
    "VERIFIED_INDIAN_VOICES",
    "courtroom_voice_provider",
    "detect_indian_language",
    "normalize_voice_config",
]