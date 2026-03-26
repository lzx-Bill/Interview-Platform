"""Agent 基础设施 — LLM 客户端和通用工具（Microsoft Agent Framework）"""

import json
import logging

from agent_framework import Agent
from agent_framework.openai import OpenAIChatClient

from backend.config import settings

logger = logging.getLogger(__name__)


def get_model_client() -> OpenAIChatClient:
    """获取 DeepSeek LLM 客户端（OpenAI 兼容接口）"""
    return OpenAIChatClient(
        model_id=settings.DEEPSEEK_MODEL,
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


def parse_json_response(content: str, fallback: dict | None = None) -> dict:
    """从 LLM 回复中提取 JSON，支持 ```json 代码块包裹格式。

    Args:
        content: LLM 返回的文本
        fallback: 解析失败时返回的默认值，为 None 则返回空 dict
    """
    try:
        if "```json" in content:
            json_str = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            json_str = content.split("```")[1].split("```")[0].strip()
        else:
            json_str = content.strip()
        return json.loads(json_str)
    except (json.JSONDecodeError, IndexError):
        return fallback if fallback is not None else {}


async def run_agent_safe(agent: Agent, message: str, **kwargs) -> str:
    """安全执行 agent.run()，对 LLM API 异常做统一兜底。

    Returns:
        LLM 回复文本；出错时返回包含错误信息的字符串。
    """
    try:
        result = await agent.run(message, **kwargs)
        return result.text
    except Exception as e:
        logger.error("Agent '%s' 调用失败: %s", agent.name, e, exc_info=True)
        raise RuntimeError(f"Agent '{agent.name}' 调用失败: {e}") from e
