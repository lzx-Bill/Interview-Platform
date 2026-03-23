"""Phase 1: 招聘部门筛选 Agent"""

import json

from backend.agents.base import get_model_client, create_agent
from backend.models.schemas import (
    InterviewCase, ScreeningArtifact, ScreeningResult,
)

SCREENING_SYSTEM_PROMPT = """你是招聘部门的简历筛选专家。

你的职责：
1. 仔细阅读候选人简历和职位描述（JD）
2. 判断候选人是否基本满足招聘条件
3. 给出通过/不通过的建议，并附上详细理由
4. 提取简历与 JD 的匹配摘要

你必须以 JSON 格式返回结果，格式如下：
{
    "screening_result": "pass" 或 "fail",
    "screening_reason": "详细的筛选理由",
    "job_match_summary": "简历与职位的匹配度分析摘要"
}

注意：
- 你只做初步筛选建议，最终结果需要人工确认
- 如果简历信息不完整但核心技能匹配，倾向于通过
- 关注硬性要求（如学历、年限）和核心技能匹配度
"""


async def run_screening(case: InterviewCase) -> ScreeningArtifact:
    """执行简历筛选"""
    agent = create_agent("RecruitingScreeningAgent", SCREENING_SYSTEM_PROMPT)

    user_message = f"""请筛选以下候选人简历：

## 职位描述
- 职位：{case.job_description.title}
- 部门：{case.job_description.department}
- 要求：{json.dumps(case.job_description.requirements, ensure_ascii=False)}
- 加分项：{json.dumps(case.job_description.preferred, ensure_ascii=False)}
- 描述：{case.job_description.description}

## 候选人简历
{case.candidate.resume_text}

请以 JSON 格式返回筛选结果。"""

    from autogen_agentchat.messages import TextMessage
    from autogen_core import CancellationToken

    response = await agent.on_messages(
        [TextMessage(content=user_message, source="user")],
        cancellation_token=CancellationToken(),
    )

    # 解析 Agent 返回的 JSON
    content = response.chat_message.content
    try:
        # 尝试提取 JSON 块
        if "```json" in content:
            json_str = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            json_str = content.split("```")[1].split("```")[0].strip()
        else:
            json_str = content.strip()
        data = json.loads(json_str)
    except (json.JSONDecodeError, IndexError):
        data = {
            "screening_result": "fail",
            "screening_reason": f"筛选结果解析失败，原始回复：{content[:500]}",
            "job_match_summary": "",
        }

    return ScreeningArtifact(
        screening_result=ScreeningResult(data.get("screening_result", "fail")),
        screening_reason=data.get("screening_reason", ""),
        job_match_summary=data.get("job_match_summary", ""),
    )
