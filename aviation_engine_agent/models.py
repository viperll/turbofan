from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class NormalizedQuestion:
    original_input: str
    completed_question: str
    intent: str
    engine_type: str
    subsystems: list[str]
    lifecycle_phase: str
    objectives: list[str]
    constraints: list[str]
    key_terms: list[str]
    retrieval_queries: list[str]
    output_contract: list[str]
    assumptions: list[str]
    operating_contexts: list[str] = field(default_factory=list)
    required_inputs: list[str] = field(default_factory=list)
    analysis_dimensions: list[str] = field(default_factory=list)
    verification_plan: list[str] = field(default_factory=list)
    missing_information: list[str] = field(default_factory=list)
    follow_up_questions: list[str] = field(default_factory=list)
    answer_outline: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class KnowledgeChunk:
    chunk_id: str
    source_path: str
    source_title: str
    page_start: int
    page_end: int
    extraction_method: str
    text: str
    char_count: int
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "KnowledgeChunk":
        return cls(
            chunk_id=str(data["chunk_id"]),
            source_path=str(data["source_path"]),
            source_title=str(data["source_title"]),
            page_start=int(data["page_start"]),
            page_end=int(data["page_end"]),
            extraction_method=str(data["extraction_method"]),
            text=str(data["text"]),
            char_count=int(data["char_count"]),
            metadata=dict(data.get("metadata", {})),
        )


@dataclass(slots=True)
class RetrievedChunk:
    score: float
    chunk: KnowledgeChunk
    matched_query: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "score": self.score,
            "matched_query": self.matched_query,
            "chunk": self.chunk.to_dict(),
        }


@dataclass(slots=True)
class ContextEnvelope:
    protocol_version: str
    domain: str
    user_input: str
    conversation_summary: str
    conversation_id: str
    normalized_question: NormalizedQuestion
    retrieved_evidence: list[RetrievedChunk]
    memory_hits: list[RetrievedChunk] = field(default_factory=list)
    source_scope: list[str] = field(default_factory=list)
    source_summary: dict[str, int] = field(default_factory=dict)
    reference_policy: list[str] = field(default_factory=list)
    response_contract: list[str] = field(default_factory=list)
    safety_rules: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "protocol_version": self.protocol_version,
            "domain": self.domain,
            "user_input": self.user_input,
            "conversation_summary": self.conversation_summary,
            "conversation_id": self.conversation_id,
            "normalized_question": self.normalized_question.to_dict(),
            "retrieved_evidence": [item.to_dict() for item in self.retrieved_evidence],
            "memory_hits": [item.to_dict() for item in self.memory_hits],
            "source_scope": list(self.source_scope),
            "source_summary": dict(self.source_summary),
            "reference_policy": list(self.reference_policy),
            "response_contract": list(self.response_contract),
            "safety_rules": list(self.safety_rules),
        }


@dataclass(slots=True)
class AgentRunResult:
    normalized_question: NormalizedQuestion
    evidence: list[RetrievedChunk]
    context_envelope: ContextEnvelope
    answer: str
    llm_used: bool
    conversation_id: str = ""
    memory_written: bool = False
