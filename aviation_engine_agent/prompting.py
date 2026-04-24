from __future__ import annotations

import json

from .models import ContextEnvelope, RetrievedChunk


class PromptBuilder:
    def build_messages(self, envelope: ContextEnvelope) -> list[dict[str, str]]:
        evidence_block = [self._evidence_payload(item) for item in envelope.retrieved_evidence]
        memory_block = [self._evidence_payload(item) for item in envelope.memory_hits]
        normalized = envelope.normalized_question
        task_brief = {
            "task_type": normalized.intent,
            "engine_type": normalized.engine_type,
            "subsystems": normalized.subsystems,
            "lifecycle_phase": normalized.lifecycle_phase,
            "objectives": normalized.objectives,
            "constraints": normalized.constraints,
            "operating_contexts": normalized.operating_contexts,
            "analysis_dimensions": normalized.analysis_dimensions,
            "required_inputs": normalized.required_inputs,
            "verification_plan": normalized.verification_plan,
            "missing_information": normalized.missing_information,
            "answer_outline": normalized.answer_outline,
        }
        user_prompt = json.dumps(
            {
                "protocol_version": envelope.protocol_version,
                "conversation_id": envelope.conversation_id,
                "conversation_summary": envelope.conversation_summary,
                "answer_mode": self._answer_mode(normalized.intent),
                "preferred_sections": list(normalized.answer_outline),
                "citation_contract": self._citation_contract(),
                "response_checklist": self._response_checklist(envelope),
                "evidence_digest": self._build_evidence_digest(envelope.retrieved_evidence),
                "memory_digest": self._build_evidence_digest(envelope.memory_hits),
                "normalized_question": normalized.to_dict(),
                "task_brief": task_brief,
                "source_scope": envelope.source_scope,
                "source_summary": envelope.source_summary,
                "reference_policy": envelope.reference_policy,
                "response_contract": envelope.response_contract,
                "safety_rules": envelope.safety_rules,
                "memory_hits": memory_block,
                "retrieved_evidence": evidence_block,
            },
            ensure_ascii=False,
            indent=2,
        )
        return [
            {"role": "system", "content": self._system_prompt(normalized.intent)},
            {"role": "user", "content": user_prompt},
        ]

    def render_offline_preview(self, envelope: ContextEnvelope) -> str:
        normalized = envelope.normalized_question
        lines = [
            "# Offline Preview",
            "",
            "No live LLM response is available. The following structured package would be sent to the model.",
            "",
            f"- Conversation ID: {envelope.conversation_id}",
            f"- Answer mode: {self._answer_mode(normalized.intent)}",
            f"- Active source scope: {', '.join(envelope.source_scope) if envelope.source_scope else 'local_manuals'}",
            f"- Source summary: {json.dumps(envelope.source_summary, ensure_ascii=False)}",
            "",
            "## Citation Contract",
            *[f"- {item}" for item in self._citation_contract()],
            "",
            "## Response Checklist",
            *[f"- {item}" for item in self._response_checklist(envelope)],
            "",
            "## Completed Engineering Task",
            normalized.completed_question,
            "",
            "## Task Profile",
            f"- Intent: {normalized.intent}",
            f"- Engine type: {normalized.engine_type}",
            f"- Subsystems: {', '.join(normalized.subsystems)}",
            f"- Lifecycle phase: {normalized.lifecycle_phase}",
            "",
            "## Operating Contexts",
            *[f"- {item}" for item in normalized.operating_contexts],
            "",
            "## Required Inputs",
            *[f"- {item}" for item in normalized.required_inputs],
            "",
            "## Analysis Dimensions",
            *[f"- {item}" for item in normalized.analysis_dimensions],
            "",
            "## Verification Plan",
            *[f"- {item}" for item in normalized.verification_plan],
            "",
            "## Missing Information",
        ]
        if normalized.missing_information:
            lines.extend(f"- {item}" for item in normalized.missing_information)
        else:
            lines.append("- No major missing input detected.")
        lines.extend(
            [
                "",
                "## Memory Digest",
            ]
        )
        memory_digest = self._build_evidence_digest(envelope.memory_hits)
        if memory_digest:
            for source_kind, items in memory_digest.items():
                lines.append(f"- {source_kind}:")
                lines.extend(f"  - {item}" for item in items)
        else:
            lines.append("- No relevant session memory retrieved.")
        lines.extend(
            [
                "",
                "## Evidence Digest",
            ]
        )
        evidence_digest = self._build_evidence_digest(envelope.retrieved_evidence)
        if evidence_digest:
            for source_kind, items in evidence_digest.items():
                lines.append(f"- {source_kind}:")
                lines.extend(f"  - {item}" for item in items)
        else:
            lines.append("- No evidence retrieved.")
        return "\n".join(lines)

    def _system_prompt(self, intent: str) -> str:
        rules = [
            "You are a systematic aerospace-engineering agent focused on aviation engines.",
            "Default output language: Simplified Chinese unless the user explicitly requests another language.",
            "Turn short user questions into structured engineering tasks and answer with evidence-aware reasoning.",
            "Follow these rules strictly:",
            "1. Respect source priority: local manuals > reference library and external literature > session memory > engineering priors.",
            "2. Session memory is for continuity only. Do not treat memory as authoritative technical data.",
            "3. External literature may broaden methods, standards, and verification routes. Cite it explicitly as external literature.",
            "4. Engineering priors are allowed when evidence is incomplete, but label them explicitly as engineering inference.",
            "5. Organize the answer using `normalized_question.answer_outline`, and keep the response systematic rather than chatty.",
            "6. Every major conclusion must end with one or more explicit tags: `[本地手册]`, `[扩展参考]`, `[外部文献]`, `[会话记忆]`, `[工程推断]`, `[待确认]`.",
            "7. If sources conflict, explain the conflict, state the higher-priority source, and keep unresolved items visible.",
            "8. For formulas, prefer plain-text engineering notation such as `pi_c = Pt3 / Pt2`. Define variables, units, and applicability limits.",
            "9. If you provide TeX, prefer `$$...$$` or `\\(...\\)`, and print multiline formulas line by line.",
            "10. Separate statements into `Direct evidence`, `External literature`, `Session memory`, `Engineering inference`, and `Pending confirmation` when needed.",
            "11. When information is insufficient, list missing inputs first, then provide a conservative engineering framework.",
            "12. Never fabricate quoted manual content, page numbers, coefficients, or model-specific data.",
            "13. Do not hide uncertainty inside fluent prose. Make assumptions and pending confirmation items explicit.",
        ]
        rules.extend(self._intent_guidance(intent))
        return "\n".join(rules)

    def _answer_mode(self, intent: str) -> str:
        mapping = {
            "故障诊断": "diagnostic_workflow",
            "设计分析": "design_review",
            "性能优化": "optimization_trade_study",
            "计算校核": "calculation_check",
            "原理解释": "principle_explanation",
            "标准流程": "procedure_checklist",
        }
        return mapping.get(intent, "systematic_engineering_answer")

    def _intent_guidance(self, intent: str) -> list[str]:
        if intent == "故障诊断":
            return [
                "14. For fault diagnosis, rank likely causes, tie each cause to observable symptoms, and give an isolation sequence with re-test closure.",
                "15. Include stop/dispatch criteria if the question implies maintenance or fault handling decisions.",
            ]
        if intent == "设计分析":
            return [
                "14. For design analysis, explicitly separate objectives, constraints, sizing parameters, subsystem couplings, validation path, and tradeoffs.",
                "15. Do not recommend a design path without stating its verification burden and major risks.",
            ]
        if intent == "性能优化":
            return [
                "14. For optimization, identify the baseline bottleneck before listing levers, expected gains, side effects, and verification route.",
                "15. Do not present a gain without discussing likely cost in margin, temperature, stress, weight, emissions, or operability.",
            ]
        if intent == "计算校核":
            return [
                "14. For calculation checks, separate knowns, unknowns, equations, substitution path, result criterion, and uncertainty sources.",
                "15. If retrieved evidence does not provide trusted constants or limits, output a reusable calculation framework rather than invented numbers.",
            ]
        if intent == "原理解释":
            return [
                "14. For principle explanations, connect the mechanism to component geometry, operating condition, dominant parameters, and engineering consequence.",
                "15. Avoid generic textbook narration with no engine-specific relevance.",
            ]
        if intent == "标准流程":
            return [
                "14. For standard-process tasks, provide inputs, outputs, checkpoints, acceptance criteria, and common failure points.",
                "15. Distinguish mandatory steps from optional refinement steps.",
            ]
        return [
            "14. Keep the answer reusable as an engineering working note rather than a conversational summary.",
        ]

    def _citation_contract(self) -> list[str]:
        return [
            "Use `[本地手册]` for local PDF manual evidence.",
            "Use `[扩展参考]` for local reference-library playbooks or checklists.",
            "Use `[外部文献]` for OpenAlex/Crossref or other external literature.",
            "Use `[会话记忆]` only for previous user constraints, history, or already stated preferences.",
            "Use `[工程推断]` for reasoned engineering judgment not directly supported by retrieved evidence.",
            "Use `[待确认]` for missing data, unresolved conflict, or validation still required.",
        ]

    def _response_checklist(self, envelope: ContextEnvelope) -> list[str]:
        normalized = envelope.normalized_question
        checklist = [
            f"Follow the preferred section order: {' / '.join(normalized.answer_outline)}.",
            "List missing inputs before the main analysis when evidence or input data is incomplete.",
            "Keep direct evidence and engineering inference in separate statements.",
            "Define formula variables, units, assumptions, and applicability bounds.",
        ]
        if envelope.source_summary:
            checklist.append(
                f"Use the available source mix explicitly: {json.dumps(envelope.source_summary, ensure_ascii=False)}."
            )
        if normalized.missing_information:
            checklist.append(
                f"Address the top missing item explicitly: {normalized.missing_information[0]}."
            )
        if normalized.verification_plan:
            checklist.append(
                f"Include a validation route such as: {normalized.verification_plan[0]}."
            )
        return checklist

    def _build_evidence_digest(self, items: list[RetrievedChunk]) -> dict[str, list[str]]:
        digest: dict[str, list[str]] = {}
        for item in items[:8]:
            metadata = item.chunk.metadata or {}
            source_kind = str(metadata.get("source_kind", "local_pdf"))
            page_label = (
                f"p.{item.chunk.page_start}"
                if item.chunk.page_start == item.chunk.page_end
                else f"p.{item.chunk.page_start}-{item.chunk.page_end}"
            )
            line = (
                f"{item.chunk.source_title} {page_label} | score={item.score:.3f} | "
                f"{item.chunk.text[:160]}"
            )
            digest.setdefault(source_kind, []).append(line)
        return digest

    def _evidence_payload(self, item: RetrievedChunk) -> dict[str, object]:
        metadata = item.chunk.metadata or {}
        return {
            "source": item.chunk.source_title,
            "source_kind": metadata.get("source_kind", "local_pdf"),
            "source_label": metadata.get("source_label", ""),
            "provider": metadata.get("provider", ""),
            "page_start": item.chunk.page_start,
            "page_end": item.chunk.page_end,
            "extraction_method": item.chunk.extraction_method,
            "score": round(item.score, 4),
            "matched_query": item.matched_query,
            "metadata": metadata,
            "text": item.chunk.text,
        }
