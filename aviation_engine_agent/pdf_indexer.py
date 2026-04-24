from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np
import pypdfium2 as pdfium
from pypdf import PdfReader
from rapidocr_onnxruntime import RapidOCR

from .config import AgentSettings
from .corpus import build_chunk_metadata, detect_page_role
from .models import KnowledgeChunk
from .text_utils import is_low_signal_text, normalize_whitespace, split_text


@dataclass(slots=True)
class PageExtraction:
    page_number: int
    text: str
    extraction_method: str


class PDFKnowledgeIndexer:
    def __init__(self, settings: AgentSettings) -> None:
        self.settings = settings
        self.settings.ensure_paths()
        self.ocr_engine = RapidOCR() if self.settings.ocr_enabled else None

    def build_index(
        self,
        *,
        force: bool = False,
        max_pages_per_pdf: int | None = None,
        pdf_limit: int | None = None,
        match: str | None = None,
        include_pdfs: list[str] | None = None,
    ) -> dict[str, object]:
        pdf_paths = sorted(self.settings.pdf_root.glob("*.pdf"))
        if include_pdfs:
            include_set = {name.strip().lower() for name in include_pdfs if name.strip()}
            pdf_paths = [path for path in pdf_paths if path.name.lower() in include_set]
        if match:
            pdf_paths = [path for path in pdf_paths if match.lower() in path.name.lower()]
        if pdf_limit is not None:
            pdf_paths = pdf_paths[:pdf_limit]

        manifest_path = self.settings.index_dir / "manifest.json"
        existing_manifest = self._load_manifest(manifest_path)
        manifest: dict[str, object] = {
            "pdf_root": str(self.settings.pdf_root),
            "files": existing_manifest.get("files", []),
            "total_pages_processed": 0,
            "total_chunks": 0,
        }
        merged_files: dict[str, dict[str, object]] = {
            str(item.get("pdf_name")): dict(item)
            for item in manifest["files"]
            if item.get("pdf_name")
        }
        for pdf_path in pdf_paths:
            record = self._index_pdf(
                pdf_path=pdf_path,
                force=force,
                max_pages=max_pages_per_pdf,
            )
            previous = merged_files.get(record["pdf_name"], {})
            if record.get("status") == "skipped" and previous:
                merged_files[record["pdf_name"]] = previous
            else:
                merged_files[record["pdf_name"]] = {**previous, **record}

        manifest["files"] = sorted(merged_files.values(), key=lambda item: str(item.get("pdf_name", "")))
        manifest["total_pages_processed"] = sum(int(item.get("pages_processed", 0)) for item in manifest["files"])
        manifest["total_chunks"] = sum(int(item.get("chunk_count", 0)) for item in manifest["files"])
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        return manifest

    def _index_pdf(self, *, pdf_path: Path, force: bool, max_pages: int | None) -> dict[str, object]:
        file_key = hashlib.sha1(str(pdf_path).encode("utf-8")).hexdigest()[:16]
        output_path = self.settings.index_dir / "chunks" / f"{file_key}.jsonl"
        if output_path.exists() and not force:
            pages_processed, chunk_count = self._summarize_existing_chunk_file(output_path)
            return {
                "pdf_name": pdf_path.name,
                "status": "skipped",
                "pages_processed": pages_processed,
                "chunk_count": chunk_count,
                "chunk_file": str(output_path),
            }

        page_extractions = list(self._extract_pages(pdf_path, max_pages=max_pages))
        chunk_count = 0
        with output_path.open("w", encoding="utf-8") as handle:
            for page in page_extractions:
                for chunk_index, chunk_text in enumerate(
                    split_text(page.text, self.settings.chunk_size, self.settings.chunk_overlap)
                ):
                    chunk = KnowledgeChunk(
                        chunk_id=f"{file_key}-{page.page_number}-{chunk_index}",
                        source_path=str(pdf_path),
                        source_title=pdf_path.stem,
                        page_start=page.page_number,
                        page_end=page.page_number,
                        extraction_method=page.extraction_method,
                        text=chunk_text,
                        char_count=len(chunk_text),
                        metadata=build_chunk_metadata(
                            source_title=pdf_path.stem,
                            page_number=page.page_number,
                            text=chunk_text,
                            extraction_method=page.extraction_method,
                        ),
                    )
                    handle.write(json.dumps(chunk.to_dict(), ensure_ascii=False) + "\n")
                    chunk_count += 1

        return {
            "pdf_name": pdf_path.name,
            "status": "indexed",
            "pages_processed": len(page_extractions),
            "chunk_count": chunk_count,
            "chunk_file": str(output_path),
        }

    def _summarize_existing_chunk_file(self, output_path: Path) -> tuple[int, int]:
        chunk_count = 0
        pages: set[int] = set()
        with output_path.open("r", encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                chunk_count += 1
                payload = json.loads(line)
                pages.add(int(payload.get("page_start", 0)))
        return len(pages), chunk_count

    def _extract_pages(self, pdf_path: Path, *, max_pages: int | None) -> Iterable[PageExtraction]:
        reader = PdfReader(str(pdf_path))
        rendered_pdf = pdfium.PdfDocument(str(pdf_path)) if self.settings.ocr_enabled else None
        page_total = len(reader.pages)
        upper_bound = min(page_total, max_pages) if max_pages is not None else page_total

        for page_index in range(upper_bound):
            raw_text = normalize_whitespace(reader.pages[page_index].extract_text() or "")
            if len(raw_text) >= self.settings.min_direct_text_chars:
                if self._should_keep_page(raw_text, page_index + 1):
                    yield PageExtraction(page_number=page_index + 1, text=raw_text, extraction_method="direct")
                continue

            if rendered_pdf is None or self.ocr_engine is None:
                continue

            ocr_text = self._ocr_page(rendered_pdf, page_index)
            if ocr_text and self._should_keep_page(ocr_text, page_index + 1):
                yield PageExtraction(page_number=page_index + 1, text=ocr_text, extraction_method="ocr")

    def _ocr_page(self, rendered_pdf: pdfium.PdfDocument, page_index: int) -> str:
        page = rendered_pdf[page_index]
        bitmap = page.render(scale=self.settings.ocr_render_scale)
        image = np.array(bitmap.to_pil())
        result, _ = self.ocr_engine(image)
        if not result:
            return ""
        text = " ".join(item[1] for item in result if len(item) >= 2)
        return normalize_whitespace(text)

    def _should_keep_page(self, text: str, page_number: int) -> bool:
        if is_low_signal_text(text):
            return False
        page_role = detect_page_role(page_number=page_number, text=text)
        if page_role == "front_matter" and page_number <= 4:
            return False
        if page_role in {"contributors", "toc", "collection_list"}:
            return False
        return True

    def _load_manifest(self, manifest_path: Path) -> dict[str, object]:
        if not manifest_path.exists():
            return {}
        return json.loads(manifest_path.read_text(encoding="utf-8"))
