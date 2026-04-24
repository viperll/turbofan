from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from .config import MemorySettings
from .models import KnowledgeChunk, NormalizedQuestion, RetrievedChunk
from .retriever import LocalRetriever
from .text_utils import normalize_whitespace


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


@dataclass(slots=True)
class MemoryRecord:
    conversation_id: str
    turn_id: str
    created_at: str
    user_input: str
    completed_question: str
    answer_excerpt: str
    key_facts: list[str]
    subsystems: list[str]
    intent: str
    source_titles: list[str]
    llm_used: bool

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "MemoryRecord":
        return cls(
            conversation_id=str(data.get("conversation_id", "")),
            turn_id=str(data.get("turn_id", "")),
            created_at=str(data.get("created_at", "")),
            user_input=str(data.get("user_input", "")),
            completed_question=str(data.get("completed_question", "")),
            answer_excerpt=str(data.get("answer_excerpt", "")),
            key_facts=[str(item) for item in data.get("key_facts", [])],
            subsystems=[str(item) for item in data.get("subsystems", [])],
            intent=str(data.get("intent", "")),
            source_titles=[str(item) for item in data.get("source_titles", [])],
            llm_used=bool(data.get("llm_used", False)),
        )

    def to_chunk(self) -> KnowledgeChunk:
        title = f"Conversation Memory / {self.conversation_id}"
        text_parts = [
            f"Question: {self.user_input}",
            f"Completed task: {self.completed_question}",
            f"Answer excerpt: {self.answer_excerpt}",
        ]
        if self.key_facts:
            text_parts.append("Key facts: " + "; ".join(self.key_facts))
        if self.source_titles:
            text_parts.append("Referenced sources: " + "; ".join(self.source_titles[:4]))
        text = normalize_whitespace(" ".join(text_parts))
        return KnowledgeChunk(
            chunk_id=f"memory::{self.turn_id}",
            source_path=f"memory://{self.conversation_id}/{self.turn_id}",
            source_title=title,
            page_start=1,
            page_end=1,
            extraction_method="memory",
            text=text,
            char_count=len(text),
            metadata={
                "source_kind": "memory",
                "source_label": "session_memory",
                "conversation_id": self.conversation_id,
                "created_at": self.created_at,
                "subsystem_tags": list(self.subsystems),
                "topic": self.intent,
                "page_role": "memory",
            },
        )


class MemoryStore:
    def __init__(self, settings: MemorySettings) -> None:
        self.settings = settings
        self.settings.ensure_paths()
        self.memory_file = self.settings.memory_dir / "turns.jsonl"
        self.conversation_dir = self.settings.memory_dir / "conversations"
        self.conversation_dir.mkdir(parents=True, exist_ok=True)

    def new_conversation_id(self) -> str:
        return f"conv-{uuid.uuid4().hex[:10]}"

    def search(
        self,
        normalized_question: NormalizedQuestion,
        *,
        conversation_id: str,
        top_k: int | None = None,
    ) -> list[RetrievedChunk]:
        records = self.load_records()
        if not records:
            return []

        chunks = [record.to_chunk() for record in records]
        retriever = LocalRetriever(chunks)
        results = retriever.search(
            normalized_question.retrieval_queries,
            top_k=min(len(chunks), top_k or self.settings.retrieval_top_k),
            normalized_question=normalized_question,
        )
        rescored: list[RetrievedChunk] = []
        for item in results:
            metadata = item.chunk.metadata or {}
            score = item.score
            if metadata.get("conversation_id") == conversation_id:
                score += 1.6
            else:
                score += 0.3
            created_at = str(metadata.get("created_at", ""))
            if created_at:
                try:
                    age_hours = (datetime.now() - datetime.fromisoformat(created_at)).total_seconds() / 3600.0
                except ValueError:
                    age_hours = 9999.0
                score += max(0.0, 0.6 - min(age_hours / 72.0, 0.6))
            rescored.append(
                RetrievedChunk(
                    score=score,
                    chunk=item.chunk,
                    matched_query=item.matched_query,
                )
            )
        rescored.sort(key=lambda item: item.score, reverse=True)
        return rescored[: self.settings.retrieval_top_k if top_k is None else top_k]

    def record_turn(
        self,
        *,
        conversation_id: str,
        user_input: str,
        normalized_question: NormalizedQuestion,
        answer: str,
        evidence_titles: list[str],
        llm_used: bool,
    ) -> MemoryRecord:
        record = MemoryRecord(
            conversation_id=conversation_id,
            turn_id=uuid.uuid4().hex,
            created_at=_now_iso(),
            user_input=normalize_whitespace(user_input),
            completed_question=normalize_whitespace(normalized_question.completed_question),
            answer_excerpt=self._answer_excerpt(answer),
            key_facts=self._key_facts(normalized_question, answer),
            subsystems=list(normalized_question.subsystems),
            intent=normalized_question.intent,
            source_titles=list(dict.fromkeys(evidence_titles))[:8],
            llm_used=llm_used,
        )
        self._append_record(self.memory_file, record)
        self._append_record(self.conversation_dir / f"{conversation_id}.jsonl", record)
        return record

    def load_records(self) -> list[MemoryRecord]:
        if not self.memory_file.exists():
            return []
        records: list[MemoryRecord] = []
        with self.memory_file.open("r", encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                records.append(MemoryRecord.from_dict(json.loads(line)))
        if self.settings.max_turns and len(records) > self.settings.max_turns:
            return records[-self.settings.max_turns :]
        return records

    def status(self) -> dict[str, object]:
        records = self.load_records()
        conversations = {record.conversation_id for record in records if record.conversation_id}
        return {
            "enabled": self.settings.enabled,
            "memory_dir": str(self.settings.memory_dir),
            "conversation_count": len(conversations),
            "turn_count": len(records),
        }

    def _append_record(self, path: Path, record: MemoryRecord) -> None:
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record.to_dict(), ensure_ascii=False) + "\n")

    def _answer_excerpt(self, answer: str) -> str:
        excerpt = normalize_whitespace(answer.replace("\n", " "))
        return excerpt[: self.settings.max_answer_excerpt]

    def _key_facts(self, normalized_question: NormalizedQuestion, answer: str) -> list[str]:
        facts: list[str] = []
        facts.extend(normalized_question.analysis_dimensions[:3])
        facts.extend(normalized_question.verification_plan[:2])
        sentences = [
            normalize_whitespace(item)
            for item in answer.replace("\r", "").split("\n")
            if normalize_whitespace(item)
        ]
        for sentence in sentences[:4]:
            facts.append(sentence[:140])
        deduped: list[str] = []
        seen: set[str] = set()
        for fact in facts:
            if not fact or fact in seen:
                continue
            seen.add(fact)
            deduped.append(fact)
        return deduped[:6]
