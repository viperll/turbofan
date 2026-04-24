from __future__ import annotations

from .models import ContextEnvelope, NormalizedQuestion, RetrievedChunk


class ContextProtocolBuilder:
    PROTOCOL_VERSION = "aviation-engine-agent/v4"

    def build(
        self,
        *,
        user_input: str,
        conversation_id: str,
        normalized_question: NormalizedQuestion,
        evidence: list[RetrievedChunk],
        memory_hits: list[RetrievedChunk],
        source_scope: list[str],
        source_summary: dict[str, int],
        enable_engineering_priors: bool,
        conversation_summary: str = "",
    ) -> ContextEnvelope:
        response_contract = [
            "Answer in a systematic engineering format: task scope, key parameters, analysis path, validation route, risks, and pending items.",
            "Use `normalized_question.answer_outline` as the primary section order unless the user explicitly requests another format.",
            "Every major conclusion must be tagged as one of `[本地手册]`, `[扩展参考]`, `[外部文献]`, `[会话记忆]`, `[工程推断]`, or `[待确认]`.",
            "Bind critical conclusions to cited evidence when available; mark unsupported parts as engineering inference instead of implying source support.",
            "Use plain-text engineering notation for formulas and define variables, units, assumptions, and applicability limits.",
            "If information is incomplete, list missing inputs before giving a conservative analysis framework.",
            "If sources conflict, add a dedicated conflict-resolution explanation and choose the higher-priority source explicitly.",
        ]
        response_contract.extend(self._intent_response_contract(normalized_question.intent))

        if enable_engineering_priors:
            response_contract.append(
                "Engineering priors may be used to bridge evidence gaps, but must stay explicitly bounded by assumptions and uncertainty."
            )

        safety_rules = [
            "Do not fabricate manual data, coefficients, quotations, page numbers, or model-specific limits.",
            "Do not present engineering common sense as if it were quoted from retrieved evidence.",
            "Session memory is for conversational continuity only and cannot override manuals or verifiable literature.",
            "When calculations are discussed, state assumptions, boundaries, uncertainty, and validation route.",
            "When evidence is thin, prefer a reusable engineering method over a false-precision numeric conclusion.",
            "Do not merge evidence and inference into a single unsupported sentence.",
        ]

        reference_policy = [
            "Priority order: local manual evidence > reference library and external literature > session memory > engineering priors.",
            "Local manuals anchor definitions, subsystem-specific constraints, and page-bound evidence.",
            "Reference library content is used for structured engineering playbooks, checklists, and review heuristics.",
            "External literature is used to widen engineering perspective, methods, standards, and validation references.",
            "Session memory keeps continuity of previous turns, requirements, and user preferences, but is not authoritative technical proof.",
        ]
        if enable_engineering_priors:
            reference_policy.append(
                "Engineering priors are allowed when evidence is sparse, but they must stay clearly labeled and must not override higher-priority evidence."
            )

        return ContextEnvelope(
            protocol_version=self.PROTOCOL_VERSION,
            domain="aviation_engineering",
            user_input=user_input,
            conversation_summary=conversation_summary,
            conversation_id=conversation_id,
            normalized_question=normalized_question,
            retrieved_evidence=evidence,
            memory_hits=memory_hits,
            source_scope=source_scope,
            source_summary=source_summary,
            reference_policy=reference_policy,
            response_contract=response_contract,
            safety_rules=safety_rules,
        )

    def _intent_response_contract(self, intent: str) -> list[str]:
        if intent == "故障诊断":
            return [
                "For fault diagnosis, separate observed symptoms, likely mechanism chain, isolation steps, re-test loop, and stop/dispatch criteria.",
                "Rank fault causes by likelihood and observability instead of listing them as an unordered set.",
            ]
        if intent == "设计分析":
            return [
                "For design analysis, explicitly distinguish objectives, constraints, key sizing parameters, coupling relationships, and validation path.",
                "Show engineering tradeoffs instead of presenting a single-path recommendation without context.",
            ]
        if intent == "性能优化":
            return [
                "For optimization, identify the baseline bottleneck first, then list adjustable levers, expected gains, side effects, and verification route.",
                "Do not recommend a performance improvement without stating its likely cost in margin, temperature, stress, emissions, or operability.",
            ]
        if intent == "计算校核":
            return [
                "For calculation checks, separate knowns, unknowns, equations, substitution path, result criterion, and uncertainty sources.",
                "If no trusted coefficients or limits are retrieved, provide a calculation framework rather than inventing constants.",
            ]
        if intent == "原理解释":
            return [
                "For principle explanations, connect the mechanism to component geometry, operating condition, dominant parameters, and engineering consequence.",
                "Avoid textbook-only narration; always land the explanation on engine behavior, design, or verification meaning.",
            ]
        if intent == "标准流程":
            return [
                "For standard-process tasks, provide a checklist-style workflow with inputs, outputs, checkpoints, acceptance criteria, and common failure points.",
                "Distinguish mandatory steps from optional refinement steps.",
            ]
        return []
