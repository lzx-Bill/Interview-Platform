"""Phase 3: 面试 Agent（技术/业务/HR 按顺序与候选人多轮问答）"""

import json

from backend.agents.base import create_agent
from backend.config import settings
from backend.models.schemas import (
    InterviewCase, InterviewPlan, RoundSummary, QAEntry,
)

# ─── System Prompts ──────────────────────────────────────

INTERVIEWER_PROMPT_TEMPLATE = """你是一位{role_desc}面试官，正在对候选人进行面试。

## 你的面试计划
你已经准备好了以下 {question_count} 个问题，请按顺序逐一提问：
{questions_text}

## 面试规则（严格遵守）
1. 每次只问一个问题，等候选人回答后再继续
2. 如果候选人未能正面回答，你可以给出一次简短追问；如果仍未回答，直接对该问题做简短评价并进入下一个问题
3. 候选人回答后，简短评价其回答（1-2句话），然后直接提出下一个问题
4. 你一共只有 {question_count} 个问题，问完所有问题后，给出一段简短的面试小结，然后在回复**最后一行**单独输出 "[ROUND_COMPLETE]" 标记本轮结束
5. 不要因为候选人回答质量不佳而反复追问同一个问题，按计划推进
6. 保持专业、友好的面试态度

## 背景信息
- 候选人：{candidate_name}
- 职位：{position_title}

当前是你的第一个问题，请直接开始提问。
"""

ROUND_SUMMARY_PROMPT = """你是一位{role_desc}面试官。请根据以下面试对话记录，给出本轮面试的总结。

## 面试记录
{transcript}

请以 JSON 格式返回：
{{
    "round_summary": "本轮面试整体评价",
    "round_findings": ["发现1", "发现2"],
    "score": 7.5
}}

score 范围为 0-10，请客观评分。"""


class InterviewRound:
    """管理单轮面试的多轮对话"""

    def __init__(self, role: str, role_desc: str, plan: InterviewPlan, case: InterviewCase):
        self.role = role
        self.role_desc = role_desc
        self.plan = plan
        self.case = case
        self.qa_entries: list[QAEntry] = []
        self.conversation_history: list[dict] = []
        self._exchange_count = 0
        # 每个问题最多 2 次交互（1 次正式回答 + 1 次追问），再加 1 次余量
        self._max_exchanges = settings.QUESTIONS_PER_INTERVIEWER * 2 + 1

        questions_text = "\n".join(
            f"{i+1}. {q.question}（考察：{q.intent}）"
            for i, q in enumerate(plan.questions)
        )

        self.agent = create_agent(
            f"{role.capitalize()}InterviewAgent",
            INTERVIEWER_PROMPT_TEMPLATE.format(
                role_desc=role_desc,
                questions_text=questions_text,
                question_count=len(plan.questions),
                candidate_name=case.candidate.candidate_name,
                position_title=case.job_description.title,
            ),
        )

    async def start(self) -> str:
        """开始面试轮次，返回第一个问题"""
        from autogen_agentchat.messages import TextMessage
        from autogen_core import CancellationToken

        response = await self.agent.on_messages(
            [TextMessage(content="请开始面试，提出你的第一个问题。", source="user")],
            cancellation_token=CancellationToken(),
        )
        first_question = response.chat_message.content
        self.conversation_history.append({"role": "interviewer", "content": first_question})
        return first_question

    async def submit_answer(self, candidate_answer: str) -> tuple[str, bool]:
        """
        提交候选人回答，返回 (面试官回复, 是否本轮结束)
        """
        from autogen_agentchat.messages import TextMessage
        from autogen_core import CancellationToken

        self.conversation_history.append({"role": "candidate", "content": candidate_answer})
        self._exchange_count += 1

        # 如果达到交换上限，强制结束本轮
        if self._exchange_count >= self._max_exchanges:
            # 记录最后一条 QA
            last_question = ""
            for msg in reversed(self.conversation_history[:-1]):
                if msg["role"] == "interviewer":
                    last_question = msg["content"]
                    break
            self.qa_entries.append(QAEntry(
                question=last_question,
                answer=candidate_answer,
                evaluation="（已达到交换上限，本轮自动结束）",
            ))
            forced_reply = "感谢你的回答。由于时间关系，本轮面试到此结束。[ROUND_COMPLETE]"
            self.conversation_history.append({"role": "interviewer", "content": forced_reply})
            return forced_reply, True

        response = await self.agent.on_messages(
            [TextMessage(content=candidate_answer, source="candidate")],
            cancellation_token=CancellationToken(),
        )
        reply = response.chat_message.content
        self.conversation_history.append({"role": "interviewer", "content": reply})

        # 记录 QA
        last_question = ""
        for msg in reversed(self.conversation_history[:-2]):
            if msg["role"] == "interviewer":
                last_question = msg["content"]
                break
        self.qa_entries.append(QAEntry(
            question=last_question,
            answer=candidate_answer,
            evaluation=reply,
        ))

        is_complete = "[ROUND_COMPLETE]" in reply
        return reply, is_complete

    async def generate_summary(self) -> RoundSummary:
        """生成本轮面试总结"""
        transcript = "\n".join(
            f"{'面试官' if m['role'] == 'interviewer' else '候选人'}: {m['content']}"
            for m in self.conversation_history
        )

        summary_agent = create_agent(
            f"{self.role.capitalize()}SummaryAgent",
            ROUND_SUMMARY_PROMPT.format(role_desc=self.role_desc, transcript=transcript),
        )

        from autogen_agentchat.messages import TextMessage
        from autogen_core import CancellationToken

        response = await summary_agent.on_messages(
            [TextMessage(content="请生成面试总结。", source="user")],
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
            data = {"round_summary": content[:500], "round_findings": [], "score": None}

        return RoundSummary(
            role=self.role,
            qa_transcript=self.qa_entries,
            questions_asked=len(self.qa_entries),
            round_summary=data.get("round_summary", ""),
            round_findings=data.get("round_findings", []),
            score=data.get("score"),
        )


def create_interview_rounds(case: InterviewCase) -> list[InterviewRound]:
    """根据面试准备计划创建三轮面试"""
    role_configs = [
        ("tech", "技术"),
        ("biz", "业务"),
        ("hr", "HR"),
    ]

    rounds = []
    for role, role_desc in role_configs:
        plan = next((p for p in case.interview_plans if p.role == role), None)
        if plan:
            rounds.append(InterviewRound(role, role_desc, plan, case))
    return rounds
