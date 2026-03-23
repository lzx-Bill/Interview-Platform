"""Phase 4: 候选人 QA 路由 Agent"""

import json

from backend.agents.base import create_agent
from backend.models.schemas import InterviewCase, CandidateQAEntry, QARoute

QA_ROUTER_PROMPT = """你是面试 QA 环节的路由协调员。

候选人正在自由提问环节。你的职责：
1. 判断候选人的问题属于哪个领域（tech/biz/hr）
2. 判断这个问题是否适合回答
3. 如果适合回答，将问题路由给对应领域的面试官回答
4. 如果问题涉及机密信息、内部政策、薪资细节等不适合回答的内容，礼貌拒绝

返回 JSON 格式：
{
    "qa_route": "tech" 或 "biz" 或 "hr" 或 "decline",
    "route_reason": "路由原因"
}

不适合回答的问题类型：
- 具体薪资数字、内部薪资结构
- 公司未公开的商业机密
- 涉及其他候选人的信息
- 与本次面试完全无关的问题
"""

TECH_ANSWER_PROMPT = """你是技术面试官，正在回答候选人的提问。
请基于以下背景信息，专业且友好地回答候选人的技术相关问题。

职位：{position}
部门：{department}
"""

BIZ_ANSWER_PROMPT = """你是业务面试官，正在回答候选人的提问。
请基于以下背景信息，专业且友好地回答候选人的业务相关问题。

职位：{position}
部门：{department}
"""

HR_ANSWER_PROMPT = """你是 HR 面试官，正在回答候选人的提问。
请基于以下背景信息，友好地回答候选人关于公司文化、团队氛围、职业发展等问题。
注意不要透露具体薪资数字等敏感信息。

职位：{position}
部门：{department}
"""


async def route_candidate_question(question: str, case: InterviewCase) -> CandidateQAEntry:
    """路由候选人问题并获取回答"""
    from autogen_agentchat.messages import TextMessage
    from autogen_core import CancellationToken

    # Step 1: 路由决策
    router = create_agent("QARouterAgent", QA_ROUTER_PROMPT)
    route_response = await router.on_messages(
        [TextMessage(content=f"候选人提问：{question}", source="candidate")],
        cancellation_token=CancellationToken(),
    )

    content = route_response.chat_message.content
    try:
        if "```json" in content:
            json_str = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            json_str = content.split("```")[1].split("```")[0].strip()
        else:
            json_str = content.strip()
        route_data = json.loads(json_str)
    except (json.JSONDecodeError, IndexError):
        route_data = {"qa_route": "decline", "route_reason": "路由解析失败"}

    qa_route = QARoute(route_data.get("qa_route", "decline"))
    route_reason = route_data.get("route_reason", "")

    # Step 2: 如果拒绝回答
    if qa_route == QARoute.DECLINE:
        return CandidateQAEntry(
            candidate_question=question,
            qa_route=qa_route,
            route_reason=route_reason,
            answer="感谢你的提问。这个问题涉及的内容暂时不便在面试中回答，如果你被录用，后续流程中会有更详细的沟通。",
        )

    # Step 3: 路由给对应面试官回答
    prompt_map = {
        QARoute.TECH: ("TechQAAgent", TECH_ANSWER_PROMPT),
        QARoute.BIZ: ("BizQAAgent", BIZ_ANSWER_PROMPT),
        QARoute.HR: ("HRQAAgent", HR_ANSWER_PROMPT),
    }
    agent_name, prompt_tpl = prompt_map[qa_route]
    answer_agent = create_agent(
        agent_name,
        prompt_tpl.format(
            position=case.job_description.title,
            department=case.job_description.department,
        ),
    )
    answer_response = await answer_agent.on_messages(
        [TextMessage(content=f"候选人提问：{question}", source="candidate")],
        cancellation_token=CancellationToken(),
    )

    return CandidateQAEntry(
        candidate_question=question,
        qa_route=qa_route,
        route_reason=route_reason,
        answer=answer_response.chat_message.content,
    )
