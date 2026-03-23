"""FastAPI 路由 — 面试流程所有 API 端点"""

from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from pathlib import Path
from pydantic import BaseModel

from backend.models.schemas import CandidatePacket, JobDescription
from backend.services.resume_service import extract_resume_text
from backend.services.storage_service import storage
from backend.workflows.interview_workflow import InterviewWorkflow

router = APIRouter(prefix="/api", tags=["interview"])

# ─── 内存中的活跃 workflow 实例（按 case_id 缓存）──────
_active_workflows: dict[str, InterviewWorkflow] = {}


def _get_workflow(case_id: str) -> InterviewWorkflow:
    if case_id in _active_workflows:
        return _active_workflows[case_id]
    wf = InterviewWorkflow.load(case_id)
    if wf is None:
        raise HTTPException(status_code=404, detail=f"案例 {case_id} 不存在")
    _active_workflows[case_id] = wf
    return wf


# ─── 请求模型 ──────────────────────────────────────────

class SubmitResumeRequest(BaseModel):
    candidate_name: str
    position_title: str
    department: str = ""
    requirements: list[str] = []
    preferred: list[str] = []
    job_description: str = ""


class AnswerRequest(BaseModel):
    answer: str


class QARequest(BaseModel):
    question: str


class ApproveRequest(BaseModel):
    approved: bool


# ─── 投递简历 ──────────────────────────────────────────

@router.post("/submit")
async def submit_resume(
    candidate_name: str = Form(...),
    position_title: str = Form(...),
    department: str = Form(""),
    requirements: str = Form("[]"),
    preferred: str = Form("[]"),
    job_description: str = Form(""),
    resume_file: UploadFile = File(...),
):
    """候选人投递简历"""
    import json

    candidate = CandidatePacket(candidate_name=candidate_name)
    jd = JobDescription(
        title=position_title,
        department=department,
        requirements=json.loads(requirements),
        preferred=json.loads(preferred),
        description=job_description,
    )

    wf = InterviewWorkflow.create_new(candidate, jd)

    # 保存简历文件
    file_content = await resume_file.read()
    safe_filename = Path(resume_file.filename or "resume.pdf").name  # 防止路径穿越
    file_path = storage.save_resume_file(
        wf.case.case_id, safe_filename, file_content
    )
    wf.case.candidate.resume_file_path = file_path

    # 解析简历文本
    wf.case.candidate.resume_text = extract_resume_text(file_path)
    storage.save_case(wf.case)

    _active_workflows[wf.case.case_id] = wf

    return {
        "case_id": wf.case.case_id,
        "status": wf.case.status.value,
        "message": "简历已提交",
    }


# ─── Phase 1: 筛选 ────────────────────────────────────

@router.post("/cases/{case_id}/screen")
async def screen_resume(case_id: str):
    """执行简历筛选"""
    wf = _get_workflow(case_id)
    result = await wf.run_screening()
    return result


# ─── Phase 2: 准备 ────────────────────────────────────

@router.post("/cases/{case_id}/prepare")
async def prepare_interview(case_id: str):
    """面试官并行准备问题"""
    wf = _get_workflow(case_id)
    result = await wf.run_preparation()
    return result


# ─── Phase 3: 面试 ────────────────────────────────────

@router.post("/cases/{case_id}/interview/start")
async def start_interview(case_id: str):
    """开始面试"""
    wf = _get_workflow(case_id)
    result = await wf.start_interview()
    return result


@router.post("/cases/{case_id}/interview/answer")
async def submit_interview_answer(case_id: str, req: AnswerRequest):
    """候选人提交面试回答"""
    wf = _get_workflow(case_id)
    result = await wf.submit_answer(req.answer)
    return result


# ─── Phase 4: 候选人 QA ────────────────────────────────

@router.post("/cases/{case_id}/qa")
async def candidate_qa(case_id: str, req: QARequest):
    """候选人自由提问"""
    wf = _get_workflow(case_id)
    result = await wf.handle_candidate_qa(req.question)
    return result


@router.post("/cases/{case_id}/qa/end")
async def end_candidate_qa(case_id: str):
    """结束 QA 环节"""
    wf = _get_workflow(case_id)
    result = await wf.end_candidate_qa()
    return result


# ─── Phase 5: 面试官讨论 ────────────────────────────────

@router.post("/cases/{case_id}/discuss")
async def panel_discussion(case_id: str):
    """面试官内部讨论"""
    wf = _get_workflow(case_id)
    result = await wf.run_panel_discussion()
    return result


# ─── Phase 6: 决策与审批 ────────────────────────────────

@router.post("/cases/{case_id}/decision")
async def generate_decision(case_id: str):
    """生成最终决策"""
    wf = _get_workflow(case_id)
    result = await wf.run_decision()
    return result


@router.post("/cases/{case_id}/approve")
async def approve_decision(case_id: str, req: ApproveRequest):
    """人工审批"""
    wf = _get_workflow(case_id)
    result = await wf.approve(req.approved)
    return result


@router.post("/cases/{case_id}/notify")
async def notify_candidate(case_id: str):
    """通知候选人"""
    wf = _get_workflow(case_id)
    result = await wf.notify_candidate()
    return result


# ─── 查询接口 ──────────────────────────────────────────

@router.get("/cases")
async def list_cases():
    """列出所有面试案例"""
    return storage.list_cases()


@router.get("/cases/{case_id}")
async def get_case(case_id: str):
    """获取面试案例详情"""
    wf = _get_workflow(case_id)
    return wf.case.model_dump()


@router.get("/cases/{case_id}/status")
async def get_case_status(case_id: str):
    """获取面试案例状态"""
    wf = _get_workflow(case_id)
    return wf.get_status()
