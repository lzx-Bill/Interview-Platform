"""Phase 2: 面试准备 Agent（技术/业务/HR 并行准备问题）"""

import asyncio
import json

from backend.agents.base import create_agent
from backend.config import settings
from backend.models.schemas import InterviewCase, InterviewPlan, InterviewQuestion

# ─── System Prompts ──────────────────────────────────────

TECH_PREP_PROMPT = """你是一位资深技术面试官。

你的职责：
1. 阅读候选人简历和职位要求
2. 基于你的技术领域知识，准备 {n} 个技术面试问题
3. 每个问题要有明确的考察意图
4. 关注：编程能力、系统设计、技术深度、问题解决能力

返回 JSON 格式：
{{
    "questions": [
        {{"question": "问题内容", "intent": "考察意图", "difficulty": "easy/medium/hard"}}
    ],
    "focus_areas": ["重点关注领域1", "重点关注领域2"],
    "signals_to_watch": ["关注信号1", "关注信号2"]
}}
"""

BIZ_PREP_PROMPT = """你是一位资深业务面试官。

你的职责：
1. 阅读候选人简历和职位要求
2. 基于业务理解能力，准备 {n} 个业务面试问题
3. 关注：业务理解、沟通能力、项目经验、行业洞察

返回 JSON 格式：
{{
    "questions": [
        {{"question": "问题内容", "intent": "考察意图", "difficulty": "easy/medium/hard"}}
    ],
    "focus_areas": ["重点关注领域1"],
    "signals_to_watch": ["关注信号1"]
}}
"""

HR_PREP_PROMPT = """你是一位资深 HR 面试官。

你的职责：
1. 阅读候选人简历和职位要求
2. 准备 {n} 个 HR 面试问题
3. 关注：文化契合度、职业规划、团队协作、稳定性、薪资期望

返回 JSON 格式：
{{
    "questions": [
        {{"question": "问题内容", "intent": "考察意图", "difficulty": "easy/medium/hard"}}
    ],
    "focus_areas": ["重点关注领域1"],
    "signals_to_watch": ["关注信号1"]
}}
"""


def _build_prep_message(case: InterviewCase) -> str:
    return f"""请阅读以下候选人信息并准备面试问题：

## 职位描述
- 职位：{case.job_description.title}
- 部门：{case.job_description.department}
- 要求：{json.dumps(case.job_description.requirements, ensure_ascii=False)}
- 描述：{case.job_description.description}

## 筛选摘要
{case.screening.job_match_summary if case.screening else "N/A"}

## 候选人简历
{case.candidate.resume_text}

请以 JSON 格式返回你的面试准备计划。"""


def _parse_plan(content: str, role: str) -> InterviewPlan:
    try:
        if "```json" in content:
            json_str = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            json_str = content.split("```")[1].split("```")[0].strip()
        else:
            json_str = content.strip()
        data = json.loads(json_str)
    except (json.JSONDecodeError, IndexError):
        return InterviewPlan(role=role, questions=[], focus_areas=[], signals_to_watch=[])

    questions = [
        InterviewQuestion(
            question=q.get("question", ""),
            intent=q.get("intent", ""),
            difficulty=q.get("difficulty", "medium"),
        )
        for q in data.get("questions", [])
    ]
    return InterviewPlan(
        role=role,
        questions=questions,
        focus_areas=data.get("focus_areas", []),
        signals_to_watch=data.get("signals_to_watch", []),
    )


async def _run_single_prep(role: str, system_prompt: str, case: InterviewCase) -> InterviewPlan:
    n = settings.QUESTIONS_PER_INTERVIEWER
    agent = create_agent(f"{role.capitalize()}PrepAgent", system_prompt.format(n=n))
    user_message = _build_prep_message(case)

    from autogen_agentchat.messages import TextMessage
    from autogen_core import CancellationToken

    response = await agent.on_messages(
        [TextMessage(content=user_message, source="user")],
        cancellation_token=CancellationToken(),
    )
    return _parse_plan(response.chat_message.content, role)


async def run_parallel_preparation(case: InterviewCase) -> list[InterviewPlan]:
    """并行执行技术/业务/HR 面试准备"""
    tasks = [
        _run_single_prep("tech", TECH_PREP_PROMPT, case),
        _run_single_prep("biz", BIZ_PREP_PROMPT, case),
        _run_single_prep("hr", HR_PREP_PROMPT, case),
    ]
    plans = await asyncio.gather(*tasks)
    return list(plans)
