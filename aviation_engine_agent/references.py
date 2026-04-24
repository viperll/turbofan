from __future__ import annotations

import json
import re
from dataclasses import dataclass
from html import unescape
from pathlib import Path
from urllib import error, parse, request

from .config import AgentSettings, ReferenceSettings
from .models import KnowledgeChunk, NormalizedQuestion, RetrievedChunk
from .retriever import LocalRetriever
from .text_utils import normalize_whitespace, split_text


_TAG_RE = re.compile(r"<[^>]+>")


@dataclass(slots=True)
class ReferenceDocument:
    title: str
    text: str
    source_path: str
    source_url: str = ""
    topic: str = ""
    tags: tuple[str, ...] = ()
    intent_tags: tuple[str, ...] = ()
    source_label: str = "reference_library"
    priority: float = 0.0


class ReferenceLibraryRetriever:
    def __init__(self, settings: AgentSettings) -> None:
        self.settings = settings
        self.reference_settings = settings.references
        self.reference_root = self.reference_settings.reference_library_dir
        self._chunks: list[KnowledgeChunk] | None = None

    def search(
        self,
        queries: list[str],
        *,
        normalized_question: NormalizedQuestion,
        top_k: int | None = None,
    ) -> list[RetrievedChunk]:
        chunks = self._load_chunks()
        if not chunks:
            return []
        retriever = LocalRetriever(chunks)
        return retriever.search(
            queries,
            top_k=top_k or self.reference_settings.reference_top_k,
            normalized_question=normalized_question,
        )

    def status(self) -> dict[str, object]:
        file_count = (
            len([path for path in self.reference_root.rglob("*") if path.is_file()])
            if self.reference_root.exists()
            else 0
        )
        chunks = self._load_chunks()
        return {
            "enabled": self.reference_settings.enabled,
            "reference_root": str(self.reference_root),
            "file_count": file_count,
            "chunk_count": len(chunks),
        }

    def _load_chunks(self) -> list[KnowledgeChunk]:
        if self._chunks is not None:
            return self._chunks
        if not self.reference_settings.enabled or not self.reference_root.exists():
            self._chunks = []
            return self._chunks

        chunks: list[KnowledgeChunk] = []
        doc_index = 0
        for path in sorted(self.reference_root.rglob("*")):
            if not path.is_file():
                continue
            documents = self._read_documents(path)
            for document in documents:
                searchable_text = normalize_whitespace(
                    " ".join(
                        part
                        for part in [
                            document.title,
                            document.topic,
                            " ".join(document.tags),
                            document.text,
                        ]
                        if part
                    )
                )
                for part_index, chunk_text in enumerate(
                    split_text(searchable_text, self.settings.chunk_size, self.settings.chunk_overlap)
                ):
                    if not chunk_text:
                        continue
                    chunks.append(
                        KnowledgeChunk(
                            chunk_id=f"reference::{doc_index}::{part_index}",
                            source_path=document.source_path,
                            source_title=document.title,
                            page_start=part_index + 1,
                            page_end=part_index + 1,
                            extraction_method="reference_library",
                            text=chunk_text,
                            char_count=len(chunk_text),
                            metadata={
                                "source_kind": "reference_library",
                                "source_label": document.source_label or "reference_library",
                                "topic": document.topic or document.title,
                                "external_url": document.source_url,
                                "page_role": "reference",
                                "subsystem_tags": list(document.tags),
                                "intent_tags": list(document.intent_tags),
                                "reference_priority": float(document.priority),
                            },
                        )
                    )
                doc_index += 1
        self._chunks = chunks
        return self._chunks

    def _read_documents(self, path: Path) -> list[ReferenceDocument]:
        suffix = path.suffix.lower()
        if suffix in {".txt", ".md"}:
            text = path.read_text(encoding="utf-8")
            return [
                ReferenceDocument(
                    title=path.stem,
                    text=normalize_whitespace(text),
                    source_path=str(path),
                    topic=path.stem,
                    tags=(),
                    intent_tags=(),
                )
            ]
        if suffix == ".json":
            payload = json.loads(path.read_text(encoding="utf-8"))
            return self._documents_from_json_payload(payload, path)
        if suffix == ".jsonl":
            documents: list[ReferenceDocument] = []
            with path.open("r", encoding="utf-8") as handle:
                for line in handle:
                    if not line.strip():
                        continue
                    payload = json.loads(line)
                    documents.extend(self._documents_from_json_payload(payload, path))
            return documents
        return []

    def _documents_from_json_payload(self, payload: object, path: Path) -> list[ReferenceDocument]:
        if isinstance(payload, list):
            documents: list[ReferenceDocument] = []
            for item in payload:
                documents.extend(self._documents_from_json_payload(item, path))
            return documents
        if not isinstance(payload, dict):
            return []
        title = str(payload.get("title") or payload.get("name") or path.stem)
        text = normalize_whitespace(
            str(payload.get("text") or payload.get("content") or payload.get("abstract") or "")
        )
        if not text:
            return []
        return [
            ReferenceDocument(
                title=title,
                text=text,
                source_path=str(payload.get("source_path") or path),
                source_url=str(payload.get("url") or payload.get("source_url") or ""),
                topic=str(payload.get("topic") or title),
                tags=tuple(self._normalize_tags(payload.get("tags") or payload.get("subsystem_tags"))),
                intent_tags=tuple(self._normalize_tags(payload.get("intent_tags"))),
                source_label=str(payload.get("source_label") or "reference_library"),
                priority=float(payload.get("priority") or 0.0),
            )
        ]

    def _normalize_tags(self, value: object) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            raw_items = re.split(r"[,，;/、\s]+", value)
        elif isinstance(value, (list, tuple, set)):
            raw_items = [str(item) for item in value]
        else:
            raw_items = [str(value)]
        tags: list[str] = []
        seen: set[str] = set()
        for item in raw_items:
            normalized = normalize_whitespace(str(item))
            if not normalized or normalized in seen:
                continue
            seen.add(normalized)
            tags.append(normalized)
        return tags


