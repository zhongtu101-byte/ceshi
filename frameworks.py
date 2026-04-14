from __future__ import annotations

QCC_STEPS = [
    {
        "key": "qcc_1_theme",
        "title": "QCC步骤1：课题选择",
        "fields": [
            {"name": "problem_background", "label": "问题背景", "placeholder": "现状痛点、客户抱怨、异常趋势", "tip": "请说明为什么要做这个课题。"},
            {"name": "selection_reason", "label": "选题理由", "placeholder": "与公司方针/部门KPI关系", "tip": "请写清楚课题与经营目标的关系。"},
            {"name": "scope", "label": "课题范围", "placeholder": "产线、工序、产品、时间范围", "tip": "请明确边界，避免课题过大。"},
        ],
    },
    {
        "key": "qcc_2_plan",
        "title": "QCC步骤2：活动计划",
        "fields": [
            {"name": "team_members", "label": "成员与分工", "placeholder": "组长/骨干/职责分配", "tip": "明确每位成员职责。"},
            {"name": "schedule", "label": "时间计划", "placeholder": "关键里程碑和周计划", "tip": "建议至少包含周次和交付物。"},
            {"name": "resources", "label": "资源需求", "placeholder": "人机料法环测资源", "tip": "写明需协调的资源与支持部门。"},
        ],
    },
    {
        "key": "qcc_3_current",
        "title": "QCC步骤3：现状把握",
        "fields": [
            {"name": "current_data", "label": "现状数据", "placeholder": "缺陷率、周期、成本等当前水平", "tip": "建议引用指标体系中的数据。"},
            {"name": "stratification", "label": "分层分析", "placeholder": "按班次/设备/物料/人员分层", "tip": "至少输出1个关键分层维度。"},
            {"name": "loss_quantification", "label": "损失量化", "placeholder": "质量损失、返工成本、交期影响", "tip": "尽量折算成金额或工时。"},
        ],
    },
    {
        "key": "qcc_4_goal",
        "title": "QCC步骤4：目标设定",
        "fields": [
            {"name": "target_statement", "label": "目标陈述", "placeholder": "例如：不良率由2.1%降至1.2%", "tip": "目标应量化且有截止日期。"},
            {"name": "target_basis", "label": "目标依据", "placeholder": "历史最佳、行业标杆、能力分析", "tip": "说明目标为什么合理可达。"},
            {"name": "benefit_estimation", "label": "预期收益", "placeholder": "节约成本、提升产能、客诉降低", "tip": "建议给出测算逻辑。"},
        ],
    },
    {
        "key": "qcc_5_cause",
        "title": "QCC步骤5：原因分析",
        "fields": [
            {"name": "phenomenon", "label": "主要问题现象", "placeholder": "Top缺陷或关键异常", "tip": "建议用Pareto选出关键问题。"},
            {"name": "possible_causes", "label": "末端原因", "placeholder": "人机料法环测的潜在原因", "tip": "建议配合鱼骨图/5Why。"},
            {"name": "root_cause", "label": "真因验证", "placeholder": "数据验证后的真因", "tip": "需要写明验证方法与证据。"},
        ],
    },
    {
        "key": "qcc_6_countermeasure",
        "title": "QCC步骤6：对策拟定",
        "fields": [
            {"name": "countermeasure_list", "label": "对策清单", "placeholder": "真因对应的具体行动", "tip": "一条真因至少一条对策。"},
            {"name": "owner_due", "label": "责任人与期限", "placeholder": "责任人、完成日期、检查点", "tip": "请做到可追踪。"},
            {"name": "risk_plan", "label": "风险与预案", "placeholder": "实施风险、应急方案", "tip": "预先识别实施风险。"},
        ],
    },
    {
        "key": "qcc_7_implement",
        "title": "QCC步骤7：对策实施",
        "fields": [
            {"name": "implementation_record", "label": "实施记录", "placeholder": "实施时间、动作、参与人", "tip": "可按周更新。"},
            {"name": "deviation", "label": "偏差与纠正", "placeholder": "未按计划执行的点与纠正动作", "tip": "说明原因并给出补救措施。"},
            {"name": "evidence", "label": "证据附件说明", "placeholder": "照片、SOP、点检表、培训记录", "tip": "写明附件名称与版本。"},
        ],
    },
    {
        "key": "qcc_8_effect",
        "title": "QCC步骤8：效果确认",
        "fields": [
            {"name": "before_after", "label": "前后对比", "placeholder": "改善前后指标对比数据", "tip": "至少覆盖核心指标。"},
            {"name": "goal_achievement", "label": "达成评价", "placeholder": "是否达成目标及差距分析", "tip": "说明达成率与未达成原因。"},
            {"name": "economic_benefit", "label": "经济效益", "placeholder": "年化收益、成本降低", "tip": "请注明测算周期。"},
        ],
    },
    {
        "key": "qcc_9_standardize",
        "title": "QCC步骤9：标准化",
        "fields": [
            {"name": "std_docs", "label": "标准文件更新", "placeholder": "SOP、检验标准、点检标准", "tip": "写明文件编号与版本。"},
            {"name": "training", "label": "培训与宣导", "placeholder": "培训对象、频次、考核结果", "tip": "确保标准被执行。"},
            {"name": "control_plan", "label": "控制计划", "placeholder": "控制点、频次、责任人", "tip": "防止反弹。"},
        ],
    },
    {
        "key": "qcc_10_next",
        "title": "QCC步骤10：总结与下一步",
        "fields": [
            {"name": "lessons_learned", "label": "经验总结", "placeholder": "成功经验与不足反思", "tip": "沉淀可复用方法。"},
            {"name": "horizontal_deploy", "label": "横展计划", "placeholder": "其他线体/产品复制方案", "tip": "写明复制条件与节奏。"},
            {"name": "next_theme", "label": "下期课题", "placeholder": "下一轮改善方向", "tip": "保持持续改善闭环。"},
        ],
    },
]

