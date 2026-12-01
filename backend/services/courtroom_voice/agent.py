from __future__ import annotations

import asyncio
import base64
import json
import logging
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, AsyncIterator, Callable, Optional
from urllib.parse import urlencode

import websockets
from websockets.client import WebSocketClientProtocol

from backend.core.config import get_settings

logger = logging.getLogger(__name__)


class LiveAPIEventType(str, Enum):
    SETUP = "setup"
    CONTENT = "content"
    TOOL_CALL = "tool_call"
    TOOL_RESPONSE = "tool_response"
    INTERRUPT = "interrupt"
    END = "end"


class LiveAPIServerEvent(str, Enum):
    SETUP_COMPLETE = "setup_complete"
    CONTENT_START = "content_start"
    CONTENT_PART = "content_part"
    CONTENT_END = "content_end"
    TOOL_CALL = "tool_call"
    TOOL_RESPONSE = "tool_response"
    INTERRUPTED = "interrupted"
    ERROR = "error"
    USAGE = "usage"
    SESSION_END = "session_end"


@dataclass
class FunctionSchema:
    name: str
    description: str
    parameters: dict[str, Any]


@dataclass
class ToolConfig:
    function_calling_config: dict[str, Any] = field(default_factory=lambda: {"mode": "AUTO"})


@dataclass
class LiveAgentConfig:
    model: str = "gemini-3.8-live"
    voice: str = "Puck"
    language: str = "en"
    temperature: float = 0.7
    max_tokens: int = 4096
    system_instruction: str = ""
    tools: list[FunctionSchema] = field(default_factory=list)
    response_modalities: list[str] = field(default_factory=lambda: ["AUDIO"])


@dataclass
class AudioChunk:
    data: bytes
    mime_type: str
    sequence: int


@dataclass
class ToolCall:
    call_id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LiveAgentResponse:
    audio_chunks: list[AudioChunk] = field(default_factory=list)
    tool_calls: list[ToolCall] = field(default_factory=list)
    text_content: str = ""
    interrupted: bool = False
    error: str | None = None