class RemoteLiteratureRetriever:
    def __init__(self, settings: ReferenceSettings) -> None:
        self.settings = settings

    def search(
        self,
        queries: list[str],
        *,
        normalized_question: NormalizedQuestion,
        top_k: int | None = None,
    ) -> list[RetrievedChunk]:
        if not self.settings.remote_literature_enabled:
            return []

        candidate_chunks: list[KnowledgeChunk] = []
        for query in queries[: self.settings.remote_query_limit]:
            for provider in self.settings.remote_providers:
                try:
                    if provider == "openalex":
                        candidate_chunks.extend(self._search_openalex(query))
                    elif provider == "crossref":
                        candidate_chunks.extend(self._search_crossref(query))
                except Exception:
                    continue
        if not candidate_chunks:
            return []
        retriever = LocalRetriever(candidate_chunks)
        return retriever.search(
            normalized_question.retrieval_queries,
            top_k=top_k or self.settings.reference_top_k,
            normalized_question=normalized_question,
        )

    def _search_openalex(self, query: str) -> list[KnowledgeChunk]:
        url = (
            "https://api.openalex.org/works?search="
            + parse.quote(query)
            + f"&per-page={self.settings.remote_result_limit}"
        )
        payload = self._fetch_json(url)
        chunks: list[KnowledgeChunk] = []
        for index, item in enumerate(payload.get("results", [])):
            title = str(item.get("display_name") or "OpenAlex Work")
            url_value = str(
                item.get("primary_location", {}).get("landing_page_url")
                or item.get("ids", {}).get("doi")
                or item.get("id")
                or ""
            )
            year = item.get("publication_year") or 0
            authors = [
                str(author.get("author", {}).get("display_name", ""))
                for author in item.get("authorships", [])
                if isinstance(author, dict)
            ]
            abstract = self._decode_openalex_abstract(item.get("abstract_inverted_index"))
            summary = abstract or normalize_whitespace(
                " ".join(
                    part
                    for part in [
                        title,
                        str(item.get("primary_location", {}).get("source", {}).get("display_name", "")),
                        ", ".join(author for author in authors[:4] if author),
                    ]
                    if part
                )
            )
            chunk_text = normalize_whitespace(summary)
            if not chunk_text:
                continue
            chunks.append(
                KnowledgeChunk(
                    chunk_id=f"openalex::{index}::{abs(hash(title))}",
                    source_path=url_value or url,
                    source_title=f"OpenAlex | {title}",
                    page_start=int(year or 0),
                    page_end=int(year or 0),
                    extraction_method="remote",
                    text=chunk_text,
                    char_count=len(chunk_text),
                    metadata={
                        "source_kind": "external_literature",
                        "source_label": "external_literature",
                        "provider": "openalex",
                        "external_url": url_value,
                        "authors": authors[:6],
                        "year": year,
                        "topic": normalized_title(title),
                        "page_role": "reference",
                        "subsystem_tags": [],
                    },
                )
            )
        return chunks

    def _search_crossref(self, query: str) -> list[KnowledgeChunk]:
        url = (
            "https://api.crossref.org/works?query="
            + parse.quote(query)
            + f"&rows={self.settings.remote_result_limit}"
        )
        payload = self._fetch_json(url)
        items = payload.get("message", {}).get("items", [])
        chunks: list[KnowledgeChunk] = []
        for index, item in enumerate(items):
            title = ""
            title_list = item.get("title", [])
            if isinstance(title_list, list) and title_list:
                title = str(title_list[0])
            title = title or "Crossref Work"
            year = 0
            date_parts = item.get("issued", {}).get("date-parts", [])
            if date_parts and isinstance(date_parts[0], list) and date_parts[0]:
                year = int(date_parts[0][0])
            authors = []
            for author in item.get("author", []):
                if not isinstance(author, dict):
                    continue
                name = " ".join(part for part in [author.get("given", ""), author.get("family", "")] if part).strip()
                if name:
                    authors.append(name)
            abstract = self._clean_html(str(item.get("abstract", "")))
            venue_list = item.get("container-title", [])
            venue = str(venue_list[0]) if isinstance(venue_list, list) and venue_list else ""
            url_value = str(item.get("URL") or "")
            summary = abstract or normalize_whitespace(
                " ".join(part for part in [title, venue, ", ".join(authors[:4])] if part)
            )
            if not summary:
                continue
            chunks.append(
                KnowledgeChunk(
                    chunk_id=f"crossref::{index}::{abs(hash(title))}",
                    source_path=url_value or url,
                    source_title=f"Crossref | {title}",
                    page_start=year,
                    page_end=year,
                    extraction_method="remote",
                    text=summary,
                    char_count=len(summary),
                    metadata={
                        "source_kind": "external_literature",
                        "source_label": "external_literature",
                        "provider": "crossref",
                        "external_url": url_value,
                        "authors": authors[:6],
                        "year": year,
                        "topic": normalized_title(title),
                        "page_role": "reference",
                        "subsystem_tags": [],
                    },
                )
            )
        return chunks

    def _fetch_json(self, url: str) -> dict[str, object]:
        req = request.Request(
            url,
            headers={
                "Accept": "application/json",
                "User-Agent": self.settings.remote_user_agent,
            },
        )
        try:
            with request.urlopen(req, timeout=self.settings.remote_timeout_seconds) as response:
                return json.loads(response.read().decode("utf-8"))
        except (error.URLError, error.HTTPError, TimeoutError, json.JSONDecodeError):
            return {}

    def _decode_openalex_abstract(self, inverted_index: object) -> str:
        if not isinstance(inverted_index, dict):
            return ""
        pairs: list[tuple[int, str]] = []
        for token, positions in inverted_index.items():
            if not isinstance(positions, list):
                continue
            for position in positions:
                if isinstance(position, int):
                    pairs.append((position, str(token)))
        pairs.sort(key=lambda item: item[0])
        return normalize_whitespace(" ".join(token for _, token in pairs))

    def _clean_html(self, text: str) -> str:
        if not text:
            return ""
        return normalize_whitespace(unescape(_TAG_RE.sub(" ", text)))


def normalized_title(title: str) -> str:
    return normalize_whitespace(title.replace("\n", " "))
