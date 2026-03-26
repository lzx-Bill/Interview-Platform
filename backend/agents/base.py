"""Agent 基础设施 — LLM 客户端和通用工具（Microsoft Agent Framework）"""

from agent_framework import Agent
from agent_framework.openai import OpenAIChatClient

from backend.config import settings


def get_model_client() -> OpenAIChatClient:
    """获取 DeepSeek LLM 客户端（OpenAI 兼容接口）"""
    return OpenAIChatClient(
        model=settings.DEEPSEEK_MODEL,
        api_key=settings.DEEPSEEK_API_KEY,
        base_url=settings.DEEPSEEK_BASE_URL,
    )


def create_agent(name: str, system_message: str) -> Agent:
    """创建一个标准 Agent"""
    return Agent(
        client=get_model_client(),
        name=name,
        instructions=system_message,
    )
