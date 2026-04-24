from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from .config import AgentSettings
from .corpus import subsystem_hint_titles
from .models import KnowledgeChunk, NormalizedQuestion, RetrievedChunk
from .text_utils import token_counter, tokenize


class LocalRetriever:
    def __init__(self, chunks: list[KnowledgeChunk]) -> None:
        self.chunks = chunks
        self.doc_term_freqs = [token_counter(chunk.text) for chunk in chunks]
        self.doc_lengths = [sum(counter.values()) for counter in self.doc_term_freqs]
        self.avg_doc_len = sum(self.doc_lengths) / len(self.doc_lengths) if self.doc_lengths else 0.0
        self.doc_freqs = self._build_doc_freqs()
        self.k1 = 1.5
        self.b = 0.75

    @classmethod
    def from_settings(cls, settings: AgentSettings) -> "LocalRetriever":
        chunk_dir = settings.index_dir / "chunks"
        if not chunk_dir.exists():
            raise FileNotFoundError(f"索引目录不存在：{chunk_dir}")

        manifest_path = settings.index_dir / "manifest.json"
        chunk_paths = sorted(chunk_dir.glob("*.jsonl"))
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest_paths = [
                chunk_dir / Path(item["chunk_file"]).name
                if not Path(item["chunk_file"]).is_absolute()
                else Path(item["chunk_file"])
                for item in manifest.get("files", [])
                if item.get("chunk_file")
            ]
            normalized = [path if path.is_absolute() else path.resolve() for path in manifest_paths]
            existing = [path for path in normalized if path.exists()]
            if existing:
                chunk_paths = existing

        chunks: list[KnowledgeChunk] = []
        seen_signatures: set[tuple[str, int, int, str]] = set()
        for path in chunk_paths:
            with path.open("r", encoding="utf-8") as handle:
                for line in handle:
                    if line.strip():
                        chunk = KnowledgeChunk.from_dict(json.loads(line))
                        signature = (
                            chunk.source_path,
                            chunk.page_start,
                            chunk.page_end,
                            chunk.text[:160],
                        )
                        if signature in seen_signatures:
                            continue
                        seen_signatures.add(signature)
                        chunks.append(chunk)
        if not chunks:
            raise FileNotFoundError(f"没有找到索引数据：{chunk_dir}")
        return cls(chunks)

    def search(
        self,
        queries: list[str],
        top_k: int = 6,
        normalized_question: NormalizedQuestion | None = None,
    ) -> list[RetrievedChunk]:
        aggregate_scores: dict[int, float] = defaultdict(float)
        best_query: dict[int, str] = {}
        best_query_score: dict[int, float] = {}

        for query in queries:
            query_terms = tokenize(query)
            if not query_terms:
                continue
            for doc_index, term_freqs in enumerate(self.doc_term_freqs):
                score = self._bm25_score(query_terms, term_freqs, self.doc_lengths[doc_index])
                if score <= 0:
                    continue
                aggregate_scores[doc_index] += score
                if score > best_query_score.get(doc_index, 0.0):
                    best_query[doc_index] = query
                    best_query_score[doc_index] = score

        for doc_index in list(aggregate_scores):
            aggregate_scores[doc_index] += self._metadata_adjustment(doc_index, normalized_question)

        ranked = sorted(aggregate_scores.items(), key=lambda item: item[1], reverse=True)
        default_query = queries[0] if queries else ""
        results: list[RetrievedChunk] = []
        seen_pages: set[tuple[str, int, int]] = set()
        for index, score in ranked:
            chunk = self.chunks[index]
            page_signature = (chunk.source_path, chunk.page_start, chunk.page_end)
            if page_signature in seen_pages:
                continue
            seen_pages.add(page_signature)
            results.append(
                RetrievedChunk(score=score, chunk=chunk, matched_query=best_query.get(index, default_query))
            )
            if len(results) >= top_k:
                break
        return results

    def _metadata_adjustment(self, doc_index: int, normalized_question: NormalizedQuestion | None) -> float:
        chunk = self.chunks[doc_index]
        metadata = chunk.metadata or {}
        score = 0.0

        if metadata.get("page_role") == "contributors":
            score -= 10.0
        elif metadata.get("page_role") == "front_matter":
            score -= 3.5
        elif metadata.get("page_role") == "toc":
            score -= 2.2
        elif metadata.get("page_role") == "collection_list":
            score -= 4.5

        quality_flags = set(metadata.get("quality_flags", []))
        if "ocr_header_noise" in quality_flags:
            score -= 1.8
        if "digit_heavy" in quality_flags:
            score -= 0.7
        if chunk.extraction_method == "direct":
            score += 0.25

        if normalized_question is None:
            return score

        subsystem_tags = set(metadata.get("subsystem_tags", []))
        for subsystem in normalized_question.subsystems:
            if subsystem in subsystem_tags:
                score += 2.0

        intent_tags = set(metadata.get("intent_tags", []))
        if normalized_question.intent in intent_tags:
            score += 1.0

        try:
            score += max(-0.5, min(float(metadata.get("reference_priority", 0.0)), 2.0))
        except (TypeError, ValueError):
            pass

        hint_titles = subsystem_hint_titles(normalized_question.subsystems)
        if metadata.get("volume_label") in hint_titles:
            score += 1.4

        if normalized_question.intent == "故障诊断" and (
            "可靠性" in str(metadata.get("topic", "")) or "维修" in str(metadata.get("topic", ""))
        ):
            score += 0.9

        if normalized_question.intent == "计算校核" and "强度" in str(metadata.get("topic", "")):
            score += 0.8

        title_text = f"{chunk.source_title} {metadata.get('topic', '')}"
        if any(term in title_text for term in normalized_question.subsystems):
            score += 0.8

        return score

    def _build_doc_freqs(self) -> Counter[str]:
        doc_freqs: Counter[str] = Counter()
        for counter in self.doc_term_freqs:
            for token in counter:
                doc_freqs[token] += 1
        return doc_freqs

    def _bm25_score(self, query_terms: list[str], term_freqs: Counter[str], doc_len: int) -> float:
        score = 0.0
        doc_count = len(self.chunks) or 1
        for term in query_terms:
            freq = term_freqs.get(term, 0)
            if freq == 0:
                continue
            doc_freq = self.doc_freqs.get(term, 0)
            idf = math.log(1 + (doc_count - doc_freq + 0.5) / (doc_freq + 0.5))
            denom = freq + self.k1 * (1 - self.b + self.b * (doc_len / (self.avg_doc_len or 1)))
            score += idf * freq * (self.k1 + 1) / denom
        return score
