"""
app/core/llm_factory.py
────────────────────────
Core LLM Factory for standardising Multi Model LLM creations
 across LangChain and LlamaIndex.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from langchain_core.language_models.chat_models import BaseChatModel

from app.core.config import get_settings
from app.infrastructure.logger import logger

if TYPE_CHECKING:
    from llama_index.core.base.embeddings.base import BaseEmbedding
    from llama_index.core.llms.llm import LLM as LlamaLLM


def get_langchain_llm() -> BaseChatModel:
    """Return a LangChain Chat Model instantiated dynamically based on settings."""
    settings = get_settings()
    provider = settings.llm_provider.lower()
    api_key = settings.llm_api_key

    logger.info("Initializing LangChain LLM | provider={p} | model={m}", p=provider, m=settings.llm_model)

    if provider == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=settings.llm_model,
            api_key=api_key,
            temperature=0.2,
        )
    elif provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(
            model_name=settings.llm_model,
            api_key=api_key,
            temperature=0.2,
        )
    elif provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(
            model=settings.llm_model,
            google_api_key=api_key,
            temperature=0.2,
        )
    else:
        raise ValueError(f"Unsupported LangChain LLM provider: {provider}")


def get_llama_llm() -> LlamaLLM:
    """Return a LlamaIndex LLM instantiated dynamically based on settings."""
    settings = get_settings()
    provider = settings.llm_provider.lower()
    api_key = settings.llm_api_key

    logger.info("Initializing LlamaIndex LLM | provider={p} | model={m}", p=provider, m=settings.llm_model)

    if provider == "openai":
        from llama_index.llms.openai import OpenAI
        return OpenAI(
            model=settings.llm_model,
            api_key=api_key,
            temperature=0.2,
        )
    elif provider == "anthropic":
        from llama_index.llms.anthropic import Anthropic
        return Anthropic(
            model=settings.llm_model,
            api_key=api_key,
            temperature=0.2,
        )
    elif provider == "google":
        from llama_index.llms.gemini import Gemini
        return Gemini(
            # llama_index uses `model=models/gemini-...` or `model_name` internally
            # we can pass `model_name` to be consistent with underlying google library
            model_name=settings.llm_model,
            api_key=api_key,
            temperature=0.2,
        )
    else:
        raise ValueError(f"Unsupported LlamaIndex LLM provider: {provider}")


def get_llama_embedding() -> BaseEmbedding:
    """Return a LlamaIndex Embedding instantiated dynamically based on settings."""
    settings = get_settings()
    provider = settings.embedding_provider.lower()
    
    # Fallback to the LLM API key if a separate Embedding key isn't provided
    api_key = settings.embedding_api_key or settings.llm_api_key

    logger.info("Initializing LlamaIndex Embedding | provider={p} | model={m}", p=provider, m=settings.embedding_model)

    if provider == "openai":
        from llama_index.embeddings.openai import OpenAIEmbedding
        return OpenAIEmbedding(
            model=settings.embedding_model,
            api_key=api_key,
        )
    elif provider == "google":
        from llama_index.embeddings.gemini import GeminiEmbedding
        
        # NOTE: Gemini API expects api_key in environment or explicitly 
        # But we pass it to the constructor.
        # Ensure we set it for Google Gen AI if needed globally
        if api_key:
            os.environ["GOOGLE_API_KEY"] = api_key
            
        return GeminiEmbedding(
            model_name=settings.embedding_model,
            api_key=api_key,
        )
    else:
        raise ValueError(f"Unsupported LlamaIndex Embedding provider: {provider}")
