from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


DEFAULT_DASHSCOPE_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
DEFAULT_DASHSCOPE_MODEL = "qwen-plus"


def _default_pdf_root() -> Path:
    return (Path.cwd() / ".." / "shujuku").resolve()


def _clean_text_value(value: str) -> str:
    cleaned = str(value).strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {'"', "'"}:
        cleaned = cleaned[1:-1].strip()
    return cleaned


def _default_memory_dir() -> Path:
    return Path("data/memory")


def _default_reference_library_dir() -> Path:
    return Path("data/reference_library")


def _default_auth_users_path() -> Path:
    return Path("data/auth/users.json")


def _default_auth_sessions_path() -> Path:
    return Path("data/auth/sessions.json")


@dataclass(slots=True)
class LLMSettings:
    base_url: str = DEFAULT_DASHSCOPE_BASE_URL
    api_key: str = ""
    model: str = DEFAULT_DASHSCOPE_MODEL
    temperature: float = 0.2
    timeout_seconds: int = 120

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "LLMSettings":
        defaults = cls()
        payload = data or {}
        instance = cls(
            base_url=_clean_text_value(str(payload.get("base_url", defaults.base_url))),
            api_key=_clean_text_value(str(payload.get("api_key", ""))),
            model=_clean_text_value(str(payload.get("model", ""))),
            temperature=float(payload.get("temperature", defaults.temperature)),
            timeout_seconds=int(payload.get("timeout_seconds", defaults.timeout_seconds)),
        )
        instance.apply_env_overrides()
        return instance

    def apply_env_overrides(self) -> None:
        openai_base_url = os.getenv("OPENAI_BASE_URL")
        openai_api_key = os.getenv("OPENAI_API_KEY")
        openai_model = os.getenv("OPENAI_MODEL")
        dashscope_base_url = os.getenv("DASHSCOPE_BASE_URL")
        dashscope_api_key = os.getenv("DASHSCOPE_API_KEY")
        dashscope_model = os.getenv("DASHSCOPE_MODEL")
        use_dashscope_env = bool(dashscope_api_key or dashscope_base_url or dashscope_model)

        if use_dashscope_env:
            if dashscope_base_url:
                self.base_url = _clean_text_value(dashscope_base_url)
            elif not self.base_url:
                self.base_url = DEFAULT_DASHSCOPE_BASE_URL
        elif openai_base_url:
            self.base_url = _clean_text_value(openai_base_url)
        elif dashscope_api_key and not self.base_url:
            self.base_url = DEFAULT_DASHSCOPE_BASE_URL

        if use_dashscope_env and dashscope_api_key:
            self.api_key = _clean_text_value(dashscope_api_key)
        elif openai_api_key:
            self.api_key = _clean_text_value(openai_api_key)

        if use_dashscope_env and dashscope_model:
            self.model = _clean_text_value(dashscope_model)
        elif openai_model:
            self.model = _clean_text_value(openai_model)
        elif dashscope_api_key and not self.model:
            self.model = DEFAULT_DASHSCOPE_MODEL

        self.temperature = float(os.getenv("OPENAI_TEMPERATURE", self.temperature))
        self.timeout_seconds = int(os.getenv("OPENAI_TIMEOUT_SECONDS", self.timeout_seconds))

    @property
    def enabled(self) -> bool:
        return bool(self.api_key and self.model)


@dataclass(slots=True)
class MemorySettings:
    enabled: bool = True
    memory_dir: Path = field(default_factory=_default_memory_dir)
    retrieval_top_k: int = 4
    max_turns: int = 400
    max_answer_excerpt: int = 420

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None, *, config_dir: Path) -> "MemorySettings":
        defaults = cls()
        payload = data or {}
        memory_dir = Path(payload.get("memory_dir", _default_memory_dir()))
        if not memory_dir.is_absolute():
            memory_dir = (config_dir / memory_dir).resolve()
        return cls(
            enabled=bool(payload.get("enabled", defaults.enabled)),
            memory_dir=memory_dir,
            retrieval_top_k=int(payload.get("retrieval_top_k", defaults.retrieval_top_k)),
            max_turns=int(payload.get("max_turns", defaults.max_turns)),
            max_answer_excerpt=int(payload.get("max_answer_excerpt", defaults.max_answer_excerpt)),
        )

    def ensure_paths(self) -> None:
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        (self.memory_dir / "conversations").mkdir(parents=True, exist_ok=True)


@dataclass(slots=True)
class ReferenceSettings:
    enabled: bool = True
    reference_library_dir: Path = field(default_factory=_default_reference_library_dir)
    reference_top_k: int = 4
    remote_literature_enabled: bool = True
    remote_timeout_seconds: int = 12
    remote_query_limit: int = 2
    remote_result_limit: int = 4
    remote_providers: list[str] = field(default_factory=lambda: ["openalex", "crossref"])
    remote_user_agent: str = "aviation-engine-agent/1.0"

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None, *, config_dir: Path) -> "ReferenceSettings":
        defaults = cls()
        payload = data or {}
        reference_root = Path(payload.get("reference_library_dir", _default_reference_library_dir()))
        if not reference_root.is_absolute():
            reference_root = (config_dir / reference_root).resolve()
        providers = payload.get("remote_providers", defaults.remote_providers)
        return cls(
            enabled=bool(payload.get("enabled", defaults.enabled)),
            reference_library_dir=reference_root,
            reference_top_k=int(payload.get("reference_top_k", defaults.reference_top_k)),
            remote_literature_enabled=bool(
                payload.get("remote_literature_enabled", defaults.remote_literature_enabled)
            ),
            remote_timeout_seconds=int(payload.get("remote_timeout_seconds", defaults.remote_timeout_seconds)),
            remote_query_limit=int(payload.get("remote_query_limit", defaults.remote_query_limit)),
            remote_result_limit=int(payload.get("remote_result_limit", defaults.remote_result_limit)),
            remote_providers=[str(item) for item in providers],
            remote_user_agent=_clean_text_value(str(payload.get("remote_user_agent", defaults.remote_user_agent))),
        )

    def ensure_paths(self) -> None:
        self.reference_library_dir.mkdir(parents=True, exist_ok=True)


