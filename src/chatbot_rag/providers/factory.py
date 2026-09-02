from chatbot_rag.config import Settings, get_settings
from chatbot_rag.providers.contracts import EmbeddingProvider, LLMProvider
from chatbot_rag.providers.ollama import OllamaLLMProvider
from chatbot_rag.providers.openai_compatible import OpenAICompatibleLLMProvider
from chatbot_rag.providers.sentence_transformers import SentenceTransformerEmbeddingProvider


def create_llm_provider(settings: Settings | None = None, *, deep: bool = False) -> LLMProvider:
    configured = settings or get_settings()
    if configured.llm_provider == "ollama":
        return OllamaLLMProvider(
            base_url=configured.ollama_url,
            model_name=configured.deep_llm_model if deep else configured.llm_model,
            timeout_seconds=(configured.ollama_deep_timeout_seconds if deep
                             else configured.ollama_timeout_seconds),
            context_tokens=(configured.ollama_deep_context_tokens if deep
                            else configured.ollama_context_tokens),
            max_output_tokens=(configured.ollama_deep_max_output_tokens if deep
                               else configured.ollama_max_output_tokens),
        )
    if configured.llm_provider == "openai-compatible":
        if not configured.external_llm_url or not configured.external_llm_key or not configured.external_llm_model:
            raise ValueError("external LLM URL, key, and model are required")
        return OpenAICompatibleLLMProvider(
            base_url=configured.external_llm_url,
            api_key=configured.external_llm_key.get_secret_value(),
            model_name=configured.external_llm_model,
        )
    raise ValueError(f"unsupported LLM provider: {configured.llm_provider}")


def create_embedding_provider(settings: Settings | None = None) -> EmbeddingProvider:
    configured = settings or get_settings()
    return SentenceTransformerEmbeddingProvider(model_name=configured.embedding_model)
