from __future__ import annotations

import unittest

from aviation_engine_agent.question_expander import QuestionExpander


class QuestionExpanderTests(unittest.TestCase):
    def test_expand_compressor_surge_question(self) -> None:
        expander = QuestionExpander()
        result = expander.expand("压气机喘振怎么分析")
        self.assertEqual(result.intent, "设计分析")
        self.assertIn("压气机", result.subsystems)
        self.assertTrue(any("稳定裕度" in item for item in result.analysis_dimensions))
        self.assertTrue(any("总压比" in item for item in result.required_inputs))
        self.assertTrue(any("公式表达要求" in line for line in result.completed_question.splitlines()))

    def test_expand_diagnosis_question(self) -> None:
        expander = QuestionExpander()
        result = expander.expand("燃油系统故障怎么排查")
        self.assertEqual(result.intent, "故障诊断")
        self.assertIn("控制及燃油系统", result.subsystems)
        self.assertTrue(any("排查" in item or "复测" in item for item in result.verification_plan))
        self.assertTrue(any("报码" in item or "现象" in item for item in result.missing_information))
        self.assertTrue(any("目前能观测到哪些现象" in item for item in result.follow_up_questions))

    def test_expand_turbine_question(self) -> None:
        expander = QuestionExpander()
        result = expander.expand("涡轮叶片冷却设计需要考虑哪些约束")
        self.assertIn("涡轮", result.subsystems)
        self.assertTrue(any("冷气量" in item for item in result.required_inputs))
        self.assertTrue(any("热应力" in item for item in result.analysis_dimensions))
        self.assertTrue(any("冷却" in query for query in result.retrieval_queries))

    def test_expand_rotor_dynamics_question(self) -> None:
        expander = QuestionExpander()
        result = expander.expand("转子动力学和整机振动分析要看什么")
        self.assertIn("转子动力学及整机振动", result.subsystems)
        self.assertTrue(any("临界转速" in item for item in result.analysis_dimensions))
        self.assertTrue(any("Campbell" in item for item in result.verification_plan))
        self.assertTrue(any("转子动力学" in query for query in result.retrieval_queries))


if __name__ == "__main__":
    unittest.main()
