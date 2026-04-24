from __future__ import annotations

import json
import re
import threading
import traceback
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from .agent import AviationEngineAgent
from .auth import (
    AuthError,
    AuthStore,
    InvalidCredentialsError,
    RegistrationDisabledError,
    UserAlreadyExistsError,
)
from .config import AgentSettings


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


class AskRequest(BaseModel):
    question: str = Field(min_length=1)
    conversation_summary: str = ""
    conversation_id: str = ""
    enable_memory: bool = True
    enable_external_references: bool = True
    enable_engineering_priors: bool = True


class ExpandRequest(BaseModel):
    question: str = Field(min_length=1)


class BuildIndexRequest(BaseModel):
    force: bool = False
    max_pages_per_pdf: int | None = Field(default=None, ge=1)
    pdf_limit: int | None = Field(default=None, ge=1)
    match: str | None = None
    include_pdfs: list[str] = Field(default_factory=list)


class LoginRequest(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=8, max_length=128)


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)


@dataclass(slots=True)
class IndexJob:
    job_id: str
    status: str
    created_at: str
    updated_at: str
    request: dict[str, Any]
    result: dict[str, Any] | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "status": self.status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "request": self.request,
            "result": self.result,
            "error": self.error,
        }


class IndexJobRegistry:
    def __init__(self, agent: AviationEngineAgent) -> None:
        self.agent = agent
        self._jobs: dict[str, IndexJob] = {}
        self._lock = threading.Lock()

    def create_job(self, payload: BuildIndexRequest) -> IndexJob:
        job = IndexJob(
            job_id=uuid.uuid4().hex,
            status="queued",
            created_at=_now_iso(),
            updated_at=_now_iso(),
            request=payload.model_dump(),
        )
        with self._lock:
            self._jobs[job.job_id] = job

        thread = threading.Thread(target=self._run_job, args=(job.job_id,), daemon=True)
        thread.start()
        return job

    def get_job(self, job_id: str) -> IndexJob | None:
        with self._lock:
            return self._jobs.get(job_id)

    def latest_jobs(self, limit: int = 8) -> list[dict[str, Any]]:
        with self._lock:
            jobs = sorted(self._jobs.values(), key=lambda item: item.created_at, reverse=True)[:limit]
        return [job.to_dict() for job in jobs]

    def _run_job(self, job_id: str) -> None:
        job = self.get_job(job_id)
        if job is None:
            return
        self._update_job(job_id, status="running")
        try:
            request_payload = job.request
            result = self.agent.build_index(
                force=bool(request_payload.get("force", False)),
                max_pages_per_pdf=request_payload.get("max_pages_per_pdf"),
                pdf_limit=request_payload.get("pdf_limit"),
                match=request_payload.get("match"),
                include_pdfs=request_payload.get("include_pdfs") or None,
            )
            self._update_job(job_id, status="completed", result=result)
        except Exception:
            self._update_job(job_id, status="failed", error=traceback.format_exc())

    def _update_job(
        self,
        job_id: str,
        *,
        status: str,
        result: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> None:
        with self._lock:
            job = self._jobs[job_id]
            job.status = status
            job.updated_at = _now_iso()
            if result is not None:
                job.result = result
            if error is not None:
                job.error = error


def summarize_conversation(conversation_summary: str, question: str, answer: str) -> str:
    excerpt = re.sub(r"[#*_`>\[\]]", " ", answer.strip())
    excerpt = excerpt.replace("\n", " ")
    excerpt = re.sub(r"\s+", " ", excerpt)
    excerpt = excerpt[:280]
    entry = f"User: {question} | Agent: {excerpt}"
    if conversation_summary:
        summary = f"{conversation_summary} || {entry}"
    else:
        summary = entry
    return summary[-2400:]


def create_app(settings: AgentSettings | None = None) -> FastAPI:
    resolved_settings = settings or AgentSettings.load()
    agent = AviationEngineAgent(resolved_settings)
    auth_store = AuthStore(resolved_settings.auth)
    templates = Jinja2Templates(directory=str(Path(__file__).with_name("templates")))
    app = FastAPI(title="Aviation Engine Agent")
    app.mount("/static", StaticFiles(directory=str(Path(__file__).with_name("static"))), name="static")
    app.state.agent = agent
    app.state.jobs = IndexJobRegistry(agent)
    app.state.auth = auth_store

    def auth_state_payload(request: Request | None = None, *, username: str = "") -> dict[str, Any]:
        auth_status = auth_store.status()
        active_username = username
        if request is not None:
            active_username = str(getattr(request.state, "auth_username", "") or "")
        authenticated = not resolved_settings.auth.enabled or bool(active_username)
        return {
            "enabled": resolved_settings.auth.enabled,
            "authenticated": authenticated,
            "username": active_username,
            "registration_open": bool(auth_status["registration_open"]),
            "user_count": int(auth_status["user_count"]),
        }

    def set_session_cookie(response: Response, session_token: str) -> None:
        max_age = int(resolved_settings.auth.session_ttl_hours * 3600)
        response.set_cookie(
            key=resolved_settings.auth.cookie_name,
            value=session_token,
            max_age=max_age,
            expires=max_age,
            httponly=True,
            samesite="lax",
            secure=False,
            path="/",
        )

    def clear_session_cookie(response: Response) -> None:
        response.delete_cookie(key=resolved_settings.auth.cookie_name, path="/")

    public_api_paths = {
        "/api/auth/login",
        "/api/auth/logout",
        "/api/auth/register",
        "/api/auth/session",
    }

    @app.middleware("http")
    async def auth_middleware(request: Request, call_next):
        request.state.auth_username = ""
        if resolved_settings.auth.enabled:
            session_token = request.cookies.get(resolved_settings.auth.cookie_name, "")
            session_user = auth_store.resolve_session(session_token)
            if session_user is not None:
                request.state.auth_username = str(session_user.get("username", ""))
            if request.url.path.startswith("/api/") and request.url.path not in public_api_paths:
                if not request.state.auth_username:
                    return JSONResponse(status_code=401, content={"detail": "Please log in to continue."})
        return await call_next(request)

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request) -> HTMLResponse:
        auth_state = auth_state_payload(request)
        status_payload = agent.status() if auth_state["authenticated"] else {}
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "request": request,
                "initial_state_json": json.dumps(status_payload, ensure_ascii=False),
                "auth_state_json": json.dumps(auth_state, ensure_ascii=False),
            },
        )

    @app.get("/api/auth/session")
    async def auth_session(request: Request) -> dict[str, Any]:
        return auth_state_payload(request)

    @app.post("/api/auth/register")
    async def register(payload: RegisterRequest, response: Response) -> dict[str, Any]:
        if not resolved_settings.auth.enabled:
            raise HTTPException(status_code=404, detail="Authentication is disabled.")
        if payload.password != payload.confirm_password:
            raise HTTPException(status_code=400, detail="Passwords do not match.")
        try:
            user = auth_store.register_user(payload.username, payload.password)
        except RegistrationDisabledError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except UserAlreadyExistsError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except AuthError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        session_token = auth_store.create_session(str(user["username"]))
        set_session_cookie(response, session_token)
        return auth_state_payload(username=str(user["username"]))

    @app.post("/api/auth/login")
    async def login(payload: LoginRequest, response: Response) -> dict[str, Any]:
        if not resolved_settings.auth.enabled:
            raise HTTPException(status_code=404, detail="Authentication is disabled.")
        try:
            user = auth_store.authenticate_user(payload.username, payload.password)
        except InvalidCredentialsError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc
        except AuthError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        session_token = auth_store.create_session(str(user["username"]))
        set_session_cookie(response, session_token)
        return auth_state_payload(username=str(user["username"]))

    @app.post("/api/auth/logout")
    async def logout(request: Request, response: Response) -> dict[str, Any]:
        if resolved_settings.auth.enabled:
            session_token = request.cookies.get(resolved_settings.auth.cookie_name, "")
            auth_store.revoke_session(session_token)
            clear_session_cookie(response)
        return auth_state_payload()

    @app.get("/api/status")
    async def status() -> dict[str, Any]:
        payload = agent.status()
        payload["jobs"] = app.state.jobs.latest_jobs()
        return payload

    @app.post("/api/expand")
    async def expand(payload: ExpandRequest) -> dict[str, Any]:
        normalized = agent.expander.expand(payload.question)
        return normalized.to_dict()

    @app.post("/api/ask")
    async def ask(payload: AskRequest) -> dict[str, Any]:
        try:
            result = agent.ask(
                payload.question,
                conversation_summary=payload.conversation_summary,
                conversation_id=payload.conversation_id,
                enable_memory=payload.enable_memory,
                enable_external_references=payload.enable_external_references,
                enable_engineering_priors=payload.enable_engineering_priors,
            )
        except FileNotFoundError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}") from exc

        next_summary = summarize_conversation(payload.conversation_summary, payload.question, result.answer)
        return {
            "normalized_question": result.normalized_question.to_dict(),
            "evidence": [item.to_dict() for item in result.evidence],
            "context_envelope": result.context_envelope.to_dict(),
            "answer": result.answer,
            "llm_used": result.llm_used,
            "conversation_summary": next_summary,
            "conversation_id": result.conversation_id,
            "memory_written": result.memory_written,
        }

    @app.post("/api/index-jobs")
    async def create_index_job(payload: BuildIndexRequest) -> dict[str, Any]:
        job = app.state.jobs.create_job(payload)
        return job.to_dict()

    @app.get("/api/index-jobs/{job_id}")
    async def get_index_job(job_id: str) -> dict[str, Any]:
        job = app.state.jobs.get_job(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Index job not found.")
        return job.to_dict()

    return app


app = create_app()
