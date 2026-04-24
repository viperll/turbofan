from __future__ import annotations

import json
from collections import Counter

from .config import AgentSettings
from .memory import MemoryStore
from .models import AgentRunResult, RetrievedChunk
from .openai_compat import OpenAICompatClient
from .pdf_indexer import PDFKnowledgeIndexer
from .prompting import PromptBuilder
from .protocol import ContextProtocolBuilder
from .question_expander import QuestionExpander
from .references import ReferenceLibraryRetriever, RemoteLiteratureRetriever
from .retriever import LocalRetriever


class AviationEngineAgent:
    def __init__(self, settings: AgentSettings) -> None:
        self.settings = settings
        self.settings.ensure_paths()
        self.expander = QuestionExpander()
        self.prompt_builder = PromptBuilder()
        self.protocol_builder = ContextProtocolBuilder()
        self.llm_client = OpenAICompatClient(settings.llm)
        self.memory_store = MemoryStore(settings.memory)
        self.reference_library = ReferenceLibraryRetriever(settings)
        self.remote_references = RemoteLiteratureRetriever(settings.references)
        self._retriever: LocalRetriever | None = None

    def build_index(
        self,
        *,
        force: bool = False,
        max_pages_per_pdf: int | None = None,
        pdf_limit: int | None = None,
        match: str | None = None,
        include_pdfs: list[str] | None = None,
    ) -> dict[str, object]:
        manifest = PDFKnowledgeIndexer(self.settings).build_index(
            force=force,
            max_pages_per_pdf=max_pages_per_pdf,
            pdf_limit=pdf_limit,
            match=match,
            include_pdfs=include_pdfs,
        )
        self.refresh_retriever()
        return manifest

    def refresh_retriever(self) -> None:
        self._retriever = None

    def get_retriever(self) -> LocalRetriever:
        if self._retriever is None:
            self._retriever = LocalRetriever.from_settings(self.settings)
        return self._retriever

    def prepare(
        self,
        user_input: str,
        *,
        conversation_summary: str = "",
        conversation_id: str = "",
        enable_memory: bool = True,
        enable_external_references: bool = True,
        enable_engineering_priors: bool = True,
    ) -> AgentRunResult:
        normalized_question = self.expander.expand(user_input)
        conversation_id = conversation_id or self.memory_store.new_conversation_id()

        local_evidence = self.get_retriever().search(
            normalized_question.retrieval_queries,
            top_k=self.settings.retrieval_top_k,
            normalized_question=normalized_question,
        )
        memory_hits = (
            self.memory_store.search(
                normalized_question,
                conversation_id=conversation_id,
                top_k=self.settings.memory.retrieval_top_k,
            )
            if enable_memory and self.settings.memory.enabled
            else []
        )
        reference_hits = (
            self.reference_library.search(
                normalized_question.retrieval_queries,
                normalized_question=normalized_question,
                top_k=self.settings.references.reference_top_k,
            )
            if self.settings.references.enabled
            else []
        )
        remote_hits = (
            self.remote_references.search(
                normalized_question.retrieval_queries,
                normalized_question=normalized_question,
                top_k=self.settings.references.reference_top_k,
            )
            if enable_external_references and self.settings.references.remote_literature_enabled
            else []
        )

        evidence = self._merge_evidence(
            local_evidence=local_evidence,
            reference_hits=reference_hits,
            remote_hits=remote_hits,
            memory_hits=memory_hits,
        )
        source_summary = self._source_summary(evidence)
        source_scope = self._source_scope(
            has_local=bool(local_evidence),
            has_reference=bool(reference_hits),
            has_remote=bool(remote_hits),
            has_memory=bool(memory_hits),
            enable_engineering_priors=enable_engineering_priors,
        )

        envelope = self.protocol_builder.build(
            user_input=user_input,
            conversation_id=conversation_id,
            normalized_question=normalized_question,
            evidence=evidence,
            memory_hits=memory_hits,
            source_scope=source_scope,
            source_summary=source_summary,
            enable_engineering_priors=enable_engineering_priors,
            conversation_summary=conversation_summary,
        )
        answer = self.prompt_builder.render_offline_preview(envelope)
        return AgentRunResult(
            normalized_question=normalized_question,
            evidence=evidence,
            context_envelope=envelope,
            answer=answer,
            llm_used=False,
            conversation_id=conversation_id,
            memory_written=False,
        )

    def ask(
        self,
        user_input: str,
        *,
        conversation_summary: str = "",
        conversation_id: str = "",
        enable_memory: bool = True,
        enable_external_references: bool = True,
        enable_engineering_priors: bool = True,
    ) -> AgentRunResult:
        result = self.prepare(
            user_input=user_input,
            conversation_summary=conversation_summary,
            conversation_id=conversation_id,
            enable_memory=enable_memory,
            enable_external_references=enable_external_references,
            enable_engineering_priors=enable_engineering_priors,
        )
        llm_used = False
        answer = result.answer
        if self.settings.llm.enabled:
            messages = self.prompt_builder.build_messages(result.context_envelope)
            answer = self.llm_client.chat(messages)
            llm_used = True

        memory_written = False
        if enable_memory and self.settings.memory.enabled:
            self.memory_store.record_turn(
                conversation_id=result.conversation_id,
                user_input=user_input,
                normalized_question=result.normalized_question,
                answer=answer,
                evidence_titles=[item.chunk.source_title for item in result.evidence],
                llm_used=llm_used,
            )
            memory_written = True

        return AgentRunResult(
            normalized_question=result.normalized_question,
            evidence=result.evidence,
            context_envelope=result.context_envelope,
            answer=answer,
            llm_used=llm_used,
            conversation_id=result.conversation_id,
            memory_written=memory_written,
        )

    def status(self) -> dict[str, object]:
        manifest_path = self.settings.index_dir / "manifest.json"
        manifest: dict[str, object] = {}
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        pdf_files = sorted(path.name for path in self.settings.pdf_root.glob("*.pdf"))
        return {
            "pdf_root": str(self.settings.pdf_root),
            "pdf_count": len(pdf_files),
            "pdf_files": pdf_files,
            "index_dir": str(self.settings.index_dir),
            "llm_enabled": self.settings.llm.enabled,
            "manifest": manifest,
            "memory": self.memory_store.status(),
            "reference_library": self.reference_library.status(),
            "remote_references": {
                "enabled": self.settings.references.remote_literature_enabled,
                "providers": list(self.settings.references.remote_providers),
            },
        }

    def _merge_evidence(
        self,
        *,
        local_evidence: list[RetrievedChunk],
        reference_hits: list[RetrievedChunk],
        remote_hits: list[RetrievedChunk],
        memory_hits: list[RetrievedChunk],
    ) -> list[RetrievedChunk]:
        ranked: list[tuple[float, RetrievedChunk]] = []
        for item in local_evidence:
            ranked.append((400.0 + item.score, self._tag_source(item, "local_pdf")))
        for item in reference_hits:
            ranked.append((300.0 + item.score, self._tag_source(item, "reference_library")))
        for item in remote_hits:
            ranked.append((260.0 + item.score, self._tag_source(item, "external_literature")))
        for item in memory_hits:
            ranked.append((180.0 + item.score, self._tag_source(item, "memory")))

        ranked.sort(key=lambda pair: pair[0], reverse=True)
        deduped: list[RetrievedChunk] = []
        seen: set[tuple[str, str, int, int]] = set()
        for _, item in ranked:
            metadata = item.chunk.metadata or {}
            signature = (
                str(metadata.get("source_kind", "")),
                item.chunk.source_title,
                item.chunk.page_start,
                item.chunk.page_end,
            )
            if signature in seen:
                continue
            seen.add(signature)
            deduped.append(item)
            if len(deduped) >= self.settings.max_total_evidence:
                break
        return deduped

    def _tag_source(self, item: RetrievedChunk, source_kind: str) -> RetrievedChunk:
        metadata = dict(item.chunk.metadata or {})
        metadata.setdefault("source_kind", source_kind)
        metadata.setdefault("source_label", source_kind)
        item.chunk.metadata = metadata
        return item

    def _source_summary(self, evidence: list[RetrievedChunk]) -> dict[str, int]:
        counts = Counter(str((item.chunk.metadata or {}).get("source_kind", "local_pdf")) for item in evidence)
        return dict(counts)

    def _source_scope(
        self,
        *,
        has_local: bool,
        has_reference: bool,
        has_remote: bool,
        has_memory: bool,
        enable_engineering_priors: bool,
    ) -> list[str]:
        scope: list[str] = []
        if has_local:
            scope.append("local_manuals")
        if has_reference:
            scope.append("reference_library")
        if has_remote:
            scope.append("external_literature")
        if has_memory:
            scope.append("session_memory")
        if enable_engineering_priors:
            scope.append("engineering_priors")
        return scope
