import httpx

from chatbot_rag.providers.contracts import GenerationRequest, ProviderUnavailable


class OpenAICompatibleLLMProvider:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model_name: str,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._model_name = model_name
        self._client = client or httpx.AsyncClient(timeout=60)

    @property
    def name(self) -> str:
        return "openai-compatible"

    @property
    def model_name(self) -> str:
        return self._model_name

    async def generate(self, request: GenerationRequest) -> str:
        evidence = "\n\n".join(request.evidence)
        try:
            response = await self._client.post(
                f"{self._base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={
                    "model": self._model_name,
                    "temperature": request.temperature,
                    "messages": [
                        {"role": "system", "content": request.system},
                        {"role": "user", "content": f"{evidence}\n\nQuestion: {request.question}"},
                    ],
                },
            )
            response.raise_for_status()
            return str(response.json()["choices"][0]["message"]["content"])
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as error:
            raise ProviderUnavailable("external language model is unavailable") from error

