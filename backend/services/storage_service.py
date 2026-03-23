"""文件存储服务 — 面试案例的 JSON 持久化"""

import json
from pathlib import Path

from backend.config import settings
from backend.models.schemas import InterviewCase


class StorageService:
    def __init__(self):
        self.cases_dir: Path = settings.STORAGE_DIR / "cases"
        self.resumes_dir: Path = settings.STORAGE_DIR / "resumes"
        self.cases_dir.mkdir(parents=True, exist_ok=True)
        self.resumes_dir.mkdir(parents=True, exist_ok=True)

    def _case_path(self, case_id: str) -> Path:
        return self.cases_dir / f"{case_id}.json"

    def save_case(self, case: InterviewCase) -> None:
        case.touch()
        path = self._case_path(case.case_id)
        path.write_text(case.model_dump_json(indent=2), encoding="utf-8")

    def load_case(self, case_id: str) -> InterviewCase | None:
        path = self._case_path(case_id)
        if not path.exists():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        return InterviewCase.model_validate(data)

    def list_cases(self) -> list[dict]:
        results = []
        for p in self.cases_dir.glob("*.json"):
            data = json.loads(p.read_text(encoding="utf-8"))
            results.append({
                "case_id": data.get("case_id"),
                "status": data.get("status"),
                "candidate_name": data.get("candidate", {}).get("candidate_name", ""),
                "created_at": data.get("created_at"),
                "updated_at": data.get("updated_at"),
            })
        return results

    def save_resume_file(self, case_id: str, filename: str, content: bytes) -> str:
        case_resume_dir = self.resumes_dir / case_id
        case_resume_dir.mkdir(exist_ok=True)
        file_path = case_resume_dir / filename
        file_path.write_bytes(content)
        return str(file_path)


storage = StorageService()
