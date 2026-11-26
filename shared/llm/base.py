from abc import ABC, abstractmethod
from typing import Any, Optional

from langchain_core.language_models.chat_models import BaseChatModel

from shared.llm.helpers import extract_text_from_message_content

__all__ = ["BaseLLM", "extract_text_from_message_content"]


class BaseLLM(ABC):
    """Abstract base interface for LLM client implementations providing LangChain chat model integration."""

    @abstractmethod
    def get_chat_model(self) -> BaseChatModel:
        """Retrieves the underlying LangChain BaseChatModel instance."""
        pass

    @abstractmethod
    def generate(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        **kwargs: Any,
    ) -> str:
        """Generates text completion based on the given prompt and optional system instruction."""
        pass
