from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .config import AuthSettings


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _isoformat(value: datetime) -> str:
    return value.isoformat(timespec="seconds")


def _read_json(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    if not path.exists():
        return default
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return default
    payload = json.loads(raw)
    return payload if isinstance(payload, dict) else default


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    temp_path = path.with_suffix(f"{path.suffix}.tmp")
    temp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temp_path.replace(path)


class AuthError(ValueError):
    pass


class RegistrationDisabledError(AuthError):
    pass


class UserAlreadyExistsError(AuthError):
    pass


class InvalidCredentialsError(AuthError):
    pass


@dataclass(slots=True)
class AuthUser:
    username: str
    username_key: str
    password_salt: str
    password_hash: str
    password_iterations: int
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "username": self.username,
            "username_key": self.username_key,
            "password_salt": self.password_salt,
            "password_hash": self.password_hash,
            "password_iterations": self.password_iterations,
            "created_at": self.created_at,
        }


class AuthStore:
    PASSWORD_ITERATIONS = 310_000

    def __init__(self, settings: AuthSettings) -> None:
        self.settings = settings
        self.settings.ensure_paths()
        self._lock = threading.Lock()

    def status(self) -> dict[str, Any]:
        with self._lock:
            users = self._load_users_unlocked()
            return {
                "enabled": self.settings.enabled,
                "user_count": len(users),
                "registration_open": self.settings.allow_registration or not users,
            }

    def register_user(self, username: str, password: str) -> dict[str, str]:
        normalized_username = self._normalize_username(username)
        cleaned_password = self._normalize_password(password)
        with self._lock:
            users = self._load_users_unlocked()
            registration_open = self.settings.allow_registration or not users
            if not registration_open:
                raise RegistrationDisabledError("Registration is disabled.")

            username_key = normalized_username.casefold()
            if any(str(user.get("username_key", "")).casefold() == username_key for user in users):
                raise UserAlreadyExistsError("This username is already registered.")

            salt_bytes = secrets.token_bytes(16)
            salt = base64.b64encode(salt_bytes).decode("ascii")
            password_hash = self._hash_password(cleaned_password, salt_bytes, self.PASSWORD_ITERATIONS)
            user = AuthUser(
                username=normalized_username,
                username_key=username_key,
                password_salt=salt,
                password_hash=password_hash,
                password_iterations=self.PASSWORD_ITERATIONS,
                created_at=_isoformat(_now_utc()),
            )
            users.append(user.to_dict())
            self._save_users_unlocked(users)
            return {"username": normalized_username}

    def authenticate_user(self, username: str, password: str) -> dict[str, str]:
        normalized_username = self._normalize_username(username)
        cleaned_password = self._normalize_password(password)
        username_key = normalized_username.casefold()
        with self._lock:
            users = self._load_users_unlocked()
            for user in users:
                if str(user.get("username_key", "")).casefold() != username_key:
                    continue
                salt_bytes = base64.b64decode(str(user["password_salt"]).encode("ascii"))
                expected_hash = str(user["password_hash"])
                iterations = int(user.get("password_iterations", self.PASSWORD_ITERATIONS))
                actual_hash = self._hash_password(cleaned_password, salt_bytes, iterations)
                if hmac.compare_digest(actual_hash, expected_hash):
                    return {"username": str(user["username"])}
                break
        raise InvalidCredentialsError("Invalid username or password.")

    def create_session(self, username: str) -> str:
        session_token = secrets.token_urlsafe(32)
        session_record = {
            "token_hash": self._hash_token(session_token),
            "username": username,
            "created_at": _isoformat(_now_utc()),
            "expires_at": _isoformat(_now_utc() + timedelta(hours=self.settings.session_ttl_hours)),
        }
        with self._lock:
            sessions = self._load_sessions_unlocked()
            sessions.append(session_record)
            self._save_sessions_unlocked(sessions)
        return session_token

    def resolve_session(self, session_token: str) -> dict[str, str] | None:
        if not session_token:
            return None
        token_hash = self._hash_token(session_token)
        with self._lock:
            sessions = self._load_sessions_unlocked()
            for session in sessions:
                if session.get("token_hash") != token_hash:
                    continue
                return {"username": str(session.get("username", ""))}
        return None

    def revoke_session(self, session_token: str) -> None:
        if not session_token:
            return
        token_hash = self._hash_token(session_token)
        with self._lock:
            sessions = self._load_sessions_unlocked()
            remaining = [item for item in sessions if item.get("token_hash") != token_hash]
            if len(remaining) != len(sessions):
                self._save_sessions_unlocked(remaining)

    def _load_users_unlocked(self) -> list[dict[str, Any]]:
        payload = _read_json(self.settings.users_path, {"users": []})
        users = payload.get("users") or []
        return [dict(item) for item in users if isinstance(item, dict)]

    def _save_users_unlocked(self, users: list[dict[str, Any]]) -> None:
        _write_json(self.settings.users_path, {"users": users})

    def _load_sessions_unlocked(self) -> list[dict[str, Any]]:
        payload = _read_json(self.settings.sessions_path, {"sessions": []})
        sessions = payload.get("sessions") or []
        active_sessions: list[dict[str, Any]] = []
        changed = False
        now = _now_utc()
        for session in sessions:
            if not isinstance(session, dict):
                changed = True
                continue
            expires_at = self._parse_datetime(str(session.get("expires_at", "")))
            if expires_at is None or expires_at <= now:
                changed = True
                continue
            active_sessions.append(dict(session))
        if changed:
            self._save_sessions_unlocked(active_sessions)
        return active_sessions

    def _save_sessions_unlocked(self, sessions: list[dict[str, Any]]) -> None:
        _write_json(self.settings.sessions_path, {"sessions": sessions})

    def _normalize_username(self, username: str) -> str:
        cleaned = str(username).strip()
        if len(cleaned) < 3 or len(cleaned) > 32:
            raise AuthError("Username must be between 3 and 32 characters.")
        if any(character.isspace() for character in cleaned):
            raise AuthError("Username may not contain spaces.")
        return cleaned

    def _normalize_password(self, password: str) -> str:
        cleaned = str(password)
        if len(cleaned) < 8 or len(cleaned) > 128:
            raise AuthError("Password must be between 8 and 128 characters.")
        return cleaned

    def _hash_password(self, password: str, salt: bytes, iterations: int) -> str:
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
        return base64.b64encode(digest).decode("ascii")

    def _hash_token(self, session_token: str) -> str:
        return hashlib.sha256(session_token.encode("utf-8")).hexdigest()

    def _parse_datetime(self, raw_value: str) -> datetime | None:
        if not raw_value:
            return None
        try:
            parsed = datetime.fromisoformat(raw_value)
        except ValueError:
            return None
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
