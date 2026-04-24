from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from aviation_engine_agent.config import AgentSettings, ReferenceSettings
from aviation_engine_agent.question_expander import QuestionExpander
from aviation_engine_agent.references import ReferenceLibraryRetriever


class ReferenceLibraryRetrieverTests(unittest.TestCase):
    def test_reference_library_parses_tags_and_priority(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            base = Path(tmp_dir)
            reference_root = base / "references"
            reference_root.mkdir(parents=True, exist_ok=True)
            payloads = [
                {
                    "title": "压气机稳定裕度参考",
                    "topic": "压气机",
                    "tags": ["压气机"],
                    "intent_tags": ["设计分析", "计算校核"],
                    "source_label": "engineering_playbook",
                    "priority": 1.6,
                    "text": "压气机稳定裕度分析要同时看工作线、喘振线和加减速过程。",
                },
                {
                    "title": "通用概念说明",
                    "topic": "总体设计",
                    "tags": ["总体设计"],
                    "intent_tags": ["原理解释"],
                    "priority": 0.0,
                    "text": "发动机设计需要综合考虑性能与结构。",
                },
            ]
            with (reference_root / "playbooks.jsonl").open("w", encoding="utf-8") as handle:
                for payload in payloads:
                    handle.write(json.dumps(payload, ensure_ascii=False) + "\n")

            settings = AgentSettings(
                index_dir=base / "index",
                references=ReferenceSettings(reference_library_dir=reference_root),
            )
            retriever = ReferenceLibraryRetriever(settings)
            normalized = QuestionExpander().expand("压气机喘振怎么分析")
            results = retriever.search(normalized.retrieval_queries, normalized_question=normalized, top_k=1)

            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].chunk.source_title, "压气机稳定裕度参考")
            self.assertEqual(results[0].chunk.metadata["subsystem_tags"], ["压气机"])
            self.assertEqual(results[0].chunk.metadata["intent_tags"], ["设计分析", "计算校核"])
            self.assertEqual(results[0].chunk.metadata["source_label"], "engineering_playbook")
            self.assertEqual(results[0].chunk.metadata["reference_priority"], 1.6)


if __name__ == "__main__":
    unittest.main()
