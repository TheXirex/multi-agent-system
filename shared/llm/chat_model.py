from collections.abc import Callable
from typing import Any, Optional

from langchain_core.language_models.chat_models import BaseChatModel

from shared.llm.helpers import (
    ainvoke_with_fallback,
    invoke_with_fallback,
    is_transient_provider_error,
)


class _StructuredChatModel:
    """Structured-output chat runnable with optional fallback on transient provider errors."""

    def __init__(
        self,
        model: Any,
        model_name: str,
        fallback: Optional[Any] = None,
        fallback_name: Optional[str] = None,
        should_fallback: Callable[[BaseException], bool] = is_transient_provider_error,
    ) -> None:
        self._model = model
        self._model_name = model_name
        self._fallback = fallback
        self._fallback_name = fallback_name
        self._should_fallback = should_fallback

    def invoke(self, input: Any, config: Optional[Any] = None, **kwargs: Any) -> Any:
        return invoke_with_fallback(
            self._model,
            input,
            model_name=self._model_name,
            fallback=self._fallback,
            fallback_name=self._fallback_name,
            should_fallback=self._should_fallback,
            config=config,
            **kwargs,
        )

    async def ainvoke(self, input: Any, config: Optional[Any] = None, **kwargs: Any) -> Any:
        return await ainvoke_with_fallback(
            self._model,
            input,
            model_name=self._model_name,
            fallback=self._fallback,
            fallback_name=self._fallback_name,
            should_fallback=self._should_fallback,
            config=config,
            **kwargs,
        )

    def __getattr__(self, name: str) -> Any:
        return getattr(self._model, name)


class ChatModel:
    """Standard provider-agnostic chat model wrapper with optional fallback support."""

    def __init__(
        self,
        model: BaseChatModel,
        model_name: str,
        fallback: Optional[BaseChatModel] = None,
        fallback_name: Optional[str] = None,
        should_fallback: Callable[[BaseException], bool] = is_transient_provider_error,
    ) -> None:
        self._model = model
        self._model_name = model_name
        self._fallback = fallback
        self._fallback_name = fallback_name
        self._should_fallback = should_fallback

    def invoke(self, input: Any, config: Optional[Any] = None, **kwargs: Any) -> Any:
        return invoke_with_fallback(
            self._model,
            input,
            model_name=self._model_name,
            fallback=self._fallback,
            fallback_name=self._fallback_name,
            should_fallback=self._should_fallback,
            config=config,
            **kwargs,
        )

    async def ainvoke(self, input: Any, config: Optional[Any] = None, **kwargs: Any) -> Any:
        return await ainvoke_with_fallback(
            self._model,
            input,
            model_name=self._model_name,
            fallback=self._fallback,
            fallback_name=self._fallback_name,
            should_fallback=self._should_fallback,
            config=config,
            **kwargs,
        )

    def with_structured_output(self, schema: Any, **kwargs: Any) -> Any:
        primary_structured = self._model.with_structured_output(schema, **kwargs)
        fallback_structured = (
            self._fallback.with_structured_output(schema, **kwargs)
            if self._fallback is not None
            else None
        )
        return _StructuredChatModel(
            model=primary_structured,
            model_name=self._model_name,
            fallback=fallback_structured,
            fallback_name=self._fallback_name,
            should_fallback=self._should_fallback,
        )

    def __getattr__(self, name: str) -> Any:
        return getattr(self._model, name)
