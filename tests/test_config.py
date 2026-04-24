from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aviation_engine_agent.config import (
    AgentSettings,
    DEFAULT_DASHSCOPE_BASE_URL,
    DEFAULT_DASHSCOPE_MODEL,
    LLMSettings,
)


class ConfigTests(unittest.TestCase):
    def test_dashscope_env_overrides_are_supported(self) -> None:
        with patch.dict(
            os.environ,
            {
                "DASHSCOPE_API_KEY": "demo-key",
                "DASHSCOPE_MODEL": "qwen-max",
                "DASHSCOPE_BASE_URL": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            },
            clear=False,
        ):
            settings = LLMSettings()
            settings.apply_env_overrides()
            self.assertEqual(settings.api_key, "demo-key")
            self.assertEqual(settings.model, "qwen-max")
            self.assertEqual(settings.base_url, "https://dashscope.aliyuncs.com/compatible-mode/v1")

    def test_dashscope_defaults_are_applied(self) -> None:
        settings = LLMSettings()
        self.assertEqual(settings.base_url, DEFAULT_DASHSCOPE_BASE_URL)
        self.assertEqual(settings.model, DEFAULT_DASHSCOPE_MODEL)

    def test_env_values_are_trimmed_and_unquoted(self) -> None:
        with patch.dict(
            os.environ,
            {
                "DASHSCOPE_API_KEY": '  "demo-key"  ',
                "DASHSCOPE_MODEL": " 'qwen-plus' ",
                "DASHSCOPE_BASE_URL": ' "https://dashscope.aliyuncs.com/compatible-mode/v1" ',
            },
            clear=False,
        ):
            settings = LLMSettings()
            settings.apply_env_overrides()
            self.assertEqual(settings.api_key, "demo-key")
            self.assertEqual(settings.model, "qwen-plus")
            self.assertEqual(settings.base_url, "https://dashscope.aliyuncs.com/compatible-mode/v1")

    def test_dashscope_env_takes_precedence_over_openai_env(self) -> None:
        with patch.dict(
            os.environ,
            {
                "OPENAI_API_KEY": "legacy-key",
                "OPENAI_MODEL": "gpt-4.1",
                "OPENAI_BASE_URL": "https://api.openai.example/v1",
                "DASHSCOPE_API_KEY": "sk-demo-key",
                "DASHSCOPE_MODEL": "qwen-plus",
                "DASHSCOPE_BASE_URL": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            },
            clear=False,
        ):
            settings = LLMSettings()
            settings.apply_env_overrides()
            self.assertEqual(settings.api_key, "sk-demo-key")
            self.assertEqual(settings.model, "qwen-plus")
            self.assertEqual(settings.base_url, "https://dashscope.aliyuncs.com/compatible-mode/v1")

    def test_agent_settings_loads_memory_reference_and_auth_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            base = Path(tmp_dir)
            config_path = base / "agent_config.json"
            config_path.write_text(
                """
                {
                  "index_dir": "data/index",
                  "memory": { "memory_dir": "data/memory" },
                  "references": { "reference_library_dir": "data/reference_library" },
                  "auth": {
                    "users_path": "data/auth/users.json",
                    "sessions_path": "data/auth/sessions.json"
                  }
                }
                """.strip(),
                encoding="utf-8",
            )
            settings = AgentSettings.load(config_path)
            self.assertEqual(settings.memory.memory_dir, (base / "data" / "memory").resolve())
            self.assertEqual(
                settings.references.reference_library_dir,
                (base / "data" / "reference_library").resolve(),
            )
            self.assertEqual(settings.auth.users_path, (base / "data" / "auth" / "users.json").resolve())
            self.assertEqual(settings.auth.sessions_path, (base / "data" / "auth" / "sessions.json").resolve())


if __name__ == "__main__":
    unittest.main()