class GeminiLiveClient:
    BASE_URL = "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"

    def __init__(
        self,
        api_key: str,
        config: LiveAgentConfig,
        on_audio: Callable[[AudioChunk], None] | None = None,
        on_tool_call: Callable[[ToolCall], None] | None = None,
        on_text: Callable[[str], None] | None = None,
        on_interrupt: Callable[[], None] | None = None,
        on_error: Callable[[str], None] | None = None,
    ):
        self.api_key = api_key
        self.config = config
        self.on_audio = on_audio
        self.on_tool_call = on_tool_call
        self.on_text = on_text
        self.on_interrupt = on_interrupt
        self.on_error = on_error

        self._ws: WebSocketClientProtocol | None = None
        self._connected = False
        self._session_handle: str | None = None
        self._receive_task: asyncio.Task | None = None
        self._pending_tool_calls: dict[str, ToolCall] = {}
        self._audio_sequence = 0

    @property
    def is_connected(self) -> bool:
        return self._connected and self._ws is not None and not self._ws.closed

    async def connect(self) -> None:
        if self.is_connected:
            return

        params = urlencode({"key": self.api_key})
        url = f"{self.BASE_URL}?{params}"

        try:
            self._ws = await websockets.connect(
                url,
                ping_interval=20,
                ping_timeout=10,
                close_timeout=5,
            )
            self._connected = True

            setup_msg = self._build_setup_message()
            await self._ws.send(json.dumps(setup_msg))

            self._receive_task = asyncio.create_task(self._receive_loop())
            logger.info("Gemini Live API connection established")

        except Exception as exc:
            self._connected = False
            logger.error("Failed to connect to Gemini Live API: %s", exc)
            raise

    def _build_setup_message(self) -> dict[str, Any]:
        tools = []
        for fn in self.config.tools:
            tools.append({
                "function_declarations": [{
                    "name": fn.name,
                    "description": fn.description,
                    "parameters": fn.parameters,
                }]
            })

        system_instruction = self.config.system_instruction
        if system_instruction:
            system_instruction = {"parts": [{"text": system_instruction}]}

        return {
            "setup": {
                "model": f"models/{self.config.model}",
                "generation_config": {
                    "temperature": self.config.temperature,
                    "max_output_tokens": self.config.max_tokens,
                    "response_modalities": self.config.response_modalities,
                    "speech_config": {
                        "voice_config": {
                            "prebuilt_voice_config": {
                                "voice_name": self.config.voice
                            }
                        }
                    },
                },
                "system_instruction": system_instruction,
                "tools": tools if tools else None,
                "tool_config": {
                    "function_calling_config": {"mode": "AUTO"}
                } if tools else None,
            }
        }

    async def _receive_loop(self) -> None:
        try:
            async for message in self._ws:
                try:
                    data = json.loads(message)
                    await self._handle_server_message(data)
                except json.JSONDecodeError:
                    logger.warning("Received invalid JSON from Live API")
                except Exception as exc:
                    logger.error("Error processing server message: %s", exc)
                    if self.on_error:
                        self.on_error(str(exc))
        except websockets.exceptions.ConnectionClosed:
            logger.info("Live API connection closed")
            self._connected = False
        except Exception as exc:
            logger.error("Receive loop error: %s", exc)
            self._connected = False
            if self.on_error:
                self.on_error(str(exc))

    async def _handle_server_message(self, data: dict[str, Any]) -> None:
        if "setupComplete" in data:
            self._session_handle = data["setupComplete"].get("sessionHandle")
            logger.debug("Setup complete, session: %s", self._session_handle)

        elif "serverContent" in data:
            content = data["serverContent"]

            if "modelTurn" in content:
                for part in content["modelTurn"].get("parts", []):
                    if "inlineData" in part:
                        inline = part["inlineData"]
                        audio_data = base64.b64decode(inline["data"])
                        chunk = AudioChunk(
                            data=audio_data,
                            mime_type=inline.get("mimeType", "audio/pcm"),
                            sequence=self._audio_sequence,
                        )
                        self._audio_sequence += 1
                        if self.on_audio:
                            self.on_audio(chunk)

                    elif "text" in part:
                        if self.on_text:
                            self.on_text(part["text"])

                    elif "functionCall" in part:
                        fn_call = part["functionCall"]
                        tool_call = ToolCall(
                            call_id=fn_call.get("id", str(uuid.uuid4())),
                            name=fn_call.get("name", ""),
                            arguments=fn_call.get("args", {}),
                        )
                        self._pending_tool_calls[tool_call.call_id] = tool_call
                        if self.on_tool_call:
                            self.on_tool_call(tool_call)

            if content.get("turnComplete"):
                logger.debug("Model turn complete")

            if content.get("interrupted"):
                logger.debug("Model turn interrupted")
                if self.on_interrupt:
                    self.on_interrupt()

        elif "toolCall" in data:
            tool_call_data = data["toolCall"]
            tool_call = ToolCall(
                call_id=tool_call_data.get("id", str(uuid.uuid4())),
                name=tool_call_data.get("name", ""),
                arguments=tool_call_data.get("args", {}),
            )
            self._pending_tool_calls[tool_call.call_id] = tool_call
            if self.on_tool_call:
                self.on_tool_call(tool_call)

        elif "toolCallCancellation" in data:
            call_id = data["toolCallCancellation"].get("id")
            if call_id in self._pending_tool_calls:
                del self._pending_tool_calls[call_id]

        elif "usageMetadata" in data:
            usage = data["usageMetadata"]
            logger.debug("Usage: %s", usage)

        elif "error" in data:
            error = data["error"]
            msg = f"Live API error: {error.get('message', 'Unknown error')}"
            logger.error(msg)
            if self.on_error:
                self.on_error(msg)

    async def send_audio(self, audio_data: bytes, mime_type: str = "audio/pcm") -> None:
        if not self.is_connected:
            raise RuntimeError("Not connected to Live API")

        b64_data = base64.b64encode(audio_data).decode("ascii")
        message = {
            "realtimeInput": {
                "mediaChunks": [{
                    "mimeType": mime_type,
                    "data": b64_data,
                }]
            }
        }
        await self._ws.send(json.dumps(message))

    async def send_text(self, text: str) -> None:
        if not self.is_connected:
            raise RuntimeError("Not connected to Live API")

        message = {
            "clientContent": {
                "turns": [{
                    "role": "user",
                    "parts": [{"text": text}]
                }]
            }
        }
        await self._ws.send(json.dumps(message))

    async def send_tool_response(self, call_id: str, result: dict[str, Any]) -> None:
        if not self.is_connected:
            raise RuntimeError("Not connected to Live API")

        message = {
            "toolResponse": {
                "functionResponses": [{
                    "id": call_id,
                    "response": result,
                }]
            }
        }
        await self._ws.send(json.dumps(message))
        if call_id in self._pending_tool_calls:
            del self._pending_tool_calls[call_id]

    async def interrupt(self) -> None:
        if not self.is_connected:
            return

        message = {"clientContent": {"turns": []}}
        await self._ws.send(json.dumps(message))

    async def close(self) -> None:
        self._connected = False
        if self._receive_task:
            self._receive_task.cancel()
            try:
                await self._receive_task
            except asyncio.CancelledError:
                pass
        if self._ws and not self._ws.closed:
            await self._ws.close()
        logger.info("Gemini Live API connection closed")


