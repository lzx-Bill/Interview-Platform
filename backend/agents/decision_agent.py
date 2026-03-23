"""Phase 6: 招聘决策 Agent — 生成最终决策包"""

import json

from backend.agents.base import create_agent
from backend.models.schemas import (
    InterviewCase, DecisionPacket, Recommendation, ApprovalStatus,
)

DECISION_PROMPT = """你是招聘部门的最终决策助手。

你的职责：
1. 综合 Manager 的评审结论
2. 生成给候选人的通知文本
3. 注意：你只生成建议，最终决定需要人工审批

请以 JSON 格式返回：
{
    "system_recommendation": "recommend" 或 "hold" 或 "reject",
    "candidate_notice": "给候选人的通知文本（根据建议结果措辞）"
}

如果建议 recommend：通知候选人通过面试，等待最终确认
如果建议 hold：通知候选人正在评审中
如果建议 reject：通知候选人遗憾未通过
"""


async def run_decision(case: InterviewCase) -> DecisionPacket:
    """生成最终决策包"""
    agent = create_agent("RecruitingDecisionAgent", DECISION_PROMPT)

    manager_info = ""
    if case.manager_summary:
        ms = case.manager_summary
        manager_info = f"""
## Manager 评审结论
- 总体推荐：{ms.overall_recommendation.value}
- 核心优势：{', '.join(ms.key_strengths)}
- 核心风险：{', '.join(ms.key_risks)}
- 综合评语：{ms.panel_summary}
"""

    panel_info = ""
    if case.panel_summaries:
        parts = []
        for ps in case.panel_summaries:
            parts.append(f"- {ps.role}: 评分 {ps.score}, 建议 {ps.recommendation.value}")
        panel_info = "\n".join(parts)

    message = f"""请生成最终决策包：

## 候选人信息
- 姓名：{case.candidate.candidate_name}
- 职位：{case.job_description.title}

## 面试官评分
{panel_info}

{manager_info}

请以 JSON 格式返回决策包。"""

    from autogen_agentchat.messages import TextMessage
    from autogen_core import CancellationToken

    response = await agent.on_messages(
        [TextMessage(content=message, source="user")],
        cancellation_token=CancellationToken(),
    )

    content = response.chat_message.content
    try:
        if "```json" in content:
            json_str = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            json_str = content.split("```")[1].split("```")[0].strip()
        else:
            json_str = content.strip()
        data = json.loads(json_str)
    except (json.JSONDecodeError, IndexError):
        data = {
            "system_recommendation": "hold",
            "candidate_notice": "你的面试正在评审中，请耐心等待。",
        }

    return DecisionPacket(
        system_recommendation=Recommendation(data.get("system_recommendation", "hold")),
        human_approval_status=ApprovalStatus.PENDING,
        candidate_notice=data.get("candidate_notice", ""),
    )
