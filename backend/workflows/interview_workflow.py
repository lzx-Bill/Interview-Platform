"""面试流程主编排器 — 管理从投递到通知的完整生命周期

状态机:
  submitted → screening_in_progress → screening_passed/screening_failed
  screening_passed → prep_in_progress → prep_completed
  prep_completed → interview_tech → interview_biz → interview_hr
  interview_hr → candidate_qa → panel_discussion
  panel_discussion → awaiting_human_approval → finalized → notified
"""

from backend.models.schemas import (
    InterviewCase, CaseStatus, ScreeningResult,
    CandidatePacket, JobDescription,
)
from backend.services.storage_service import storage
from backend.agents.screening_agent import run_screening
from backend.agents.prep_agents import run_parallel_preparation
from backend.agents.interview_agents import InterviewRound, create_interview_rounds
from backend.agents.qa_router_agent import route_candidate_question
from backend.agents.panel_agents import run_panel_discussion
from backend.agents.decision_agent import run_decision


class InterviewWorkflow:
    """面试流程编排器 — 每个 case 对应一个实例"""

    def __init__(self, case: InterviewCase):
        self.case = case
        self._interview_rounds: list[InterviewRound] = []
        self._current_round_index: int = 0
        self._current_round: InterviewRound | None = None

    @classmethod
    def create_new(cls, candidate: CandidatePacket, jd: JobDescription) -> "InterviewWorkflow":
        case = InterviewCase(candidate=candidate, job_description=jd)
        storage.save_case(case)
        return cls(case)

    @classmethod
    def load(cls, case_id: str) -> "InterviewWorkflow | None":
        case = storage.load_case(case_id)
        if case is None:
            return None
        return cls(case)

    def _save(self):
        storage.save_case(self.case)

    # ─── Phase 1: 简历筛选 ──────────────────────────────

    async def run_screening(self) -> dict:
        """执行简历筛选"""
        self.case.status = CaseStatus.SCREENING_IN_PROGRESS
        self._save()

        artifact = await run_screening(self.case)
        self.case.screening = artifact

        if artifact.screening_result == ScreeningResult.PASS:
            self.case.status = CaseStatus.SCREENING_PASSED
        else:
            self.case.status = CaseStatus.SCREENING_FAILED

        self._save()
        return {
            "result": artifact.screening_result.value,
            "reason": artifact.screening_reason,
            "match_summary": artifact.job_match_summary,
        }

    # ─── Phase 2: 并行准备 ──────────────────────────────

    async def run_preparation(self) -> dict:
        """三位面试官并行准备问题"""
        if self.case.status != CaseStatus.SCREENING_PASSED:
            return {"error": "简历尚未通过筛选"}

        self.case.status = CaseStatus.PREP_IN_PROGRESS
        self._save()

        plans = await run_parallel_preparation(self.case)
        self.case.interview_plans = plans
        self.case.status = CaseStatus.PREP_COMPLETED
        self._save()

        return {
            "plans": [
                {
                    "role": p.role,
                    "questions_count": len(p.questions),
                    "focus_areas": p.focus_areas,
                }
                for p in plans
            ]
        }

    # ─── Phase 3: 顺序面试 ──────────────────────────────

    async def start_interview(self) -> dict:
        """开始面试流程，返回第一位面试官的第一个问题"""
        if self.case.status != CaseStatus.PREP_COMPLETED:
            return {"error": "面试准备尚未完成"}

        self._interview_rounds = create_interview_rounds(self.case)
        self._current_round_index = 0

        if not self._interview_rounds:
            return {"error": "没有可用的面试轮次"}

        self._current_round = self._interview_rounds[0]
        self.case.status = CaseStatus.INTERVIEW_TECH
        self._save()

        first_question = await self._current_round.start()
        return {
            "current_round": self._current_round.role,
            "round_index": self._current_round_index + 1,
            "total_rounds": len(self._interview_rounds),
            "message": first_question,
        }

    async def submit_answer(self, answer: str) -> dict:
        """候选人提交回答"""
        if self._current_round is None:
            return {"error": "当前没有进行中的面试轮次"}

        reply, is_complete = await self._current_round.submit_answer(answer)

        if is_complete:
            # 生成本轮总结
            summary = await self._current_round.generate_summary()
            self.case.round_summaries.append(summary)

            # 进入下一轮
            self._current_round_index += 1
            if self._current_round_index < len(self._interview_rounds):
                self._current_round = self._interview_rounds[self._current_round_index]

                # 更新状态
                status_map = {1: CaseStatus.INTERVIEW_BIZ, 2: CaseStatus.INTERVIEW_HR}
                self.case.status = status_map.get(
                    self._current_round_index, CaseStatus.INTERVIEW_HR
                )
                self._save()

                # 开始新一轮
                next_question = await self._current_round.start()
                return {
                    "round_completed": True,
                    "round_summary": summary.round_summary,
                    "current_round": self._current_round.role,
                    "round_index": self._current_round_index + 1,
                    "total_rounds": len(self._interview_rounds),
                    "message": next_question,
                }
            else:
                # 所有轮次结束，进入 QA 环节
                self.case.status = CaseStatus.CANDIDATE_QA
                self._save()
                return {
                    "all_rounds_completed": True,
                    "round_summary": summary.round_summary,
                    "message": "所有面试轮次已结束，现在进入候选人自由提问（QA）环节。你可以向我们提出任何问题，输入「结束QA」完成提问。",
                }

        self._save()
        return {
            "current_round": self._current_round.role,
            "message": reply,
        }

    # ─── Phase 4: 候选人 QA ─────────────────────────────

    async def handle_candidate_qa(self, question: str) -> dict:
        """处理候选人 QA 提问"""
        if self.case.status != CaseStatus.CANDIDATE_QA:
            return {"error": "当前不在 QA 环节"}

        entry = await route_candidate_question(question, self.case)
        self.case.candidate_qa_log.append(entry)
        self._save()

        return {
            "route": entry.qa_route.value,
            "answer": entry.answer,
        }

    async def end_candidate_qa(self) -> dict:
        """候选人结束 QA 环节"""
        if self.case.status != CaseStatus.CANDIDATE_QA:
            return {"error": "当前不在 QA 环节"}

        self.case.status = CaseStatus.PANEL_DISCUSSION
        self._save()
        return {"message": "QA 环节结束，进入面试官内部讨论。"}

    # ─── Phase 5: 面试官讨论 ─────────────────────────────

    async def run_panel_discussion(self) -> dict:
        """执行面试官 Group Chat 讨论"""
        if self.case.status != CaseStatus.PANEL_DISCUSSION:
            return {"error": "当前不在讨论环节"}

        panel_summaries, manager_summary = await run_panel_discussion(self.case)
        self.case.panel_summaries = panel_summaries
        self.case.manager_summary = manager_summary

        self.case.status = CaseStatus.AWAITING_APPROVAL
        self._save()

        return {
            "panel_summaries": [
                {
                    "role": ps.role,
                    "score": ps.score,
                    "recommendation": ps.recommendation.value,
                    "summary": ps.summary,
                }
                for ps in panel_summaries
            ],
            "manager_summary": {
                "recommendation": manager_summary.overall_recommendation.value,
                "summary": manager_summary.panel_summary,
                "strengths": manager_summary.key_strengths,
                "risks": manager_summary.key_risks,
            },
        }

    # ─── Phase 6: 最终决策 ────────────────────────────────

    async def run_decision(self) -> dict:
        """生成最终决策（等待人工审批）"""
        if self.case.status != CaseStatus.AWAITING_APPROVAL:
            return {"error": "当前不在审批环节"}

        decision = await run_decision(self.case)
        self.case.decision = decision
        self._save()

        return {
            "system_recommendation": decision.system_recommendation.value,
            "approval_status": decision.human_approval_status.value,
            "candidate_notice": decision.candidate_notice,
        }

    async def approve(self, approved: bool) -> dict:
        """人工审批"""
        if self.case.decision is None:
            return {"error": "尚未生成决策"}

        from backend.models.schemas import ApprovalStatus
        from datetime import datetime

        if approved:
            self.case.decision.human_approval_status = ApprovalStatus.APPROVED
        else:
            self.case.decision.human_approval_status = ApprovalStatus.REJECTED

        self.case.decision.decided_at = datetime.now()
        self.case.status = CaseStatus.FINALIZED
        self._save()

        return {
            "approved": approved,
            "status": self.case.status.value,
        }

    async def notify_candidate(self) -> dict:
        """通知候选人"""
        if self.case.status != CaseStatus.FINALIZED:
            return {"error": "决策尚未确定"}

        self.case.status = CaseStatus.NOTIFIED
        self._save()

        return {
            "notice": self.case.decision.candidate_notice if self.case.decision else "",
            "status": self.case.status.value,
        }

    # ─── 查询 ────────────────────────────────────────────

    def get_status(self) -> dict:
        return {
            "case_id": self.case.case_id,
            "status": self.case.status.value,
            "candidate_name": self.case.candidate.candidate_name,
            "position": self.case.job_description.title,
            "created_at": self.case.created_at.isoformat(),
            "updated_at": self.case.updated_at.isoformat(),
        }
