from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from aviation_engine_agent.config import MemorySettings
from aviation_engine_agent.memory import MemoryStore
from aviation_engine_agent.question_expander import QuestionExpander


class MemoryStoreTests(unittest.TestCase):
    def test_memory_store_can_record_and_retrieve_relevant_turns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            memory_dir = Path(tmp_dir) / "memory"
            store = MemoryStore(MemorySettings(memory_dir=memory_dir))
            question = QuestionExpander().expand("压气机喘振怎么分析")
            store.record_turn(
                conversation_id="conv-a",
                user_input="压气机喘振怎么分析",
                normalized_question=question,
                answer="需要检查工作线、喘振线、压比和流量匹配，并结合试验或 CFD 验证。",
                evidence_titles=["Compressor Manual"],
                llm_used=True,
            )
            hits = store.search(question, conversation_id="conv-a")
            self.assertEqual(len(hits), 1)
            self.assertEqual(hits[0].chunk.metadata["source_kind"], "memory")
            self.assertIn("Question:", hits[0].chunk.text)


if __name__ == "__main__":
    unittest.main()
