import logging
import os
from typing import Any, List, Optional
import warnings

from google.genai.errors import APIError
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from shared.llm.base import BaseLLM
from shared.llm.chat_model import ChatModel
from shared.llm.constants import (
    FALLBACK_MAX_ATTEMPTS,
    LLM_REQUEST_TIMEOUT_SECONDS,
    PRIMARY_MAX_ATTEMPTS,
    TRANSIENT_HTTP_STATUS_CODES,
)
from shared.llm.helpers import (
    extract_text_from_message_content,
    is_transient_provider_error,
    iter_exception_chain,
)

logging.getLogger("google_genai.models").setLevel(logging.WARNING)
warnings.filterwarnings("ignore", category=UserWarning, module="langchain_google_genai")


def is_gemini_transient_error(exc: BaseException) -> bool:
    """Checks whether an exception from Gemini / LangChain carries a transient HTTP status code."""
    for current in iter_exception_chain(exc):
        if isinstance(current, APIError):
            return current.code in TRANSIENT_HTTP_STATUS_CODES
    return is_transient_provider_error(exc, status_codes=TRANSIENT_HTTP_STATUS_CODES)


class GeminiLLM(BaseLLM):
    """Gemini LLM client implementation using LangChain ChatGoogleGenerativeAI with automatic fallback."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        fallback_model_name: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> None:
        """Initializes the Gemini LLM client wrapper with an optional fallback model for transient API errors."""
        resolved_key = api_key or os.getenv("LLM_API_KEY") or os.getenv("GEMINI_API_KEY")
        if not resolved_key:
            raise ValueError("LLM API key must be provided or set in LLM_API_KEY environment variable.")

        default_model = os.getenv("LLM_MODEL", "gemini-3.5-flash-lite")
        self.model_name = model_name or default_model
        resolved_fallback = fallback_model_name or default_model
        self.fallback_model_name = resolved_fallback if resolved_fallback != self.model_name else None

        raw_temp = os.getenv("LLM_TEMPERATURE")
        self.temperature = (
            temperature if temperature is not None else (float(raw_temp) if raw_temp is not None else 0.0)
        )

        primary_chat_model = ChatGoogleGenerativeAI(
            model=self.model_name,
            google_api_key=resolved_key,
            temperature=self.temperature,
            timeout=LLM_REQUEST_TIMEOUT_SECONDS,
            max_retries=PRIMARY_MAX_ATTEMPTS,
        )

        fallback_chat_model: Optional[ChatGoogleGenerativeAI] = None
        if self.fallback_model_name:
            fallback_chat_model = ChatGoogleGenerativeAI(
                model=self.fallback_model_name,
                google_api_key=resolved_key,
                temperature=self.temperature,
                timeout=LLM_REQUEST_TIMEOUT_SECONDS,
                max_retries=FALLBACK_MAX_ATTEMPTS,
            )

        self.chat_model: Any = ChatModel(
            model=primary_chat_model,
            model_name=self.model_name,
            fallback=fallback_chat_model,
            fallback_name=self.fallback_model_name,
            should_fallback=is_gemini_transient_error,
        )

    def get_chat_model(self) -> BaseChatModel:
        """Retrieves the underlying LangChain chat model (with fallback wrapper if configured)."""
        return self.chat_model

    def generate(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        **kwargs: Any,
    ) -> str:
        """Generates text completion using the LangChain chat model."""
        messages: List[BaseMessage] = []
        if system_instruction:
            messages.append(SystemMessage(content=system_instruction))
        messages.append(HumanMessage(content=prompt))

        response = self.chat_model.invoke(messages, **kwargs)
        return extract_text_from_message_content(response.content)
