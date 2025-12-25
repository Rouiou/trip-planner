"""AgentScope Configuration Module"""

import os
from typing import List, Dict, Any
from pydantic_settings import BaseSettings

class AgentScopeSettings(BaseSettings):
    """AgentScope specific settings"""
    
    # Model Configurations
    openai_api_key: str = (
        os.getenv("OPENAI_API_KEY")
        or os.getenv("LLM_API_KEY")
        or os.getenv("MODELSCOPE_API_KEY")
        or "ms-d1fcf17b-ce7f-424f-9b1a-a8a409342bf3"
    )
    openai_base_url: str = (
        os.getenv("OPENAI_BASE_URL")
        or os.getenv("LLM_BASE_URL")
        or "https://api-inference.modelscope.cn/v1"
    )
    openai_model: str = (
        os.getenv("OPENAI_MODEL")
        or os.getenv("LLM_MODEL_ID")
        or "Qwen/Qwen3-32B"
    )
    
    dashscope_api_key: str = os.getenv("DASHSCOPE_API_KEY", "")
    dashscope_model: str = os.getenv("DASHSCOPE_MODEL", "qwen-max")
    
    amap_api_key: str = os.getenv("AMAP_API_KEY", "")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

def get_agentscope_model_config() -> List[Dict[str, Any]]:
    """Get model configuration for AgentScope init"""
    settings = AgentScopeSettings()
    
    # Prefer DashScope    # 优先使用 DashScope (configured as OpenAI compatible to avoid AgentScope library issues)
    if settings.dashscope_api_key:
        return [
            {
                "config_name": "dashscope_via_openai",
                "model_type": "openai_chat",
                "config": {
                    "api_key": settings.dashscope_api_key,
                    "model_name": settings.dashscope_model,
                    # Use OpenAI compatible endpoint for DashScope
                    "client_kwargs": {
                        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
                    },
                },
            }
        ]
    
    return [
        {
            "config_name": "default_model",
            "model_type": "openai_chat",
            "config": {
                "api_key": settings.openai_api_key,
                "model_name": settings.openai_model,
                "client_kwargs": {
                    "base_url": settings.openai_base_url,
                },
            },
        }
    ]


def get_amap_key() -> str:
    return AgentScopeSettings().amap_api_key
