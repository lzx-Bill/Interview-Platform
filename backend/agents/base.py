"""Agent 基础设施 — LLM 客户端和通用工具"""

from autogen_agentchat.agents import AssistantAgent
from autogen_ext.models.openai import OpenAIChatCompletionClient

from backend.config import settings


def get_model_client() -> OpenAIChatCompletionClient:
    """获取 DeepSeek LLM 客户端（OpenAI 兼容接口）"""
    return OpenAIChatCompletionClient(
        model=settings.DEEPSEEK_MODEL,
        api_key=settings.DEEPSEEK_API_KEY,
        base_url=settings.DEEPSEEK_BASE_URL,
        model_info={
            "vision": False,
            "function_calling": True,
            "json_output": True,
            "family": "unknown",
        },
    )


def create_agent(name: str, system_message: str) -> AssistantAgent:
    """创建一个标准 Agent"""
    return AssistantAgent(
        name=name,
        model_client=get_model_client(),
        system_message=system_message,
    )
