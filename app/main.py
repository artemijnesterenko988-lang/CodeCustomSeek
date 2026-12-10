from __future__ import annotations

import os
import time
import uuid
from pathlib import Path
from typing import Any, Literal

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

APP_NAME = "CodeGateSeek"
VERSION = "0.1.0"
HF_API_URL = os.getenv("HF_API_URL", "https://router.huggingface.co/v1/chat/completions")
HF_TOKEN = os.getenv("HF_TOKEN", "").strip()
HF_MODEL_ID = os.getenv("HF_MODEL_ID", "deepseek-ai/DeepSeek-V4.1-Flash:cheapest")
PUBLIC_MODEL_NAME = os.getenv("CODEGATESEEK_MODEL_NAME", "codegateseek")
SERVICE_API_KEY = os.getenv("CODEGATESEEK_API_KEY", "").strip()
APP_ENV = os.getenv("APP_ENV", "development").lower()
MAX_MESSAGE_CHARS = int(os.getenv("MAX_MESSAGE_CHARS", "24000"))
MAX_OUTPUT_TOKENS = int(os.getenv("MAX_OUTPUT_TOKENS", "2048"))
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "120"))

app = FastAPI(
    title=APP_NAME,
    version=VERSION,
    description="CodeGateSeek — an OpenAI-compatible AI gateway for the CodeGate platform.",
)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1)


class ChatCompletionRequest(BaseModel):
    model: str = PUBLIC_MODEL_NAME
    messages: list[ChatMessage] = Field(min_length=1, max_length=80)
    temperature: float | None = Field(default=0.7, ge=0, le=2)
    max_tokens: int | None = Field(default=1024, ge=1, le=MAX_OUTPUT_TOKENS)
    stream: bool = False
    model_config = ConfigDict(extra="forbid")


def require_api_access(authorization: str | None = Header(default=None)) -> None:
    # Production deployments must set a private key before serving inference.
    if not SERVICE_API_KEY:
        if APP_ENV == "production":
            raise HTTPException(status_code=503, detail="Inference API key is not configured by the service administrator.")
        return
    expected = f"Bearer {SERVICE_API_KEY}"
    if authorization is None or not __import__("hmac").compare_digest(authorization, expected):
        raise HTTPException(status_code=401, detail="Invalid or missing API key.")


@app.get("/", include_in_schema=False)
async def home() -> FileResponse:
    page = STATIC_DIR / "index.html"
    if not page.exists():
        raise HTTPException(status_code=404, detail="Test page is not installed.")
    return FileResponse(page)


@app.get("/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": APP_NAME,
        "version": VERSION,
        "provider": "huggingface-inference-providers",
        "model": PUBLIC_MODEL_NAME,
        "inference_configured": bool(HF_TOKEN),
        "api_auth_configured": bool(SERVICE_API_KEY),
    }


@app.get("/v1/models", dependencies=[Depends(require_api_access)])
async def list_models() -> dict[str, Any]:
    return {
        "object": "list",
        "data": [
            {
                "id": PUBLIC_MODEL_NAME,
                "object": "model",
                "created": int(time.time()),
                "owned_by": "codegate",
            }
        ],
    }


@app.post("/v1/chat/completions", dependencies=[Depends(require_api_access)])
async def chat_completions(payload: ChatCompletionRequest, request: Request) -> dict[str, Any]:
    if not HF_TOKEN:
        raise HTTPException(
            status_code=503,
            detail="CodeGateSeek inference is not configured. The service administrator must add HF_TOKEN.",
        )
    if payload.stream:
        raise HTTPException(status_code=400, detail="Streaming is not supported in this first release. Set stream=false.")
    if payload.model not in {PUBLIC_MODEL_NAME, HF_MODEL_ID}:
        raise HTTPException(status_code=404, detail=f"Unknown model '{payload.model}'. Use '{PUBLIC_MODEL_NAME}'.")

    total_chars = sum(len(message.content) for message in payload.messages)
    if total_chars > MAX_MESSAGE_CHARS:
        raise HTTPException(status_code=413, detail=f"Conversation is too long. Maximum is {MAX_MESSAGE_CHARS} characters.")

    upstream_payload: dict[str, Any] = {
        "model": HF_MODEL_ID,
        "messages": [message.model_dump() for message in payload.messages],
        "stream": False,
        "max_tokens": min(payload.max_tokens or 1024, MAX_OUTPUT_TOKENS),
    }
    if payload.temperature is not None:
        upstream_payload["temperature"] = payload.temperature

    headers = {
        "Authorization": f"Bearer {HF_TOKEN}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            response = await client.post(HF_API_URL, headers=headers, json=upstream_payload)
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="The model provider timed out. Please try again.") from exc
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail="Could not reach the model provider.") from exc

    if response.status_code >= 400:
        # Do not expose provider headers, tokens, or internal stack traces.
        detail = "The model provider rejected the request."
        try:
            body = response.json()
            if isinstance(body, dict):
                error = body.get("error")
                if isinstance(error, dict):
                    detail = str(error.get("message") or detail)[:500]
                elif isinstance(error, str):
                    detail = error[:500]
        except ValueError:
            pass
        raise HTTPException(status_code=502, detail=detail)

    try:
        result = response.json()
        answer = result["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise HTTPException(status_code=502, detail="The model provider returned an unexpected response.") from exc

    return {
        "id": result.get("id", f"cgseek-{uuid.uuid4().hex}"),
        "object": "chat.completion",
        "created": result.get("created", int(time.time())),
        "model": PUBLIC_MODEL_NAME,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": answer},
                "finish_reason": result.get("choices", [{}])[0].get("finish_reason", "stop"),
            }
        ],
        "usage": result.get("usage", {}),
    }