class CourtroomVoiceAgent:
    def __init__(
        self,
        case_id: str,
        session_id: str,
        user_role: str,
        api_key: str | None = None,
        config: LiveAgentConfig | None = None,
    ):
        self.case_id = case_id
        self.session_id = session_id
        self.user_role = user_role
        self.config = config or self._default_config(user_role)

        settings = get_settings()
        self.api_key = api_key or getattr(settings, "gemini_api_key", None)
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY is required for Live API")

        self.client = GeminiLiveClient(
            api_key=self.api_key,
            config=self.config,
            on_audio=self._on_audio,
            on_tool_call=self._on_tool_call,
            on_text=self._on_text,
            on_interrupt=self._on_interrupt,
            on_error=self._on_error,
        )

        self.on_audio_output: Callable[[AudioChunk], None] | None = None
        self.on_transcript: Callable[[str], None] | None = None
        self.on_tool_call: Callable[[ToolCall], None] | None = None
        self.on_interruption: Callable[[], None] | None = None
        self.on_error: Callable[[str], None] | None = None

        self._audio_buffer: list[AudioChunk] = []
        self._transcript_buffer: list[str] = []
        self._tool_results: dict[str, dict] = {}

    def _default_config(self, user_role: str) -> LiveAgentConfig:
        settings = get_settings()
        voice = getattr(settings, "gemini_live_voice", "Puck")

        role_instructions = {
            "lawyer": """You are an experienced Indian Senior Advocate presenting arguments in court.
                Speak clearly, cite specific legal provisions (BNS, BNSS, BSA, CPC, Constitution),
                and reference case law. Use formal legal language with Hindi/English as appropriate.
                Never fabricate cases or citations. If uncertain, say so.""",
            "judge": """You are a Judicial Officer presiding over a hearing in an Indian court.
                Ask clarifying questions, assess arguments on merits, apply relevant precedents.
                Maintain judicial decorum. Explain legal reasoning in accessible language.
                Reference BNSS/BNS/BSA provisions and Supreme Court/High Court judgments.""",
            "witness": """You are a witness giving hypothetical testimony in an Indian court proceeding.
                Answer questions based only on the case facts provided to you.
                Be truthful, concise, and say 'I do not recall' when appropriate.
                Do not speculate or offer legal opinions.""",
        }

        return LiveAgentConfig(
            model=getattr(settings, "gemini_live_model", "gemini-3.8-live"),
            voice=voice,
            language="en",
            temperature=0.3,
            system_instruction=role_instructions.get(user_role, role_instructions["lawyer"]),
            tools=self._get_courtroom_tools(),
            response_modalities=["AUDIO"],
        )

    def _get_courtroom_tools(self) -> list[FunctionSchema]:
        return [
            FunctionSchema(
                name="retrieve_case_evidence",
                description="Retrieve specific evidence from the case record by document ID or section reference",
                parameters={
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Search query for evidence"},
                        "document_id": {"type": "string", "description": "Specific document ID if known"},
                        "section": {"type": "string", "description": "Legal section reference (e.g., BNSS 480)"},
                    },
                    "required": ["query"],
                },
            ),
            FunctionSchema(
                name="check_precedent",
                description="Check binding Supreme Court or High Court precedent on a legal issue",
                parameters={
                    "type": "object",
                    "properties": {
                        "legal_issue": {"type": "string", "description": "Legal issue to research"},
                        "provision": {"type": "string", "description": "Statutory provision (e.g., Article 21, BNSS 480)"},
                    },
                    "required": ["legal_issue"],
                },
            ),
            FunctionSchema(
                name="verify_citation",
                description="Verify if a citation exists in the case record and matches the source",
                parameters={
                    "type": "object",
                    "properties": {
                        "citation": {"type": "string", "description": "Citation to verify"},
                        "source_document_id": {"type": "string", "description": "Document ID to check against"},
                    },
                    "required": ["citation"],
                },
            ),
            FunctionSchema(
                name="get_case_metadata",
                description="Get case metadata: title, number, court, parties, stage",
                parameters={
                    "type": "object",
                    "properties": {},
                    "required": [],
                },
            ),
        ]

    async def start(self) -> None:
        await self.client.connect()
        logger.info("Courtroom voice agent started for case %s, session %s", self.case_id, self.session_id)

    async def stop(self) -> None:
        await self.client.close()
        logger.info("Courtroom voice agent stopped")

    def _on_audio(self, chunk: AudioChunk) -> None:
        self._audio_buffer.append(chunk)
        if self.on_audio_output:
            self.on_audio_output(chunk)

    def _on_tool_call(self, tool_call: ToolCall) -> None:
        logger.info("Tool call received: %s(%s)", tool_call.name, tool_call.arguments)
        asyncio.create_task(self._execute_tool(tool_call))

    def _on_text(self, text: str) -> None:
        self._transcript_buffer.append(text)
        if self.on_transcript:
            self.on_transcript(text)

    def _on_interrupt(self) -> None:
        logger.debug("Model interrupted")
        if self.on_interruption:
            self.on_interruption()

    def _on_error(self, error: str) -> None:
        logger.error("Voice agent error: %s", error)
        if self.on_error:
            self.on_error(error)

    async def _execute_tool(self, tool_call: ToolCall) -> None:
        try:
            result = await self._dispatch_tool(tool_call.name, tool_call.arguments)
            self._tool_results[tool_call.call_id] = result
            await self.client.send_tool_response(tool_call.call_id, result)
        except Exception as exc:
            logger.error("Tool execution failed: %s", exc)
            error_result = {"error": str(exc)}
            self._tool_results[tool_call.call_id] = error_result
            await self.client.send_tool_response(tool_call.call_id, error_result)

    async def _dispatch_tool(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        handlers = {
            "retrieve_case_evidence": self._tool_retrieve_evidence,
            "check_precedent": self._tool_check_precedent,
            "verify_citation": self._tool_verify_citation,
            "get_case_metadata": self._tool_get_metadata,
        }
        handler = handlers.get(name)
        if not handler:
            return {"error": f"Unknown tool: {name}"}
        return await handler(args)

    async def _tool_retrieve_evidence(self, args: dict[str, Any]) -> dict[str, Any]:
        return {
            "evidence": [],
            "message": f"Evidence retrieval for: {args.get('query', '')}",
            "note": "Integrate with case retrieval service",
        }

    async def _tool_check_precedent(self, args: dict[str, Any]) -> dict[str, Any]:
        return {
            "precedents": [],
            "message": f"Precedent check for: {args.get('legal_issue', '')}",
            "note": "Integrate with precedent retrieval service",
        }

    async def _tool_verify_citation(self, args: dict[str, Any]) -> dict[str, Any]:
        from backend.agents.citation_verification.verifier import verify

        citation = str(args.get("citation", "")).strip()
        if not citation:
            return {"verification_status": "unverified", "error": "A citation is required."}
        result = verify(citation)
        return {
            **result.model_dump(),
            "verification_status": "unverified",
            "verified": False,
            "note": "Only citation syntax was checked; authoritative existence, metadata, and current validity were not confirmed.",
        }

    async def _tool_get_metadata(self, args: dict[str, Any]) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "session_id": self.session_id,
            "user_role": self.user_role,
        }

    async def send_audio(self, audio_data: bytes, mime_type: str = "audio/pcm") -> None:
        await self.client.send_audio(audio_data, mime_type)

    async def send_text(self, text: str) -> None:
        await self.client.send_text(text)

    async def interrupt(self) -> None:
        await self.client.interrupt()

    def get_audio_buffer(self) -> list[AudioChunk]:
        return self._audio_buffer.copy()

    def get_transcript(self) -> str:
        return " ".join(self._transcript_buffer)

    def clear_buffers(self) -> None:
        self._audio_buffer.clear()
        self._transcript_buffer.clear()


async def create_courtroom_voice_agent(
    case_id: str,
    session_id: str,
    user_role: str,
    api_key: str | None = None,
    config: LiveAgentConfig | None = None,
) -> CourtroomVoiceAgent:
    agent = CourtroomVoiceAgent(
        case_id=case_id,
        session_id=session_id,
        user_role=user_role,
        api_key=api_key,
        config=config,
    )
    await agent.start()
    return agent
