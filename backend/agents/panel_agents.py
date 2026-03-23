"""Phase 5: 面试官讨论 — Group Chat（固定顺序：Tech → Biz → HR → Manager，单轮）"""

import json

from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.teams import RoundRobinGroupChat
from autogen_agentchat.conditions import MaxMessageTermination

from backend.agents.base import get_model_client
from backend.models.schemas import (
    InterviewCase, PanelSummary, ManagerSummary, Recommendation,
)


def _build_round_summaries_text(case: InterviewCase) -> str:
    parts = []
    for rs in case.round_summaries:
        parts.append(f"### {rs.role.upper()} 面试轮次\n- 总结：{rs.round_summary}\n- 发现：{', '.join(rs.round_findings)}\n- 评分：{rs.score}")
    return "\n\n".join(parts) if parts else "暂无面试记录"


def _build_qa_log_text(case: InterviewCase) -> str:
    if not case.candidate_qa_log:
        return "暂无 QA 记录"
    parts = []
    for qa in case.candidate_qa_log:
        parts.append(f"Q: {qa.candidate_question}\nA: {qa.answer}")
    return "\n\n".join(parts)


PANEL_PROMPT_TEMPLATE = """你是{role_desc}面试官，正在参加面试后的内部讨论会。

## 面试背景
- 候选人：{candidate_name}
- 职位：{position_title}

## 各轮面试记录摘要
{round_summaries}

## 候选人 QA 记录
{qa_log}

请在讨论中：
1. 总结你在面试中的观察
2. 指出候选人的优势和不足
3. 给出你的评分（0-10）和建议（recommend/hold/reject）

以 JSON 格式发言：
{{
    "summary": "你的观察总结",
    "strengths": ["优势1", "优势2"],
    "concerns": ["不足1"],
    "score": 7.5,
    "recommendation": "recommend"
}}
"""

MANAGER_PROMPT = """你是面试评审 Manager。

## 面试背景
- 候选人：{candidate_name}
- 职位：{position_title}

## 各轮面试记录摘要
{round_summaries}

## 候选人 QA 记录
{qa_log}

你的职责：
1. 听取每位面试官的发言后做最终总结
2. 综合所有面试官的意见
3. 给出最终的招聘建议

请以 JSON 格式总结：
{{
    "overall_recommendation": "recommend" 或 "hold" 或 "reject",
    "key_strengths": ["核心优势1"],
    "key_risks": ["核心风险1"],
    "panel_summary": "综合评审总结",
    "follow_up_actions": ["后续行动1"]
}}

注意：你的建议是系统推荐，最终录用决定将由招聘部门人工审批。
"""


async def run_panel_discussion(case: InterviewCase) -> tuple[list[PanelSummary], ManagerSummary]:
    """执行面试官 Group Chat 讨论（固定顺序单轮）"""
    round_summaries_text = _build_round_summaries_text(case)
    qa_log_text = _build_qa_log_text(case)

    model_client = get_model_client()

    # 创建面试官 agents
    role_configs = [
        ("TechPanelAgent", "技术"),
        ("BizPanelAgent", "业务"),
        ("HRPanelAgent", "HR"),
    ]

    panel_agents = []
    for agent_name, role_desc in role_configs:
        agent = AssistantAgent(
            name=agent_name,
            model_client=model_client,
            system_message=PANEL_PROMPT_TEMPLATE.format(
                role_desc=role_desc,
                candidate_name=case.candidate.candidate_name,
                position_title=case.job_description.title,
                round_summaries=round_summaries_text,
                qa_log=qa_log_text,
            ),
        )
        panel_agents.append(agent)

    # 创建 Manager agent
    manager = AssistantAgent(
        name="ManagerAgent",
        model_client=model_client,
        system_message=MANAGER_PROMPT.format(
            candidate_name=case.candidate.candidate_name,
            position_title=case.job_description.title,
            round_summaries=round_summaries_text,
            qa_log=qa_log_text,
        ),
    )
    panel_agents.append(manager)

    # Group Chat: 固定顺序 Tech → Biz → HR → Manager，单轮
    # max_messages 需包含 task 消息 + 4 位 agent 的发言 = 5
    termination = MaxMessageTermination(max_messages=5)
    group_chat = RoundRobinGroupChat(
        participants=panel_agents,
        termination_condition=termination,
    )

    # 运行讨论
    result = await group_chat.run(
        task="请各位面试官依次发表对候选人的评价，最后由 Manager 总结。",
    )

    # 解析结果
    panel_summaries = []
    manager_summary = None

    role_map = {
        "TechPanelAgent": "tech",
        "BizPanelAgent": "biz",
        "HRPanelAgent": "hr",
    }

    for msg in result.messages:
        source = msg.source
        content = msg.content if hasattr(msg, "content") else str(msg)

        # 尝试解析 JSON
        try:
            if "```json" in content:
                json_str = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                json_str = content.split("```")[1].split("```")[0].strip()
            else:
                json_str = content.strip()
            data = json.loads(json_str)
        except (json.JSONDecodeError, IndexError, AttributeError):
            data = {}

        if source in role_map:
            panel_summaries.append(PanelSummary(
                role=role_map[source],
                summary=data.get("summary", content[:500] if isinstance(content, str) else ""),
                strengths=data.get("strengths", []),
                concerns=data.get("concerns", []),
                score=float(data.get("score", 0)),
                recommendation=Recommendation(data.get("recommendation", "hold")),
            ))
        elif source == "ManagerAgent":
            manager_summary = ManagerSummary(
                overall_recommendation=Recommendation(data.get("overall_recommendation", "hold")),
                key_strengths=data.get("key_strengths", []),
                key_risks=data.get("key_risks", []),
                panel_summary=data.get("panel_summary", content[:500] if isinstance(content, str) else ""),
                follow_up_actions=data.get("follow_up_actions", []),
            )

    if manager_summary is None:
        manager_summary = ManagerSummary()

    return panel_summaries, manager_summary
