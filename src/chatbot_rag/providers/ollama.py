import httpx

from chatbot_rag.config import get_settings
from chatbot_rag.providers.contracts import GenerationRequest, ProviderUnavailable


class OllamaLLMProvider:
    def __init__(
        self,
        *,
        client: httpx.AsyncClient | None = None,
        base_url: str | None = None,
        model_name: str | None = None,
        timeout_seconds: int | None = None,
        context_tokens: int | None = None,
        max_output_tokens: int | None = None,
    ) -> None:
        settings = get_settings()
        self._client = client or httpx.AsyncClient(
            timeout=timeout_seconds or settings.ollama_timeout_seconds
        )
        self._base_url = (base_url or settings.ollama_url).rstrip("/")
        self._model_name = model_name or settings.llm_model
        self._context_tokens = context_tokens or settings.ollama_context_tokens
        self._max_output_tokens = max_output_tokens or settings.ollama_max_output_tokens

    @property
    def name(self) -> str:
        return "ollama"

    @property
    def model_name(self) -> str:
        return self._model_name

    async def generate(self, request: GenerationRequest) -> str:
        evidence = "\n\n".join(f"<evidence>{text}</evidence>" for text in request.evidence)
        try:
            response = await self._client.post(
                f"{self._base_url}/api/chat",
                json={
                    "model": self._model_name,
                    "stream": False,
                    "keep_alive": "30m",
                    "options": {
                        "temperature": request.temperature,
                        "num_ctx": self._context_tokens,
                        "num_predict": self._max_output_tokens,
                    },
                    "messages": [
                        {"role": "system", "content": request.system},
                        {"role": "user", "content": f"{evidence}\n\nQuestion: {request.question}"},
                    ],
                },
            )
            response.raise_for_status()
            return str(response.json()["message"]["content"])
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
            raise ProviderUnavailable("local language model is unavailable") from error
