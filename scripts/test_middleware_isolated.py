import time
import uuid
import re
from typing import Any
from contextvars import ContextVar
from starlette.datastructures import Headers
from starlette.types import Message, Receive, Scope, Send
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="")
_SAFE_REQUEST_ID_REGEX = re.compile(r"^[A-Za-z0-9_\-\.]{8,64}$")

class RequestIDMiddleware:
    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        incoming_id = headers.get("x-request-id") or headers.get("x-correlation-id") or ""
        incoming_id = incoming_id.strip()

        if incoming_id and _SAFE_REQUEST_ID_REGEX.match(incoming_id):
            request_id = incoming_id
        else:
            request_id = str(uuid.uuid4())

        if "state" not in scope:
            scope["state"] = {}
        scope["state"]["request_id"] = request_id

        token = request_id_ctx.set(request_id)

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers_list = list(message.get("headers", []))
                headers_list.append((b"x-request-id", request_id.encode("latin-1")))
                message["headers"] = headers_list
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            request_id_ctx.reset(token)

class StructuredLoggingMiddleware:
    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        t0 = time.perf_counter()
        status_code = 500

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message.get("status", 200)
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            duration_ms = round((time.perf_counter() - t0) * 1000, 2)
            state = scope.get("state", {})
            req_id = state.get("request_id", "-")
            print(f"  [ACCESS LOG] {scope.get('method')} {scope.get('path')} status={status_code} in {duration_ms}ms (req_id={req_id})", flush=True)

test_app = FastAPI()
test_app.add_middleware(StructuredLoggingMiddleware)
test_app.add_middleware(RequestIDMiddleware)

@test_app.get("/ping")
def ping(req: Request):
    return {"ping": "pong", "req_id": req.state.request_id}

client = TestClient(test_app)
print("Sending test request...", flush=True)
resp = client.get("/ping")
print(f"Result: {resp.status_code}, Body: {resp.json()}, Header: {resp.headers.get('X-Request-ID')}", flush=True)
