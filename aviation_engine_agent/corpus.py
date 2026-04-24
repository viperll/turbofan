from __future__ import annotations

import re
from dataclasses import dataclass


VOLUME_TOPIC_MAP: dict[str, str] = {
    "第1册": "通用基础",
    "第2册": "工程制图及标准",
    "第3册": "可靠性及维修性",
    "第4册": "计算机辅助设计",
    "第5册": "涡喷及涡扇发动机总体",
    "第6册": "涡桨及涡轴发动机总体",
    "第7册": "进排气装置",
    "第8册": "压气机",
    "第9册": "主燃烧室",
    "第10册": "涡轮",
    "第11册": "加力燃烧室",
    "第12册": "传动及润滑系统",
    "第13册": "减速器",
    "第14册": "辅助动力装置及起动机",
    "第15册": "控制及燃油系统",
    "第16册": "空气系统及传热分析",
    "第17册": "载荷及机匣承力件强度分析",
    "第18册": "叶片轮盘及主轴强度分析",
    "第19册": "转子动力学及整机振动",
}

SUBSYSTEM_VOLUME_HINTS: dict[str, tuple[str, ...]] = {
    "总体设计": ("第1册", "第5册", "第6册"),
    "工程制图及标准": ("第2册",),
    "可靠性及维修性": ("第3册",),
    "计算机辅助设计": ("第4册",),
    "压气机": ("第8册",),
    "主燃烧室": ("第9册",),
    "涡轮": ("第10册",),
    "加力燃烧室": ("第11册",),
    "传动及润滑系统": ("第12册",),
    "减速器": ("第13册",),
    "辅助动力装置": ("第14册",),
    "控制及燃油系统": ("第15册",),
    "空气系统及传热": ("第16册",),
    "载荷及机匣承力件强度": ("第17册",),
    "叶片轮盘及主轴强度": ("第18册",),
    "转子动力学及整机振动": ("第19册",),
    "结构强度": ("第17册", "第18册", "第19册"),
    "进排气装置": ("第7册",),
}

PAGE_ROLE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "contributors": ("编委会", "主编", "副主编", "撰稿人", "审委"),
    "front_matter": ("isbn", "内容提要", "前言", "责任编辑", "出版", "版权"),
    "toc": ("目录", "目次", "contents"),
}

_VOLUME_RE = re.compile(r"第\d+册")


@dataclass(frozen=True, slots=True)
class SourceMetadata:
    source_title: str
    volume_label: str
    topic: str
    subsystem_tags: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "source_title": self.source_title,
            "volume_label": self.volume_label,
            "topic": self.topic,
            "subsystem_tags": list(self.subsystem_tags),
        }


def parse_source_metadata(source_title: str) -> SourceMetadata:
    volume_match = _VOLUME_RE.search(source_title)
    volume_label = volume_match.group(0) if volume_match else ""
    topic = VOLUME_TOPIC_MAP.get(volume_label, source_title)

    subsystem_tags = [
        subsystem
        for subsystem, volume_labels in SUBSYSTEM_VOLUME_HINTS.items()
        if volume_label and volume_label in volume_labels
    ]
    if not subsystem_tags:
        subsystem_tags = _infer_subsystems_from_title(source_title)

    return SourceMetadata(
        source_title=source_title,
        volume_label=volume_label,
        topic=topic,
        subsystem_tags=tuple(dict.fromkeys(subsystem_tags)),
    )


def build_chunk_metadata(source_title: str, page_number: int, text: str, extraction_method: str) -> dict[str, object]:
    source = parse_source_metadata(source_title)
    page_role = detect_page_role(page_number=page_number, text=text)
    return {
        **source.to_dict(),
        "page_role": page_role,
        "quality_flags": collect_quality_flags(text=text, page_number=page_number, extraction_method=extraction_method),
    }


def detect_page_role(*, page_number: int, text: str) -> str:
    lowered = text.lower()
    volume_hits = len(re.findall(r"第\s*\d+\s*册", text))
    topic_hits = sum(1 for topic in VOLUME_TOPIC_MAP.values() if topic in text)
    if volume_hits >= 4 or "各册名称" in text or topic_hits >= 5:
        return "collection_list"
    if any(keyword in lowered for keyword in PAGE_ROLE_KEYWORDS["toc"]):
        return "toc"
    if page_number <= 12:
        for role in ("contributors", "front_matter"):
            if any(keyword in lowered for keyword in PAGE_ROLE_KEYWORDS[role]):
                return role
    return "content"


def collect_quality_flags(*, text: str, page_number: int, extraction_method: str) -> list[str]:
    lowered = text.lower()
    flags: list[str] = []
    if extraction_method == "ocr":
        if lowered.count("isbn") > 0 or "~" in lowered or "$" in lowered:
            flags.append("ocr_header_noise")
    if page_number <= 3:
        flags.append("early_page")
    if len(text) < 120:
        flags.append("short_text")
    if sum(char.isdigit() for char in text) > max(10, len(text) // 4):
        flags.append("digit_heavy")
    return flags


def subsystem_hint_titles(subsystems: list[str]) -> set[str]:
    labels: set[str] = set()
    for subsystem in subsystems:
        for label in SUBSYSTEM_VOLUME_HINTS.get(subsystem, ()):
            labels.add(label)
    return labels


def _infer_subsystems_from_title(source_title: str) -> list[str]:
    title = source_title.lower()
    candidates = {
        "工程制图及标准": ("制图", "标准", "公差"),
        "可靠性及维修性": ("可靠性", "维修性", "维修"),
        "计算机辅助设计": ("辅助设计", "cad", "计算机"),
        "压气机": ("压气机",),
        "涡轮": ("涡轮",),
        "主燃烧室": ("燃烧室",),
        "控制及燃油系统": ("燃油", "控制"),
        "传动及润滑系统": ("传动", "润滑"),
        "空气系统及传热": ("空气系统", "传热"),
        "载荷及机匣承力件强度": ("机匣", "承力件", "载荷"),
        "叶片轮盘及主轴强度": ("叶片", "轮盘", "主轴"),
        "转子动力学及整机振动": ("转子动力学", "振动"),
        "结构强度": ("强度", "振动", "转子"),
    }
    results = [
        subsystem
        for subsystem, keywords in candidates.items()
        if any(keyword in title for keyword in keywords)
    ]
    return results or ["总体设计"]
