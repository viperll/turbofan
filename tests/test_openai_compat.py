from __future__ import annotations

import unittest

from aviation_engine_agent.config import LLMSettings
from aviation_engine_agent.openai_compat import OpenAICompatClient


class OpenAICompatClientTests(unittest.TestCase):
    def test_rejects_non_ascii_api_key(self) -> None:
        client = OpenAICompatClient(
            LLMSettings(
                base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
                api_key="你的key",
                model="qwen-plus",
            )
        )
        with self.assertRaisesRegex(RuntimeError, "api_key 包含非 ASCII 字符"):
            client.chat([{"role": "user", "content": "test"}])

    def test_rejects_placeholder_api_key(self) -> None:
        client = OpenAICompatClient(
            LLMSettings(
                base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
                api_key="your-key",
                model="qwen-plus",
            )
        )
        with self.assertRaisesRegex(RuntimeError, "占位文本"):
            client.chat([{"role": "user", "content": "test"}])


if __name__ == "__main__":
    unittest.main()
