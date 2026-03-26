"""Phase 5: 面试官讨论 — 顺序讨论（Tech → Biz → HR → Manager，单轮）"""

import json

from backend.agents.base import create_agent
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
    """执行面试官顺序讨论（Tech → Biz → HR → Manager）"""
    round_summaries_text = _build_round_summaries_text(case)
    qa_log_text = _build_qa_log_text(case)

    # 面试官角色配置
    role_configs = [
        ("TechPanelAgent", "技术", "tech"),
        ("BizPanelAgent", "业务", "biz"),
        ("HRPanelAgent", "HR", "hr"),
    ]

    panel_summaries = []
    discussion_log = []  # 累积讨论记录，让后续 agent 看到前面的发言

    task_message = "请各位面试官依次发表对候选人的评价，最后由 Manager 总结。"

    # 依次让每位面试官发言
    for agent_name, role_desc, role_key in role_configs:
        agent = create_agent(
            agent_name,
            PANEL_PROMPT_TEMPLATE.format(
                role_desc=role_desc,
                candidate_name=case.candidate.candidate_name,
                position_title=case.job_description.title,
                round_summaries=round_summaries_text,
                qa_log=qa_log_text,
            ),
        )

        # 构建包含之前讨论记录的上下文
        context = task_message
        if discussion_log:
            previous = "\n\n".join(
                f"【{entry['role']}面试官发言】\n{entry['content']}"
                for entry in discussion_log
            )
            context = f"{task_message}\n\n## 之前的讨论记录\n{previous}\n\n请发表你的评价。"

        result = await agent.run(context)
        content = result.text
        discussion_log.append({"role": role_desc, "content": content})

        # 解析 JSON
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

        panel_summaries.append(PanelSummary(
            role=role_key,
            summary=data.get("summary", content[:500] if isinstance(content, str) else ""),
            strengths=data.get("strengths", []),
            concerns=data.get("concerns", []),
            score=float(data.get("score", 0)),
            recommendation=Recommendation(data.get("recommendation", "hold")),
        ))

    # Manager 最终总结
    manager = create_agent(
        "ManagerAgent",
        MANAGER_PROMPT.format(
            candidate_name=case.candidate.candidate_name,
            position_title=case.job_description.title,
            round_summaries=round_summaries_text,
            qa_log=qa_log_text,
        ),
    )

    previous = "\n\n".join(
        f"【{entry['role']}面试官发言】\n{entry['content']}"
        for entry in discussion_log
    )
    manager_context = f"{task_message}\n\n## 各面试官发言记录\n{previous}\n\n请做最终总结。"
    manager_result = await manager.run(manager_context)
    manager_content = manager_result.text

    try:
        if "```json" in manager_content:
            json_str = manager_content.split("```json")[1].split("```")[0].strip()
        elif "```" in manager_content:
            json_str = manager_content.split("```")[1].split("```")[0].strip()
        else:
            json_str = manager_content.strip()
        data = json.loads(json_str)
    except (json.JSONDecodeError, IndexError, AttributeError):
        data = {}

    manager_summary = ManagerSummary(
        overall_recommendation=Recommendation(data.get("overall_recommendation", "hold")),
        key_strengths=data.get("key_strengths", []),
        key_risks=data.get("key_risks", []),
        panel_summary=data.get("panel_summary", manager_content[:500] if isinstance(manager_content, str) else ""),
        follow_up_actions=data.get("follow_up_actions", []),
    )

    return panel_summaries, manager_summary
