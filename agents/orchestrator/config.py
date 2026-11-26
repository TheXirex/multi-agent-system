from functools import lru_cache
import os
import sys
from typing import Dict, List, Optional
from dotenv import load_dotenv
from pydantic import AliasChoices, BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()


class MCPServerConfig(BaseModel):
    """
    Configuration specification for an external MCP server process.
    """

    name: str
    command: str = Field(default_factory=lambda: sys.executable)
    args: List[str] = Field(default_factory=lambda: ["-m", "agents.db_agent.mcp_server"])
    env: Optional[Dict[str, str]] = None
    enabled: bool = True


class OrchestratorSettings(BaseSettings):
    """
    Settings configuration for the Orchestrator agent and its MCP client connections.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_provider: str = Field(default="gemini", validation_alias="LLM_PROVIDER")
    llm_model: str = Field(
        default="gemini-3.5-flash-lite",
        validation_alias=AliasChoices("ORCHESTRATOR_LLM_MODEL", "LLM_MODEL"),
    )
    llm_fallback_model: str = Field(
        default="gemini-3.5-flash-lite",
        validation_alias=AliasChoices("LLM_FALLBACK_MODEL", "LLM_MODEL"),
    )
    llm_api_key: str = Field(default="", validation_alias="LLM_API_KEY")
    llm_temperature: float = Field(default=0.0, validation_alias="LLM_TEMPERATURE")

    db_agent_module: str = os.getenv("DB_AGENT_MCP_MODULE", "agents.db_agent.mcp_server")
    ml_agent_module: str = os.getenv("ML_AGENT_MCP_MODULE", "agents.ml_agent.mcp_server")


@lru_cache(maxsize=1)
def get_orchestrator_settings() -> OrchestratorSettings:
    """Retrieves and caches the OrchestratorSettings configuration instance."""
    return OrchestratorSettings()