SIX_SIGMA_STEPS = [
    {
        "key": "dmaic_define",
        "title": "六西格玛D：Define",
        "fields": [
            {"name": "voc_ctq", "label": "VOC/CTQ定义", "placeholder": "客户需求与关键质量特性", "tip": "明确客户声音如何转成CTQ。"},
            {"name": "project_charter", "label": "项目章程", "placeholder": "问题陈述、范围、目标、团队", "tip": "建议与Sponsor确认。"},
            {"name": "sipoc", "label": "SIPOC", "placeholder": "供应商/输入/过程/输出/客户", "tip": "用于界定流程边界。"},
        ],
    },
    {
        "key": "dmaic_measure",
        "title": "六西格玛M：Measure",
        "fields": [
            {"name": "measurement_plan", "label": "测量计划", "placeholder": "数据源、样本量、频次", "tip": "确保数据可追溯。"},
            {"name": "msa", "label": "测量系统分析(MSA)", "placeholder": "GRR、偏倚、线性稳定性", "tip": "先确认测量系统可靠。"},
            {"name": "baseline_sigma", "label": "基线能力", "placeholder": "DPMO、Sigma水平、过程能力", "tip": "输出基线并作为后续对比基准。"},
        ],
    },
    {
        "key": "dmaic_analyze",
        "title": "六西格玛A：Analyze",
        "fields": [
            {"name": "hypothesis", "label": "假设与验证", "placeholder": "显著因子与统计检验结果", "tip": "写明p值或置信区间。"},
            {"name": "root_cause", "label": "根因结论", "placeholder": "关键少数根因", "tip": "需数据支撑，不仅是头脑风暴。"},
            {"name": "cause_impact", "label": "影响量化", "placeholder": "每个根因对CTQ影响程度", "tip": "用于优先级排序。"},
        ],
    },
    {
        "key": "dmaic_improve",
        "title": "六西格玛I：Improve",
        "fields": [
            {"name": "solution_design", "label": "方案设计", "placeholder": "DOE、优化方案、参数窗口", "tip": "建议含试验设计与结果。"},
            {"name": "pilot", "label": "试点结果", "placeholder": "试点范围、前后对比、风险", "tip": "先小范围验证再推广。"},
            {"name": "financial", "label": "财务收益", "placeholder": "节省金额、回收周期", "tip": "尽量由财务口径确认。"},
        ],
    },
    {
        "key": "dmaic_control",
        "title": "六西格玛C：Control",
        "fields": [
            {"name": "control_chart", "label": "控制方法", "placeholder": "控制图、反应计划", "tip": "定义异常触发阈值。"},
            {"name": "handover", "label": "移交与固化", "placeholder": "责任部门、SOP更新、培训", "tip": "确保项目结束后可持续。"},
            {"name": "replication", "label": "复制推广", "placeholder": "推广范围与时间计划", "tip": "形成可复制模板。"},
        ],
    },
]


def get_step_framework(project_type: str) -> list[dict]:
    if project_type == "QCC":
        return QCC_STEPS
    return SIX_SIGMA_STEPS
