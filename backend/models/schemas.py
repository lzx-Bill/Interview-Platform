"""面试流程所有数据模型定义"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


# ─── 枚举 ─────────────────────────────────────────────

class CaseStatus(str, Enum):
    """面试案例状态机"""
    SUBMITTED = "submitted"
    SCREENING_IN_PROGRESS = "screening_in_progress"
    SCREENING_PASSED = "screening_passed"
    SCREENING_FAILED = "screening_failed"
    PREP_IN_PROGRESS = "prep_in_progress"
    PREP_COMPLETED = "prep_completed"
    INTERVIEW_TECH = "interview_tech"
    INTERVIEW_BIZ = "interview_biz"
    INTERVIEW_HR = "interview_hr"
    CANDIDATE_QA = "candidate_qa"
    PANEL_DISCUSSION = "panel_discussion"
    AWAITING_APPROVAL = "awaiting_human_approval"
    FINALIZED = "finalized"
    NOTIFIED = "notified"
    FAILED = "failed"
    ABORTED = "aborted"


class ScreeningResult(str, Enum):
    PASS = "pass"
    FAIL = "fail"


class Recommendation(str, Enum):
    RECOMMEND = "recommend"
    HOLD = "hold"
    REJECT = "reject"


class QARoute(str, Enum):
    TECH = "tech"
    BIZ = "biz"
    HR = "hr"
    DECLINE = "decline"


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


# ─── 简历相关 ──────────────────────────────────────────

class CandidatePacket(BaseModel):
    """候选人信息包"""
    candidate_id: str = Field(default_factory=lambda: f"CAND-{uuid.uuid4().hex[:8].upper()}")
    candidate_name: str = ""
    resume_text: str = ""
    resume_file_path: str = ""
    submitted_at: datetime = Field(default_factory=datetime.now)


class JobDescription(BaseModel):
    """可配置的职位描述"""
    position_id: str = Field(default_factory=lambda: f"POS-{uuid.uuid4().hex[:8].upper()}")
    title: str = ""
    department: str = ""
    requirements: list[str] = Field(default_factory=list)
    preferred: list[str] = Field(default_factory=list)
    description: str = ""


# ─── Phase 1: 筛选结果 ─────────────────────────────────

class ScreeningArtifact(BaseModel):
    """招聘部门筛选结果"""
    screening_result: ScreeningResult = ScreeningResult.FAIL
    screening_reason: str = ""
    job_match_summary: str = ""
    screened_at: datetime = Field(default_factory=datetime.now)


# ─── Phase 2: 面试准备 ─────────────────────────────────

class InterviewQuestion(BaseModel):
    """单个面试问题"""
    question: str
    intent: str = ""  # 考察意图
    difficulty: str = "medium"


class InterviewPlan(BaseModel):
    """面试准备计划"""
    role: str  # tech / biz / hr
    questions: list[InterviewQuestion] = Field(default_factory=list)
    focus_areas: list[str] = Field(default_factory=list)
    signals_to_watch: list[str] = Field(default_factory=list)
    prepared_at: datetime = Field(default_factory=datetime.now)


# ─── Phase 3: 面试轮次记录 ──────────────────────────────

class QAEntry(BaseModel):
    """一组问答"""
    question: str
    answer: str
    follow_up: Optional[str] = None
    evaluation: str = ""


class RoundSummary(BaseModel):
    """单轮面试总结"""
    role: str  # tech / biz / hr
    qa_transcript: list[QAEntry] = Field(default_factory=list)
    questions_asked: int = 0
    round_summary: str = ""
    round_findings: list[str] = Field(default_factory=list)
    score: Optional[float] = None  # 0-10
    completed_at: datetime = Field(default_factory=datetime.now)


# ─── Phase 4: 候选人 QA ────────────────────────────────

class CandidateQAEntry(BaseModel):
    """候选人提问记录"""
    candidate_question: str
    qa_route: QARoute = QARoute.DECLINE
    route_reason: str = ""
    answer: str = ""


# ─── Phase 5: 面试官讨论 ────────────────────────────────

class PanelSummary(BaseModel):
    """单位面试官的讨论发言"""
    role: str
    summary: str = ""
    strengths: list[str] = Field(default_factory=list)
    concerns: list[str] = Field(default_factory=list)
    score: float = 0.0  # 0-10
    recommendation: Recommendation = Recommendation.HOLD


class ManagerSummary(BaseModel):
    """Manager 总结"""
    overall_recommendation: Recommendation = Recommendation.HOLD
    key_strengths: list[str] = Field(default_factory=list)
    key_risks: list[str] = Field(default_factory=list)
    panel_summary: str = ""
    follow_up_actions: list[str] = Field(default_factory=list)


# ─── Phase 6: 最终决策 ──────────────────────────────────

class DecisionPacket(BaseModel):
    """最终决策包"""
    system_recommendation: Recommendation = Recommendation.HOLD
    human_approval_status: ApprovalStatus = ApprovalStatus.PENDING
    candidate_notice: str = ""
    decided_at: Optional[datetime] = None


# ─── 顶层: 面试案例 ────────────────────────────────────

class InterviewCase(BaseModel):
    """面试案例 — 贯穿整条流程的顶层对象"""
    case_id: str = Field(default_factory=lambda: f"INT-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}")
    status: CaseStatus = CaseStatus.SUBMITTED
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

    # 输入
    candidate: CandidatePacket = Field(default_factory=CandidatePacket)
    job_description: JobDescription = Field(default_factory=JobDescription)

    # Phase 1
    screening: Optional[ScreeningArtifact] = None

    # Phase 2
    interview_plans: list[InterviewPlan] = Field(default_factory=list)

    # Phase 3
    round_summaries: list[RoundSummary] = Field(default_factory=list)

    # Phase 4
    candidate_qa_log: list[CandidateQAEntry] = Field(default_factory=list)

    # Phase 5
    panel_summaries: list[PanelSummary] = Field(default_factory=list)
    manager_summary: Optional[ManagerSummary] = None

    # Phase 6
    decision: Optional[DecisionPacket] = None

    def touch(self):
        self.updated_at = datetime.now()
