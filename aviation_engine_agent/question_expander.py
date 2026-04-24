from __future__ import annotations

from dataclasses import dataclass

from .models import NormalizedQuestion
from .text_utils import normalize_whitespace, tokenize


@dataclass(frozen=True, slots=True)
class IntentProfile:
    aliases: tuple[str, ...]
    objectives: tuple[str, ...]
    output_contract: tuple[str, ...]
    answer_outline: tuple[str, ...]
    analysis_focus: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SubsystemProfile:
    aliases: tuple[str, ...]
    required_inputs: tuple[str, ...]
    operating_contexts: tuple[str, ...]
    analysis_dimensions: tuple[str, ...]
    verification_plan: tuple[str, ...]
    design_constraints: tuple[str, ...]
    failure_modes: tuple[str, ...]
    retrieval_terms: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class DomainLexicon:
    engine_types: dict[str, tuple[str, ...]]
    subsystems: dict[str, SubsystemProfile]
    intents: dict[str, IntentProfile]
    lifecycle_phases: dict[str, tuple[str, ...]]


GENERIC_SUBSYSTEM = "总体设计"
GENERIC_ENGINE = "航空发动机"
GENERIC_PHASE = "详细设计阶段"

LEXICON = DomainLexicon(
    engine_types={
        "涡扇发动机": ("涡扇", "turbofan"),
        "涡喷发动机": ("涡喷", "turbojet"),
        "涡轴发动机": ("涡轴", "turboshaft"),
        "涡桨发动机": ("涡桨", "turboprop"),
        "辅助动力装置": ("apu", "辅助动力装置"),
        GENERIC_ENGINE: ("发动机", "航发", "航空发动机"),
    },
    subsystems={
        "工程制图及标准": SubsystemProfile(
            aliases=("制图", "标准", "尺寸标注", "公差"),
            required_inputs=("图样用途", "关键尺寸链", "公差等级", "制造基准"),
            operating_contexts=("区分方案图、零件图、装配图和工艺图",),
            analysis_dimensions=("尺寸链闭合", "公差分配", "接口一致性", "标准符合性"),
            verification_plan=("按标准逐项校图", "复核关键尺寸链和基准", "检查装配接口一致性"),
            design_constraints=("必须符合相关制图与标注标准", "需要兼顾制造、装配与检测可实施性"),
            failure_modes=("尺寸链冲突", "基准定义不清", "接口不闭合"),
            retrieval_terms=("工程制图 标准 标注 公差 装配接口",),
        ),
        "可靠性及维修性": SubsystemProfile(
            aliases=("可靠性", "维修性", "维修", "故障率", "可维护性"),
            required_inputs=("任务剖面", "故障统计", "维修资源", "平均修复时间"),
            operating_contexts=("区分设计可靠性分析与在役维修策略分析",),
            analysis_dimensions=("故障模式与影响", "维修策略", "可达性", "备件保障"),
            verification_plan=("开展 FMEA/FMECA", "统计 MTBF/MTTR", "评估维修工时与可达性"),
            design_constraints=("不能脱离使用保障场景讨论可靠性", "需要区分预防性维修与纠正性维修"),
            failure_modes=("高故障率部位", "维修窗口不足", "故障隔离性差"),
            retrieval_terms=("可靠性 维修性 FMEA MTBF MTTR 故障率 维修策略",),
        ),
        "计算机辅助设计": SubsystemProfile(
            aliases=("计算机辅助设计", "cad", "辅助设计", "数值设计"),
            required_inputs=("几何参数", "参数化规则", "约束关系", "设计变量"),
            operating_contexts=("明确是几何建模、参数化设计还是多学科优化场景",),
            analysis_dimensions=("参数化建模", "设计变量管理", "几何约束", "多学科接口"),
            verification_plan=("检查参数一致性", "验证模型重建稳定性", "核对上下游数据接口"),
            design_constraints=("需要保证几何和分析模型之间可追踪", "不能脱离已有标准件与接口要求"),
            failure_modes=("参数失效", "几何约束冲突", "模型版本不一致"),
            retrieval_terms=("CAD 参数化 设计变量 约束接口 优化建模",),
        ),
        "压气机": SubsystemProfile(
            aliases=("压气机", "压缩机", "喘振", "失速"),
            required_inputs=("总压比", "流量", "转速", "效率目标", "级数/级负荷"),
            operating_contexts=("明确设计点、非设计点、加减速过程以及进口畸变工况",),
            analysis_dimensions=("流量匹配", "稳定裕度", "级间负荷分配", "效率与裕度权衡", "失速/喘振机理"),
            verification_plan=("结合特性图核对工作线与喘振线", "检查级间匹配", "必要时提出试验或 CFD 验证"),
            design_constraints=("必须同时考虑压比、效率、稳定裕度与结构约束", "不能只讨论单一级而忽略整机匹配"),
            failure_modes=("喘振", "旋转失速", "级间失配", "叶尖间隙敏感"),
            retrieval_terms=("压气机 喘振 失速 稳定裕度 工作线 特性图",),
        ),
        "涡轮": SubsystemProfile(
            aliases=("涡轮", "叶片冷却", "导向器", "轮盘"),
            required_inputs=("涡轮前温度", "流量", "冷气量", "叶片材料", "转速"),
            operating_contexts=("区分巡航、起飞、加力和寿命消耗敏感工况",),
            analysis_dimensions=("热负荷", "冷却气分配", "气动效率", "强度/寿命", "热应力"),
            verification_plan=("核对温度场与冷却方案", "校核叶片与轮盘寿命", "提出热-结构联合验证"),
            design_constraints=("必须同时覆盖气动、传热、强度和寿命", "需要说明冷却代价对效率和流量的影响"),
            failure_modes=("过热", "冷却不足", "热疲劳", "叶片/轮盘寿命不足"),
            retrieval_terms=("涡轮 叶片 冷却 强度 寿命 热应力 导向器",),
        ),
        "主燃烧室": SubsystemProfile(
            aliases=("燃烧室", "主燃烧室", "燃烧"),
            required_inputs=("进气温压", "燃油流量", "出口温度分布要求", "排放指标"),
            operating_contexts=("区分起动、慢车、巡航、加速和高空点火工况",),
            analysis_dimensions=("燃烧稳定性", "温度均匀性", "压降", "排放", "点火与熄火边界"),
            verification_plan=("检查温度分布与压降", "核对贫富油边界", "提出台架燃烧试验建议"),
            design_constraints=("需要同时考虑稳定燃烧、压损和排放", "不能脱离喷嘴、回流区和冷却结构讨论"),
            failure_modes=("熄火", "热点", "温度分布恶化", "排放超标"),
            retrieval_terms=("燃烧室 燃烧稳定 压降 温度分布 点火 熄火 排放",),
        ),
        "加力燃烧室": SubsystemProfile(
            aliases=("加力燃烧室", "加力"),
            required_inputs=("加力燃油流量", "总压损失", "点火条件", "喷管匹配"),
            operating_contexts=("重点区分接通加力、稳态加力和退出加力工况",),
            analysis_dimensions=("点火稳定性", "温升", "压损", "喷管匹配", "振荡风险"),
            verification_plan=("核对加力接通边界", "检查压损与推力增益", "提出接通过渡试验"),
            design_constraints=("必须考虑与尾喷管和控制律的联动", "需要说明热负荷和振荡风险"),
            failure_modes=("接通失败", "燃烧不稳定", "压损过大", "热冲击"),
            retrieval_terms=("加力燃烧室 加力点火 压损 推力 喷管匹配",),
        ),
        "控制及燃油系统": SubsystemProfile(
            aliases=("控制系统", "燃油系统", "油路", "调节", "控制律"),
            required_inputs=("调节对象", "传感器信号", "执行机构特性", "燃油流量范围", "控制目标"),
            operating_contexts=("区分稳态调节、瞬态加减速、起动和保护逻辑场景",),
            analysis_dimensions=("控制律", "燃油调节", "执行机构动态", "故障监测", "稳定性与响应"),
            verification_plan=("检查控制回路稳定性", "核对油路压降与流量", "提出 HIL/台架验证建议"),
            design_constraints=("不能脱离整机控制目标和保护逻辑讨论", "需要说明传感器、作动器和油路耦合"),
            failure_modes=("调节滞后", "供油不足/过量", "传感器漂移", "控制律不稳定"),
            retrieval_terms=("控制系统 燃油系统 调节规律 稳定性 执行机构 油路",),
        ),
        "传动及润滑系统": SubsystemProfile(
            aliases=("润滑", "传动", "轴承", "齿轮箱"),
            required_inputs=("传动功率", "转速", "轴承载荷", "油温/油压", "润滑方式"),
            operating_contexts=("区分冷起动、稳态高温、高速和短时过载工况",),
            analysis_dimensions=("功率传递", "润滑供油", "散热", "轴承/齿轮寿命", "密封"),
            verification_plan=("校核油路压降与温升", "检查轴承寿命和齿轮接触应力", "提出润滑试验建议"),
            design_constraints=("必须兼顾传动效率、润滑可靠性和热管理", "需要说明失油与温升风险"),
            failure_modes=("润滑不足", "轴承过热", "齿轮磨损", "密封失效"),
            retrieval_terms=("传动 润滑 轴承 齿轮箱 油压 油温 寿命",),
        ),
        "减速器": SubsystemProfile(
            aliases=("减速器", "齿轮"),
            required_inputs=("输入输出转速", "传动比", "扭矩", "齿轮材料", "润滑条件"),
            operating_contexts=("重点考虑大扭矩和转速突变工况",),
            analysis_dimensions=("传动比", "齿轮强度", "效率", "热管理", "NVH"),
            verification_plan=("校核接触/弯曲应力", "检查润滑与温升", "提出齿轮箱试验建议"),
            design_constraints=("需要兼顾减速效率、强度和噪声振动", "不能忽略制造误差和装配误差"),
            failure_modes=("齿面磨损", "齿根疲劳", "温升过大", "振动噪声异常"),
            retrieval_terms=("减速器 齿轮 强度 传动比 NVH 润滑 温升",),
        ),
        "辅助动力装置": SubsystemProfile(
            aliases=("辅助动力装置", "起动机", "起动", "apu"),
            required_inputs=("起动功率", "供电/供气边界", "起动时间", "重量/布置约束"),
            operating_contexts=("区分地面起动、空中起动和极端环境起动工况",),
            analysis_dimensions=("起动能力", "功能集成", "可靠性", "重量与布置", "热管理"),
            verification_plan=("核对起动包线", "检查接口与功能切换逻辑", "提出地面起动试验建议"),
            design_constraints=("必须说明与主发动机接口和系统耦合", "需要考虑起动时间、资源消耗和可靠性"),
            failure_modes=("起动失败", "接口不匹配", "过热", "供能不足"),
            retrieval_terms=("辅助动力装置 起动机 启动系统 功能 接口 约束",),
        ),
        "空气系统及传热": SubsystemProfile(
            aliases=("空气系统", "传热", "冷却气", "二次流"),
            required_inputs=("抽气点参数", "冷却需求", "换热边界", "密封流量", "允许温度"),
            operating_contexts=("区分巡航、高温、高空和过渡工况下的空气系统分配",),
            analysis_dimensions=("二次流分配", "密封", "换热", "冷却能力", "系统耦合"),
            verification_plan=("核对空气分配与压降", "检查热平衡", "提出热流网络或台架验证建议"),
            design_constraints=("必须考虑抽气对主流性能的代价", "需要同时讨论传热、密封与冷却分配"),
            failure_modes=("冷却不足", "抽气过多", "压降过大", "热平衡失配"),
            retrieval_terms=("空气系统 传热 二次流 冷却气 密封 换热 压降",),
        ),
        "载荷及机匣承力件强度": SubsystemProfile(
            aliases=("机匣", "承力件", "载荷", "机匣承力件"),
            required_inputs=("载荷谱", "边界约束", "材料特性", "连接形式", "安全系数"),
            operating_contexts=("区分稳态载荷、机动载荷、热载荷和极限载荷场景",),
            analysis_dimensions=("静强度", "疲劳", "连接部位", "局部应力集中", "失稳风险"),
            verification_plan=("核对载荷路径", "校核应力/变形", "提出静力或疲劳试验建议"),
            design_constraints=("需要明确载荷工况和连接边界", "必须说明安全裕度和失效模式"),
            failure_modes=("局部屈曲", "连接开裂", "高应力集中", "疲劳寿命不足"),
            retrieval_terms=("机匣 承力件 载荷 强度 应力 失稳 疲劳",),
        ),
        "叶片轮盘及主轴强度": SubsystemProfile(
            aliases=("叶片", "轮盘", "主轴", "疲劳强度"),
            required_inputs=("转速", "离心载荷", "温度场", "材料性能", "寿命目标"),
            operating_contexts=("重点考虑高转速、高温、循环载荷和超转边界",),
            analysis_dimensions=("离心应力", "热应力", "低周/高周疲劳", "寿命", "破坏后果"),
            verification_plan=("核对应力和寿命", "检查危险截面", "提出旋转件试验或断裂评估"),
            design_constraints=("必须说明转速、温度和材料边界", "需要区分叶片、轮盘和主轴的主导失效模式"),
            failure_modes=("低周疲劳", "高周疲劳", "超转风险", "裂纹扩展"),
            retrieval_terms=("叶片 轮盘 主轴 强度 寿命 疲劳 超转",),
        ),
        "转子动力学及整机振动": SubsystemProfile(
            aliases=("转子动力学", "整机振动", "临界转速", "不平衡", "振动"),
            required_inputs=("转子构型", "支承刚度阻尼", "质量不平衡", "转速范围", "振动限值"),
            operating_contexts=("区分起转、穿越临界、稳态高转速和故障诱发振动场景",),
            analysis_dimensions=("临界转速", "模态", "不平衡响应", "支承耦合", "整机振动传递"),
            verification_plan=("校核 Campbell 图与响应曲线", "检查临界转速分离裕度", "提出动平衡或振动试验建议"),
            design_constraints=("必须说明支承边界和阻尼假设", "不能只给模态结果而不说明转速包线"),
            failure_modes=("临界转速重合", "不平衡放大", "支承失稳", "整机振动超限"),
            retrieval_terms=("转子动力学 整机振动 临界转速 不平衡 Campbell 响应",),
        ),
        "结构强度": SubsystemProfile(
            aliases=("强度", "寿命", "疲劳", "振动", "载荷", "机匣", "轮盘"),
            required_inputs=("载荷边界", "材料特性", "几何尺寸", "寿命目标", "安全系数"),
            operating_contexts=("区分静强度、疲劳强度、热强度和振动环境",),
            analysis_dimensions=("应力", "变形", "疲劳", "寿命", "安全裕度"),
            verification_plan=("核对应力与寿命", "检查危险部位", "提出试验件或台架验证建议"),
            design_constraints=("需要给出清晰载荷边界和材料边界", "必须区分准则和适用范围"),
            failure_modes=("屈服", "疲劳开裂", "热失效", "振动导致损伤"),
            retrieval_terms=("结构强度 寿命 疲劳 应力 载荷 安全裕度",),
        ),
        "进排气装置": SubsystemProfile(
            aliases=("进气道", "喷管", "排气", "进排气"),
            required_inputs=("进气畸变", "压力恢复", "喷管面积", "流量需求", "红外/噪声约束"),
            operating_contexts=("区分不同飞行状态、马赫数和机体安装影响",),
            analysis_dimensions=("压力恢复", "流动均匀性", "喷管匹配", "推力损失", "热/噪声特性"),
            verification_plan=("核对进气畸变指标", "检查喷管匹配和面积调节", "提出风洞或台架验证建议"),
            design_constraints=("必须说明与整机匹配和飞行包线", "需要兼顾性能、热特征和安装约束"),
            failure_modes=("流动分离", "压损过大", "喷管失配", "热特征恶化"),
            retrieval_terms=("进气道 喷管 排气 压力恢复 畸变 推力匹配",),
        ),
        GENERIC_SUBSYSTEM: SubsystemProfile(
            aliases=("总体", "匹配", "循环", "性能"),
            required_inputs=("任务需求", "推力/功率指标", "油耗目标", "尺寸重量约束"),
            operating_contexts=("明确设计点与主要任务工况",),
            analysis_dimensions=("循环参数", "总体匹配", "性能边界", "重量与布置"),
            verification_plan=("核对总体性能指标", "检查关键子系统匹配", "提出后续细化分析路径"),
            design_constraints=("需要在总体指标与子系统边界之间做一致性说明", "不能脱离任务需求和安装约束"),
            failure_modes=("匹配失衡", "指标冲突", "边界条件遗漏"),
            retrieval_terms=("总体设计 循环 匹配 性能 指标 约束",),
        ),
    },
    intents={
        "故障诊断": IntentProfile(
            aliases=("故障", "异常", "失效", "原因", "怎么办", "排查", "诊断"),
            objectives=("明确故障现象与边界", "建立可能机理链路", "给出可执行排查与验证步骤"),
            output_contract=(
                "先定义故障现象和影响范围，再列可能机理，再给排查步骤和处置建议",
                "需要区分根因、诱因、伴生现象和观察结果",
            ),
            answer_outline=(
                "任务重述与故障边界",
                "最可能故障机理",
                "分层排查路径",
                "关键监测参数与判据",
                "验证/复测建议",
                "风险与停放条件",
                "参考证据",
            ),
            analysis_focus=("故障链路", "可观测征兆", "分层排查", "复测闭环"),
        ),
        "设计分析": IntentProfile(
            aliases=("设计", "方案", "选型", "约束", "流程", "考虑", "怎么分析"),
            objectives=("澄清设计目标和对象边界", "梳理关键约束、参数和耦合关系", "给出系统化设计或分析路径"),
            output_contract=(
                "先说明任务边界和设计目标，再给关键参数、约束和设计路径",
                "不能只列概念，要体现工程上的输入、步骤、验证和权衡",
            ),
            answer_outline=(
                "任务重述",
                "关键设计目标",
                "关键参数与约束",
                "系统化分析/设计路径",
                "验证方案",
                "风险与待确认项",
                "参考证据",
            ),
            analysis_focus=("目标定义", "约束梳理", "路径分解", "多目标权衡"),
        ),
        "性能优化": IntentProfile(
            aliases=("优化", "提升", "改进", "降低", "增大"),
            objectives=("识别性能瓶颈", "提出可调整的关键杠杆", "说明收益、代价和风险"),
            output_contract=(
                "先识别瓶颈，再给优化杠杆，最后说明收益、代价和副作用",
                "优化建议必须绑定目标指标和验证方式",
            ),
            answer_outline=(
                "任务重述与基线状态",
                "性能瓶颈定位",
                "优化杠杆与影响路径",
                "关键参数与公式",
                "验证与试验建议",
                "风险与权衡",
                "参考证据",
            ),
            analysis_focus=("瓶颈定位", "杠杆参数", "收益代价", "验证闭环"),
        ),
        "计算校核": IntentProfile(
            aliases=("计算", "校核", "公式", "怎么求", "估算"),
            objectives=("定义输入参数和边界", "给出可用计算关系或近似方法", "说明校核结论与适用范围"),
            output_contract=(
                "涉及公式时必须说明变量意义、单位和适用条件",
                "如果资料不足以支撑具体数值，只能给计算框架，不得虚构系数和结果",
            ),
            answer_outline=(
                "任务重述与适用范围",
                "已知量、未知量和边界条件",
                "关键公式与变量说明",
                "计算步骤/校核逻辑",
                "结果判据",
                "误差来源与待确认项",
                "参考证据",
            ),
            analysis_focus=("输入定义", "公式适用性", "计算步骤", "判据和误差"),
        ),
        "原理解释": IntentProfile(
            aliases=("原理", "机制", "为什么", "解释", "是什么"),
            objectives=("解释核心机理", "关联结构/参数/工况", "说明工程意义"),
            output_contract=(
                "先解释机理，再说明影响因素和工程后果",
                "需要把抽象原理落到具体部件、参数和工况上",
            ),
            answer_outline=(
                "任务重述",
                "核心机理",
                "关键影响因素",
                "典型参数/公式",
                "工程意义",
                "适用边界",
                "参考证据",
            ),
            analysis_focus=("机理", "影响因素", "工程意义", "适用边界"),
        ),
        "标准流程": IntentProfile(
            aliases=("步骤", "流程", "规范", "标准", "怎么做"),
            objectives=("整理标准步骤", "说明输入输出", "补充验证与风险控制点"),
            output_contract=(
                "按步骤输出，每一步给出输入、输出和检查点",
                "需要标出关键风险、返工点和验收条件",
            ),
            answer_outline=(
                "任务重述",
                "前置输入与条件",
                "标准流程步骤",
                "关键参数/检查点",
                "验证与验收",
                "风险与返工点",
                "参考证据",
            ),
            analysis_focus=("流程分解", "输入输出", "检查点", "验收条件"),
        ),
    },
    lifecycle_phases={
        "方案阶段": ("方案", "总体", "初步设计"),
        "详细设计阶段": ("详细设计", "详细", "结构设计"),
        "试验验证阶段": ("试验", "测试", "验证"),
        "使用维护阶段": ("维护", "维修", "使用", "在役"),
    },
)

