from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from aviation_engine_agent.config import AgentSettings
from aviation_engine_agent.models import KnowledgeChunk
from aviation_engine_agent.question_expander import QuestionExpander
from aviation_engine_agent.retriever import LocalRetriever


class RetrieverTests(unittest.TestCase):
    def test_search_returns_relevant_chunk(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            base = Path(tmp_dir)
            chunk_dir = base / "chunks"
            chunk_dir.mkdir(parents=True, exist_ok=True)
            chunks = [
                KnowledgeChunk(
                    chunk_id="a",
                    source_path="a.pdf",
                    source_title="压气机手册",
                    page_start=10,
                    page_end=10,
                    extraction_method="ocr",
                    text="压气机喘振与失速是流量和压比失配导致的不稳定现象，需要关注稳定裕度。",
                    char_count=34,
                ),
                KnowledgeChunk(
                    chunk_id="b",
                    source_path="b.pdf",
                    source_title="涡轮手册",
                    page_start=20,
                    page_end=20,
                    extraction_method="ocr",
                    text="涡轮叶片冷却设计需要综合冷气分配、壁温和寿命要求。",
                    char_count=28,
                ),
            ]
            target = chunk_dir / "demo.jsonl"
            with target.open("w", encoding="utf-8") as handle:
                for chunk in chunks:
                    handle.write(json.dumps(chunk.to_dict(), ensure_ascii=False) + "\n")

            settings = AgentSettings(index_dir=base)
            retriever = LocalRetriever.from_settings(settings)
            results = retriever.search(["压气机 喘振 稳定裕度"], top_k=1)
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].chunk.source_title, "压气机手册")

    def test_metadata_boost_prefers_matching_volume(self) -> None:
        chunks = [
            KnowledgeChunk(
                chunk_id="a",
                source_path="a.pdf",
                source_title="航空发动机设计手册 第10册 涡轮",
                page_start=10,
                page_end=10,
                extraction_method="ocr",
                text="叶片冷却设计需要平衡冷气量、壁温和寿命约束。",
                char_count=27,
                metadata={"volume_label": "第10册", "topic": "涡轮", "subsystem_tags": ["涡轮"], "page_role": "content"},
            ),
            KnowledgeChunk(
                chunk_id="b",
                source_path="b.pdf",
                source_title="航空发动机设计手册 第1册 通用基础",
                page_start=10,
                page_end=10,
                extraction_method="ocr",
                text="冷却设计需要考虑热端部件的工作条件。",
                char_count=20,
                metadata={"volume_label": "第1册", "topic": "通用基础", "subsystem_tags": ["总体设计"], "page_role": "content"},
            ),
        ]
        retriever = LocalRetriever(chunks)
        normalized = QuestionExpander().expand("涡轮叶片冷却设计需要考虑哪些约束")
        results = retriever.search(normalized.retrieval_queries, top_k=1, normalized_question=normalized)
        self.assertEqual(results[0].chunk.source_title, "航空发动机设计手册 第10册 涡轮")


if __name__ == "__main__":
    unittest.main()
