from __future__ import annotations

import re
from collections import Counter


_SPACE_RE = re.compile(r"\s+")
_TOKEN_RE = re.compile(r"[\u4e00-\u9fff]{2,}|[A-Za-z0-9_+-]+")


def normalize_whitespace(text: str) -> str:
    return _SPACE_RE.sub(" ", text).strip()


def tokenize(text: str) -> list[str]:
    normalized = normalize_whitespace(text.lower())
    tokens: list[str] = []
    for token in _TOKEN_RE.findall(normalized):
        if any("\u4e00" <= char <= "\u9fff" for char in token):
            tokens.append(token)
            if len(token) > 2:
                tokens.extend(token[index : index + 2] for index in range(len(token) - 1))
        else:
            tokens.append(token)
    return tokens


def token_counter(text: str) -> Counter[str]:
    return Counter(tokenize(text))


def split_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    content = normalize_whitespace(text)
    if not content:
        return []
    if len(content) <= chunk_size:
        return [content]

    chunks: list[str] = []
    step = max(1, chunk_size - chunk_overlap)
    start = 0
    while start < len(content):
        end = min(len(content), start + chunk_size)
        chunk = content[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(content):
            break
        start += step
    return chunks


def chinese_ratio(text: str) -> float:
    if not text:
        return 0.0
    chinese_chars = sum(1 for char in text if "\u4e00" <= char <= "\u9fff")
    return chinese_chars / len(text)


def is_low_signal_text(text: str) -> bool:
    normalized = normalize_whitespace(text)
    if not normalized:
        return True
    if len(normalized) < 40:
        return True
    if chinese_ratio(normalized) < 0.08 and len(normalized) < 180:
        return True
    alnum = sum(char.isalnum() for char in normalized)
    return alnum < max(12, len(normalized) // 8)
