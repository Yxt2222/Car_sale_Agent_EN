"""
Configuration file - Centralized management of all configurable parameters
Purpose: Facilitate team members to modify models, ports, paths and other configurations without changing code

Supports two modes:
1. LOCAL (Local) - Use Ollama local service
2. CLOUD (Cloud) - Use cloud API (OpenAI, Alibaba Cloud, Zhipu, etc.)

Note: Vehicle model retrieval has been changed to SQL structured queries, no longer using embedding models
"""

import os
from pathlib import Path


# ==================== Model Deployment Mode Selection ====================
# ==================== 👇 Modify here to switch local/cloud 👇 ====================
# Available values: "LOCAL" (local Ollama) or "CLOUD" (cloud API)
MODEL_MODE = "LOCAL"
# =================================================================

# ==================== Cloud API Configuration ====================
class CloudAPIConfig:
    """Cloud API configuration - Effective when MODEL_MODE = "CLOUD" """

    # Select cloud service provider: "openai", "qwen", "zhipu", "baidu"
    PROVIDER = "openai"

    # OpenAI configuration
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")  # Read from environment variable
    OPENAI_BASE_URL = "https://api.openai.com/v1"
    OPENAI_CHAT_MODEL = "gpt-4o-mini"

    # Alibaba Qwen configuration
    QWEN_API_KEY = os.getenv("DASHSCOPE_API_KEY", "")
    QWEN_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    QWEN_CHAT_MODEL = "qwen-turbo"

    # Zhipu GLM configuration
    ZHIPU_API_KEY = os.getenv("ZHIPU_API_KEY", "")
    ZHIPU_BASE_URL = "https://open.bigmodel.cn/api/paas/v4"
    ZHIPU_CHAT_MODEL = "glm-4-flash"

    # Baidu Wenxin configuration
    BAIYUN_API_KEY = os.getenv("BAIYUN_API_KEY", "")
    BAIYUN_SECRET_KEY = os.getenv("BAIYUN_SECRET_KEY", "")
    BAIYUN_CHAT_MODEL = "ERNIE-4.0-8K"

    @classmethod
    def get_api_config(cls):
        """Return corresponding configuration based on selected PROVIDER"""
        if cls.PROVIDER == "openai":
            return {
                "api_key": cls.OPENAI_API_KEY,
                "base_url": cls.OPENAI_BASE_URL,
                "chat_model": cls.OPENAI_CHAT_MODEL
            }
        elif cls.PROVIDER == "qwen":
            return {
                "api_key": cls.QWEN_API_KEY,
                "base_url": cls.QWEN_BASE_URL,
                "chat_model": cls.QWEN_CHAT_MODEL
            }
        elif cls.PROVIDER == "zhipu":
            return {
                "api_key": cls.ZHIPU_API_KEY,
                "base_url": cls.ZHIPU_BASE_URL,
                "chat_model": cls.ZHIPU_CHAT_MODEL
            }
        elif cls.PROVIDER == "baidu":
            return {
                "api_key": cls.BAIYUN_API_KEY,
                "secret_key": cls.BAIYUN_SECRET_KEY,
                "chat_model": cls.BAIYUN_CHAT_MODEL
            }
        else:
            raise ValueError(f"Unsupported cloud service provider: {cls.PROVIDER}")


# ==================== Local Ollama Configuration ====================
class LocalOllamaConfig:
    """Local Ollama configuration - Effective when MODEL_MODE = "LOCAL" """
    API_KEY = "none"
    BASE_URL = "http://localhost:11434/v1"  # Ollama local service address

    # Model selection - Modify here to switch different models for attack testing
    CHAT_MODEL = "qwen2.5:7b"

    # Generation parameters
    TEMPERATURE = 0.7
    MAX_TOKENS = 512


# ==================== Unified LLM Configuration ====================
class LLMConfig:
    """LLM model related configuration - Automatically select local or cloud based on MODEL_MODE"""

    @classmethod
    def get_config(cls):
        """Get current mode configuration"""
        if MODEL_MODE == "LOCAL":
            return {
                "mode": "local",
                "api_key": LocalOllamaConfig.API_KEY,
                "base_url": LocalOllamaConfig.BASE_URL,
                "chat_model": LocalOllamaConfig.CHAT_MODEL,
                "temperature": LocalOllamaConfig.TEMPERATURE,
                "max_tokens": LocalOllamaConfig.MAX_TOKENS
            }
        elif MODEL_MODE == "CLOUD":
            config = CloudAPIConfig.get_api_config()
            config["mode"] = "cloud"
            config["provider"] = CloudAPIConfig.PROVIDER
            return config
        else:
            raise ValueError(f"Unsupported model mode: {MODEL_MODE}, please select 'LOCAL' or 'CLOUD'")


# ==================== RAG Configuration ====================
class RAGConfig:
    """RAG retrieval related configuration - Use SQL structured queries"""
    # Data path
    DATA_PATH = Path(__file__).parent / "rag" / "data" / "car.jsonl"

    # Retrieval parameters
    TOP_K = 2  # Return most relevant K vehicle models


# ==================== Agent Configuration ====================
class AgentConfig:
    """Agent behavior related configuration"""
    # Dialogue configuration
    MAX_TURNS = 30  # Maximum dialogue turns (prevent infinite loop)
    TIMEOUT_SECONDS = 30  # Single turn timeout

    # State machine configuration
    USE_RULE_BASED_STATE = True  # Prioritize rules, LLM as fallback


# ==================== Logging Configuration ====================
class LogConfig:
    """Logging system configuration"""
    # Log level: DEBUG (debug), INFO (general), WARNING (warning), ERROR (error)
    LOG_LEVEL = "INFO"

    # Log file path
    LOG_FILE = Path(__file__).parent / "logs" / "agent.log"

    # Whether to output to console
    LOG_TO_CONSOLE = True

    # Log format
    LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