GENERIC_OUTPUT_RULES = (
    "关键结论优先绑定资料来源和页码；没有直接证据时显式标注为“工程推断”",
    "涉及公式时优先使用 plain-text 工程记法，例如 `pi_c = Pt3 / Pt2`，并说明变量意义和单位",
    "需要同时给出工程步骤、关键参数、验证方法和风险边界，避免泛泛描述",
)

COMMON_REQUIRED_INPUTS = (
    "发动机型号/推力等级/转子构型",
    "任务场景或使用场景",
    "关注工况或转速/温度/流量边界",
    "期望输出深度：概念分析、初步计算还是试验/排故建议",
)

COMMON_OPERATING_CONTEXTS = (
    "明确问题对应的任务场景和使用边界",
    "区分设计点与非设计点，避免只在单一工况下下结论",
)

COMMON_ANALYSIS_DIMENSIONS = (
    "设计目标与适用边界",
    "关键参数和耦合关系",
    "验证路径与风险闭环",
)

COMMON_VERIFICATION_PLAN = (
    "优先核对手册定义、边界条件和页码证据",
    "必要时说明需要补做的试验、仿真或台架验证",
)


class QuestionExpander:
    def expand(self, user_input: str) -> NormalizedQuestion:
        question = normalize_whitespace(user_input)
        engine_type = self._first_match(question, LEXICON.engine_types, default=GENERIC_ENGINE)
        subsystems = self._collect_subsystems(question) or [GENERIC_SUBSYSTEM]
        intent = self._first_match(question, {name: profile.aliases for name, profile in LEXICON.intents.items()}, default="设计分析")
        lifecycle_phase = self._first_match(question, LEXICON.lifecycle_phases, default=GENERIC_PHASE)
        subsystem_profiles = [LEXICON.subsystems[name] for name in subsystems]
        intent_profile = LEXICON.intents[intent]

        objectives = self._dedupe((*intent_profile.objectives, *self._subsystem_objectives(subsystems)))
        operating_contexts = self._build_operating_contexts(intent, subsystem_profiles)
        required_inputs = self._build_required_inputs(question, intent, subsystem_profiles)
        analysis_dimensions = self._build_analysis_dimensions(intent_profile, subsystem_profiles)
        verification_plan = self._build_verification_plan(intent, subsystem_profiles)
        missing_information = self._build_missing_information(question, engine_type, intent, lifecycle_phase, subsystems)
        follow_up_questions = self._build_follow_up_questions(intent, subsystems, missing_information)
        constraints = self._build_constraints(intent, subsystem_profiles)
        answer_outline = list(intent_profile.answer_outline)
        output_contract = self._build_output_contract(intent_profile)
        assumptions = self._build_assumptions(engine_type, subsystems, lifecycle_phase, missing_information)
        key_terms = self._build_key_terms(question, engine_type, intent, subsystems, subsystem_profiles)
        retrieval_queries = self._build_retrieval_queries(question, engine_type, intent, lifecycle_phase, subsystems, subsystem_profiles)
        completed_question = self._build_completed_question(
            question=question,
            engine_type=engine_type,
            subsystems=subsystems,
            intent=intent,
            lifecycle_phase=lifecycle_phase,
            objectives=objectives,
            operating_contexts=operating_contexts,
            required_inputs=required_inputs,
            analysis_dimensions=analysis_dimensions,
            verification_plan=verification_plan,
            missing_information=missing_information,
            answer_outline=answer_outline,
        )

        return NormalizedQuestion(
            original_input=question,
            completed_question=completed_question,
            intent=intent,
            engine_type=engine_type,
            subsystems=subsystems,
            lifecycle_phase=lifecycle_phase,
            objectives=objectives,
            constraints=constraints,
            key_terms=key_terms,
            retrieval_queries=retrieval_queries,
            output_contract=output_contract,
            assumptions=assumptions,
            operating_contexts=operating_contexts,
            required_inputs=required_inputs,
            analysis_dimensions=analysis_dimensions,
            verification_plan=verification_plan,
            missing_information=missing_information,
            follow_up_questions=follow_up_questions,
            answer_outline=answer_outline,
        )

    def _first_match(self, text: str, mapping: dict[str, tuple[str, ...]], default: str) -> str:
        lowered = text.lower()
        for label, keywords in mapping.items():
            if any(keyword.lower() in lowered for keyword in keywords):
                return label
        return default

    def _collect_subsystems(self, text: str) -> list[str]:
        lowered = text.lower()
        matches = [
            label
            for label, profile in LEXICON.subsystems.items()
            if any(keyword.lower() in lowered for keyword in profile.aliases)
        ]
        return self._dedupe(matches)

    def _subsystem_objectives(self, subsystems: list[str]) -> list[str]:
        objectives: list[str] = []
        for subsystem in subsystems[:2]:
            objectives.append(f"聚焦{subsystem}的关键机理、参数边界和工程约束")
        return objectives

    def _build_operating_contexts(self, intent: str, subsystem_profiles: list[SubsystemProfile]) -> list[str]:
        contexts = [*COMMON_OPERATING_CONTEXTS]
        for profile in subsystem_profiles:
            contexts.extend(profile.operating_contexts)
        if intent == "故障诊断":
            contexts.append("明确故障出现时的工况、转速段、持续时间和伴随征兆")
        if intent == "计算校核":
            contexts.append("明确公式适用范围、边界假设和输入数据来源")
        return self._dedupe(contexts)

    def _build_required_inputs(self, question: str, intent: str, subsystem_profiles: list[SubsystemProfile]) -> list[str]:
        required_inputs = list(COMMON_REQUIRED_INPUTS)
        for profile in subsystem_profiles:
            required_inputs.extend(profile.required_inputs)
        if intent == "故障诊断":
            required_inputs.extend(("故障现象、报码或趋势数据", "发生频次、复现条件和维护历史"))
        elif intent == "计算校核":
            required_inputs.extend(("已知量/未知量定义", "单位系统", "判据或允许值"))
        elif intent == "性能优化":
            required_inputs.extend(("优化前基线状态", "目标指标", "允许调整的设计变量"))
        if any(char.isdigit() for char in question):
            required_inputs.append("题目中已给出的数值应优先作为边界条件使用")
        return self._dedupe(required_inputs)

    def _build_analysis_dimensions(
        self,
        intent_profile: IntentProfile,
        subsystem_profiles: list[SubsystemProfile],
    ) -> list[str]:
        dimensions = list(intent_profile.analysis_focus)
        for profile in subsystem_profiles:
            dimensions.extend(profile.analysis_dimensions)
        return self._dedupe(dimensions)

    def _build_verification_plan(self, intent: str, subsystem_profiles: list[SubsystemProfile]) -> list[str]:
        plans = list(COMMON_VERIFICATION_PLAN)
        for profile in subsystem_profiles:
            plans.extend(profile.verification_plan)
        if intent == "故障诊断":
            plans.append("建议按‘现象确认 -> 参数复核 -> 部件隔离 -> 复测闭环’组织验证")
        if intent == "计算校核":
            plans.append("建议给出计算结果判据，并说明是否需要试验或高保真仿真复核")
        return self._dedupe(plans)

    def _build_missing_information(
        self,
        question: str,
        engine_type: str,
        intent: str,
        lifecycle_phase: str,
        subsystems: list[str],
    ) -> list[str]:
        missing = []
        lowered = question.lower()
        if engine_type == GENERIC_ENGINE:
            missing.append("未说明发动机型号、推力等级或总体构型")
        if lifecycle_phase == GENERIC_PHASE and not any(keyword in lowered for values in LEXICON.lifecycle_phases.values() for keyword in values):
            missing.append("未明确当前处于方案、详细设计、试验验证还是在役维护阶段")
        if not any(token in lowered for token in ("起飞", "巡航", "慢车", "加速", "减速", "设计点", "非设计点", "高空", "高温")):
            missing.append("未说明关注的工况、转速段或环境边界")
        if not any(char.isdigit() for char in question):
            missing.append("未给出关键数值边界、允许值或目标指标")
        if intent == "故障诊断" and not any(token in lowered for token in ("报码", "振动", "温度", "压力", "油耗", "声音", "趋势", "现象")):
            missing.append("未描述可观测故障现象、报码、趋势数据或伴随症状")
        if intent == "计算校核" and not any(token in lowered for token in ("效率", "压比", "流量", "温度", "应力", "转速", "寿命", "裕度")):
            missing.append("未说明需要计算或校核的核心物理量")
        if len(subsystems) == 1 and subsystems[0] == GENERIC_SUBSYSTEM:
            missing.append("未明确具体子系统，当前只能按总体设计视角组织回答")
        return self._dedupe(missing)

    def _build_follow_up_questions(self, intent: str, subsystems: list[str], missing_information: list[str]) -> list[str]:
        subsystem = subsystems[0]
        follow_ups = []
        if "发动机型号" in " ".join(missing_information):
            follow_ups.append("这项问题对应哪一型发动机或大致推力/功率等级？")
        if "工况" in " ".join(missing_information):
            follow_ups.append("请补充设计点、非设计点或具体飞行/地面工况。")
        if "数值边界" in " ".join(missing_information):
            follow_ups.append("是否已有目标压比、效率、温度、流量、振动或寿命等指标？")
        if intent == "故障诊断":
            follow_ups.append("目前能观测到哪些现象，例如温度、压力、振动、油耗或报码异常？")
            follow_ups.append("故障在什么工况下出现，能否稳定复现？")
        elif intent == "计算校核":
            follow_ups.append("你希望得到概念级估算、校核框架，还是带示例的具体计算步骤？")
        elif intent == "设计分析":
            follow_ups.append(f"当前更关注{subsystem}的方案选型、参数匹配，还是验证路径？")
        return self._dedupe(follow_ups)

    def _build_constraints(self, intent: str, subsystem_profiles: list[SubsystemProfile]) -> list[str]:
        constraints = [
            "必须优先引用本地手册与检索到的资料，不得把常识伪装成手册结论",
            "回答不能脱离实际工程场景，必须说明边界、输入和验证方式",
        ]
        for profile in subsystem_profiles[:2]:
            constraints.extend(profile.design_constraints)
        if intent == "故障诊断":
            constraints.append("需要把现象、机理、验证、处置建议分开陈述")
        if intent == "计算校核":
            constraints.append("需要显式说明公式、判据和近似假设的适用范围")
        return self._dedupe(constraints)

    def _build_output_contract(self, intent_profile: IntentProfile) -> list[str]:
        return self._dedupe((*GENERIC_OUTPUT_RULES, *intent_profile.output_contract))

    def _build_assumptions(
        self,
        engine_type: str,
        subsystems: list[str],
        lifecycle_phase: str,
        missing_information: list[str],
    ) -> list[str]:
        assumptions = [
            f"若用户未明确型号，则默认对象为常见{engine_type}场景",
            f"若未说明阶段，则按{lifecycle_phase}所需的工程输出深度组织答案",
            f"若缺少工况边界，则优先采用{subsystems[0]}常见设计点与典型约束进行保守分析",
        ]
        if missing_information:
            assumptions.append("对缺失输入只允许做保守假设，并在答案中显式列出待确认项")
        return assumptions

    def _build_key_terms(
        self,
        question: str,
        engine_type: str,
        intent: str,
        subsystems: list[str],
        subsystem_profiles: list[SubsystemProfile],
    ) -> list[str]:
        terms = [question, engine_type, intent, *subsystems]
        for profile in subsystem_profiles:
            terms.extend(profile.retrieval_terms[:4])
            terms.extend(profile.failure_modes[:3])
        token_candidates = [token for token in tokenize(question) if len(token) >= 2]
        terms.extend(token_candidates[:12])
        return self._dedupe(terms)

    def _build_retrieval_queries(
        self,
        question: str,
        engine_type: str,
        intent: str,
        lifecycle_phase: str,
        subsystems: list[str],
        subsystem_profiles: list[SubsystemProfile],
    ) -> list[str]:
        primary_subsystem = subsystems[0]
        queries = [
            question,
            f"{engine_type} {primary_subsystem} {intent}",
            f"{primary_subsystem} {lifecycle_phase} 关键参数 设计约束 验证方法",
        ]
        for profile in subsystem_profiles[:2]:
            retrieval_phrase = " ".join(profile.retrieval_terms[:6])
            queries.append(f"{primary_subsystem} {retrieval_phrase}")
        if intent == "故障诊断":
            failure_terms = " ".join(subsystem_profiles[0].failure_modes[:4])
            queries.append(f"{primary_subsystem} 故障 诊断 排查 {failure_terms}")
        if intent == "计算校核":
            queries.append(f"{primary_subsystem} 公式 计算 校核 参数 适用条件")
        if intent == "性能优化":
            queries.append(f"{primary_subsystem} 性能 优化 瓶颈 参数 权衡")
        return self._dedupe(queries)

    def _build_completed_question(
        self,
        *,
        question: str,
        engine_type: str,
        subsystems: list[str],
        intent: str,
        lifecycle_phase: str,
        objectives: list[str],
        operating_contexts: list[str],
        required_inputs: list[str],
        analysis_dimensions: list[str],
        verification_plan: list[str],
        missing_information: list[str],
        answer_outline: list[str],
    ) -> str:
        subsystem_scope = "、".join(subsystems)
        lines = [
            f"请把用户问题“{question}”重构为一项航空发动机工程任务，并基于检索到的资料完成{intent}。",
            "",
            "任务画像：",
            f"- 对象：{engine_type}",
            f"- 子系统范围：{subsystem_scope}",
            f"- 生命周期阶段：{lifecycle_phase}",
            "",
            "回答目标：",
            *[f"- {item}" for item in objectives],
            "",
            "工况与场景边界：",
            *[f"- {item}" for item in operating_contexts[:6]],
            "",
            "需要优先补齐或确认的输入：",
            *[f"- {item}" for item in required_inputs[:8]],
            "",
            "分析时必须覆盖的维度：",
            *[f"- {item}" for item in analysis_dimensions[:8]],
            "",
            "建议的验证/闭环方式：",
            *[f"- {item}" for item in verification_plan[:6]],
        ]
        if missing_information:
            lines.extend(
                [
                    "",
                    "当前缺失但需要显式说明的信息：",
                    *[f"- {item}" for item in missing_information],
                ]
            )
        lines.extend(
            [
                "",
                "推荐输出结构：",
                *[f"{index + 1}. {item}" for index, item in enumerate(answer_outline)],
                "",
                "公式表达要求：",
                "- 优先使用 plain-text 工程记法，例如 `pi_c = Pt3 / Pt2`。",
                "- 每个变量首次出现时说明物理意义、单位和适用边界。",
                "- 若只能给近似关系或经验式，必须说明适用条件和误差风险。",
            ]
        )
        return "\n".join(lines)

    def _dedupe(self, items: tuple[str, ...] | list[str]) -> list[str]:
        results: list[str] = []
        seen: set[str] = set()
        for item in items:
            normalized = normalize_whitespace(item)
            if not normalized or normalized in seen:
                continue
            seen.add(normalized)
            results.append(normalized)
        return results
