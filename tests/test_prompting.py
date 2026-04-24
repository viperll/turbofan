from __future__ import annotations

import json
import unittest

from aviation_engine_agent.models import ContextEnvelope, NormalizedQuestion
from aviation_engine_agent.prompting import PromptBuilder


class PromptBuilderTests(unittest.TestCase):
    def test_system_prompt_covers_multisource_reasoning_rules(self) -> None:
        question = NormalizedQuestion(
            original_input="compressor surge margin",
            completed_question="Analyze compressor surge margin with evidence-aware engineering structure.",
            intent="计算校核",
            engine_type="航空发动机",
            subsystems=["压气机"],
            lifecycle_phase="详细设计阶段",
            objectives=["给出计算框架"],
            constraints=["必须说明边界"],
            key_terms=["压气机", "喘振"],
            retrieval_queries=["压气机 喘振 公式"],
            output_contract=["公式要说明变量和单位"],
            assumptions=["按常见设计点分析"],
            operating_contexts=["设计点工况"],
            required_inputs=["Pt2", "Pt3"],
            analysis_dimensions=["公式适用性"],
            verification_plan=["校核公式与边界"],
            missing_information=["缺少具体数值"],
            follow_up_questions=["是否已有 Pt2 与 Pt3 数据"],
            answer_outline=["任务重述", "公式", "判据"],
        )
        envelope = ContextEnvelope(
            protocol_version="aviation-engine-agent/v4",
            domain="aviation_engineering",
            user_input="compressor surge margin",
            conversation_summary="",
            conversation_id="conv-demo",
            normalized_question=question,
            retrieved_evidence=[],
            memory_hits=[],
            source_scope=["local_manuals", "external_literature", "engineering_priors"],
            source_summary={"local_pdf": 2, "external_literature": 1},
            reference_policy=[],
            response_contract=[],
            safety_rules=[],
        )

        messages = PromptBuilder().build_messages(envelope)
        system_prompt = messages[0]["content"]
        user_payload = json.loads(messages[1]["content"])

        self.assertIn("local manuals > reference library and external literature", system_prompt)
        self.assertIn("Session memory is for continuity only", system_prompt)
        self.assertIn("plain-text engineering notation", system_prompt)
        self.assertIn("`$$...$$`", system_prompt)
        self.assertIn("[本地手册]", system_prompt)
        self.assertIn("If sources conflict", system_prompt)
        self.assertEqual(user_payload["answer_mode"], "calculation_check")
        self.assertIn("citation_contract", user_payload)
        self.assertIn("response_checklist", user_payload)
        self.assertIn("evidence_digest", user_payload)

    def test_fault_diagnosis_prompt_uses_intent_specific_guidance(self) -> None:
        question = NormalizedQuestion(
            original_input="fuel fault",
            completed_question="Diagnose a fuel-system fault with ranked causes and validation steps.",
            intent="故障诊断",
            engine_type="航空发动机",
            subsystems=["控制及燃油系统"],
            lifecycle_phase="在役排故阶段",
            objectives=["明确故障原因"],
            constraints=["需要区分症状和根因"],
            key_terms=["燃油系统", "故障"],
            retrieval_queries=["燃油系统 故障 排查"],
            output_contract=["先现象后机理"],
            assumptions=[],
            operating_contexts=["故障复现工况"],
            required_inputs=["报码", "压力趋势"],
            analysis_dimensions=["故障链路"],
            verification_plan=["复测闭环"],
            missing_information=["缺少故障报码"],
            follow_up_questions=["是否已有报码"],
            answer_outline=["任务重述", "故障机理", "排查路径"],
        )
        envelope = ContextEnvelope(
            protocol_version="aviation-engine-agent/v4",
            domain="aviation_engineering",
            user_input="fuel fault",
            conversation_summary="",
            conversation_id="conv-fault",
            normalized_question=question,
            retrieved_evidence=[],
            memory_hits=[],
            source_scope=["local_manuals"],
            source_summary={"local_pdf": 1},
            reference_policy=[],
            response_contract=[],
            safety_rules=[],
        )

        system_prompt = PromptBuilder().build_messages(envelope)[0]["content"]
        self.assertIn("rank likely causes", system_prompt)
        self.assertIn("isolation sequence", system_prompt)


if __name__ == "__main__":
    unittest.main()
