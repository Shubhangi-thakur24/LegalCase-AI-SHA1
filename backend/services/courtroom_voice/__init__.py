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

__all__ = [
    "CourtroomVoiceAgent",
    "GeminiLiveClient",
    "LiveAgentConfig",
    "FunctionSchema",
    "AudioChunk",
    "ToolCall",
    "create_courtroom_voice_agent",
]