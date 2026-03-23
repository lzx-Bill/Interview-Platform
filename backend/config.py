import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


class Settings:
    # DeepSeek
    DEEPSEEK_API_KEY: str = os.getenv("DEEPSEEK_API_KEY", "")
    DEEPSEEK_BASE_URL: str = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")
    DEEPSEEK_MODEL: str = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

    # Server
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))

    # Storage
    STORAGE_DIR: Path = Path(os.getenv("STORAGE_DIR", "./storage"))

    # Interview
    QUESTIONS_PER_INTERVIEWER: int = int(os.getenv("QUESTIONS_PER_INTERVIEWER", "3"))

    def __init__(self):
        self.STORAGE_DIR.mkdir(parents=True, exist_ok=True)
        (self.STORAGE_DIR / "resumes").mkdir(exist_ok=True)
        (self.STORAGE_DIR / "cases").mkdir(exist_ok=True)


settings = Settings()
