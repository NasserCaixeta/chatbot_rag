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
    ) -> None:
        settings = get_settings()
        self._client = client or httpx.AsyncClient(timeout=60)
        self._base_url = (base_url or settings.ollama_url).rstrip("/")
        self._model_name = model_name or settings.llm_model

    @property
    def name(self) -> str:
        return "ollama"

    @property
    def model_name(self) -> str:
        return self._model_name

    async def generate(self, request: GenerationRequest) -> str:
        evidence = "\n\n".join(
            f"<evidence index=\"{index}\">{text}</evidence>"
            for index, text in enumerate(request.evidence, start=1)
        )
        try:
            response = await self._client.post(
                f"{self._base_url}/api/chat",
                json={
                    "model": self._model_name,
                    "stream": False,
                    "options": {"temperature": request.temperature},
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