@dataclass(slots=True)
class AuthSettings:
    enabled: bool = True
    allow_registration: bool = True
    users_path: Path = field(default_factory=_default_auth_users_path)
    sessions_path: Path = field(default_factory=_default_auth_sessions_path)
    session_ttl_hours: int = 168
    cookie_name: str = "aviation_engine_agent_session"

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None, *, config_dir: Path) -> "AuthSettings":
        defaults = cls()
        payload = data or {}
        users_path = Path(payload.get("users_path", _default_auth_users_path()))
        sessions_path = Path(payload.get("sessions_path", _default_auth_sessions_path()))
        if not users_path.is_absolute():
            users_path = (config_dir / users_path).resolve()
        if not sessions_path.is_absolute():
            sessions_path = (config_dir / sessions_path).resolve()
        return cls(
            enabled=bool(payload.get("enabled", defaults.enabled)),
            allow_registration=bool(payload.get("allow_registration", defaults.allow_registration)),
            users_path=users_path,
            sessions_path=sessions_path,
            session_ttl_hours=int(payload.get("session_ttl_hours", defaults.session_ttl_hours)),
            cookie_name=_clean_text_value(str(payload.get("cookie_name", defaults.cookie_name))),
        )

    def ensure_paths(self) -> None:
        self.users_path.parent.mkdir(parents=True, exist_ok=True)
        self.sessions_path.parent.mkdir(parents=True, exist_ok=True)


@dataclass(slots=True)
class AgentSettings:
    pdf_root: Path = field(default_factory=_default_pdf_root)
    index_dir: Path = field(default_factory=lambda: Path("data/index"))
    chunk_size: int = 900
    chunk_overlap: int = 140
    min_direct_text_chars: int = 80
    ocr_enabled: bool = True
    ocr_render_scale: float = 2.0
    retrieval_top_k: int = 6
    max_total_evidence: int = 10
    llm: LLMSettings = field(default_factory=LLMSettings)
    memory: MemorySettings = field(default_factory=MemorySettings)
    references: ReferenceSettings = field(default_factory=ReferenceSettings)
    auth: AuthSettings = field(default_factory=AuthSettings)

    @classmethod
    def load(cls, config_path: str | Path | None = None) -> "AgentSettings":
        defaults = cls()
        path = Path(config_path or "agent_config.json")
        if not path.exists():
            settings = defaults
            settings.llm.apply_env_overrides()
            return settings

        config_dir = path.resolve().parent
        payload = json.loads(path.read_text(encoding="utf-8"))
        pdf_root = Path(payload.get("pdf_root", _default_pdf_root()))
        index_dir = Path(payload.get("index_dir", "data/index"))
        if not pdf_root.is_absolute():
            pdf_root = (config_dir / pdf_root).resolve()
        if not index_dir.is_absolute():
            index_dir = (config_dir / index_dir).resolve()
        settings = cls(
            pdf_root=pdf_root,
            index_dir=index_dir,
            chunk_size=int(payload.get("chunk_size", defaults.chunk_size)),
            chunk_overlap=int(payload.get("chunk_overlap", defaults.chunk_overlap)),
            min_direct_text_chars=int(payload.get("min_direct_text_chars", defaults.min_direct_text_chars)),
            ocr_enabled=bool(payload.get("ocr_enabled", defaults.ocr_enabled)),
            ocr_render_scale=float(payload.get("ocr_render_scale", defaults.ocr_render_scale)),
            retrieval_top_k=int(payload.get("retrieval_top_k", defaults.retrieval_top_k)),
            max_total_evidence=int(payload.get("max_total_evidence", defaults.max_total_evidence)),
            llm=LLMSettings.from_dict(payload.get("llm")),
            memory=MemorySettings.from_dict(payload.get("memory"), config_dir=config_dir),
            references=ReferenceSettings.from_dict(payload.get("references"), config_dir=config_dir),
            auth=AuthSettings.from_dict(payload.get("auth"), config_dir=config_dir),
        )
        return settings

    def ensure_paths(self) -> None:
        self.index_dir.mkdir(parents=True, exist_ok=True)
        (self.index_dir / "chunks").mkdir(parents=True, exist_ok=True)
        self.memory.ensure_paths()
        self.references.ensure_paths()
        self.auth.ensure_paths()

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["pdf_root"] = str(self.pdf_root)
        data["index_dir"] = str(self.index_dir)
        data["memory"]["memory_dir"] = str(self.memory.memory_dir)
        data["references"]["reference_library_dir"] = str(self.references.reference_library_dir)
        data["auth"]["users_path"] = str(self.auth.users_path)
        data["auth"]["sessions_path"] = str(self.auth.sessions_path)
        return data
