from __future__ import annotations

import json
from urllib import error, request

from .config import LLMSettings


class OpenAICompatClient:
    def __init__(self, settings: LLMSettings) -> None:
        self.settings = settings

    def chat(self, messages: list[dict[str, str]]) -> str:
        self._validate_settings()

        url = self.settings.base_url.rstrip("/") + "/chat/completions"
        payload = {
            "model": self.settings.model,
            "messages": messages,
            "temperature": self.settings.temperature,
        }
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = request.Request(
            url=url,
            data=raw,
            method="POST",
            headers={
                "Authorization": f"Bearer {self.settings.api_key}",
                "Content-Type": "application/json",
            },
        )
        try:
            with request.urlopen(req, timeout=self.settings.timeout_seconds) as response:
                data = json.loads(response.read().decode("utf-8"))
        except error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            try:
                payload = json.loads(body)
                detail = payload.get("error", {}).get("message") or payload.get("message") or body
            except json.JSONDecodeError:
                detail = body
            raise RuntimeError(f"LLM 请求失败（HTTP {exc.code}）：{detail}") from exc
        except UnicodeEncodeError as exc:
            raise RuntimeError(
                "LLM 配置非法：API Key、Base URL 或模型名里包含了非 ASCII 字符。"
                "请检查是否误填了中文占位文本、全角字符或多余引号。"
            ) from exc

        choice = data["choices"][0]["message"]["content"]
        if isinstance(choice, str):
            return choice
        if isinstance(choice, list):
            return "".join(item.get("text", "") for item in choice if isinstance(item, dict))
        return str(choice)

    def _validate_settings(self) -> None:
        if not self.settings.enabled:
            raise RuntimeError("LLM 未配置完整，需要可用的 API Key 和模型名。")

        for label, value in (
            ("base_url", self.settings.base_url),
            ("api_key", self.settings.api_key),
            ("model", self.settings.model),
        ):
            if not value:
                raise RuntimeError(f"LLM 配置不完整：缺少 {label}。")
            try:
                value.encode("ascii")
            except UnicodeEncodeError as exc:
                raise RuntimeError(
                    f"LLM 配置非法：{label} 包含非 ASCII 字符。"
                    "请检查是否误填了中文占位文本、全角字符或多余引号。"
                ) from exc

        if any(char.isspace() for char in self.settings.api_key):
            raise RuntimeError("LLM 配置非法：API Key 中包含空格或换行，请重新粘贴。")

        invalid_placeholders = {"your-key", "your_key", "your api key", "api-key", "请输入key", "你的key"}
        if self.settings.api_key.strip().lower() in invalid_placeholders or "你的" in self.settings.api_key:
            raise RuntimeError("LLM 配置非法：当前 API Key 看起来仍是占位文本，请替换为真实的 DashScope Key。")
