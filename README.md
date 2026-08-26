# Chatbot estudantil RAG — Grécia Antiga

Backend em FastAPI para perguntas estudantis fundamentadas em documentos sobre a Grécia Antiga.
A arquitetura de escrita é `API → Redis → Celery → PostgreSQL`, com idempotência durável no
PostgreSQL e cache/coordenação no Redis. O Qdrant armazena vetores; Ollama fornece o modelo local.
O frontend React será um projeto separado.

## Requisitos

- Docker com Compose;
- 4 núcleos de CPU e 16 GB de RAM recomendados para o modelo local;
- `uv` e Python 3.12 apenas para executar testes diretamente no host.

## Subida local

```bash
cp .env.example .env
docker compose up -d --build
docker compose exec api alembic upgrade head
docker compose exec ollama ollama pull qwen2.5:3b
docker compose exec api python scripts/create_admin.py
```

Confira a aplicação em `http://localhost:8000/api/v1/health/ready` e a documentação OpenAPI em
`http://localhost:8000/docs`. O modelo é baixado uma única vez no volume `ollama_data`.

Atalhos equivalentes: `make setup`, `make up`, `make migrate` e `make admin`. Para encerrar sem
apagar dados, execute `make down`. Não use `docker compose down -v` se quiser preservar a base.

## Uso da API

Registre estudantes em `POST /api/v1/auth/register`; o primeiro administrador é criado somente pelo
comando local acima. Depois do login, envie arquivos em `POST /api/v1/admin/documents`, crie uma
conversa e envie perguntas. Uploads, perguntas, remoções e retries exigem o header
`Idempotency-Key`. A criação retorna `202` e um `job_id`; consulte `GET /api/v1/jobs/{job_id}` até o
estado ser `completed` ou `failed`.

Uploads aceitos: `.md`, `.txt`, `.pdf` textual e `.docx`, até 25 MB por padrão. PDF escaneado sem
texto falha explicitamente; OCR não faz parte deste MVP. O histórico é persistente e somente para
consulta — não há renomeação nem exclusão de conversas.

## Processamento e provedores

O Compose mantém workers separados: fila `chat` para geração e fila `ingestion` para extração,
embeddings, indexação e remoção. O scheduler reconcilia jobs interrompidos. A configuração padrão é
Ollama com `qwen2.5:3b` e embeddings multilíngues locais. A interface de provider permite trocar o
LLM por um endpoint OpenAI-compatible com as variáveis `RAG_EXTERNAL_LLM_*`, sem mudar o pipeline.
Cada worker usa concorrência 1 por padrão para caber no limite de memória comum do Docker Desktop
em MacBooks; aumente somente depois de medir RAM e latência.
O primeiro processamento baixa o modelo de embeddings; o cache persiste no volume `model_cache`.

Não há streaming: o cliente acompanha o job. A meta de uma resposta típica, com modelo já aquecido,
é menos de 60 segundos no hardware recomendado; isso é uma meta operacional, não uma garantia.
Para medir, aqueça o modelo com uma pergunta, execute novamente o mesmo fluxo e registre o tempo
entre o `202` e `completed`, junto com CPU, RAM, GPU e quantização usados.

## Testes e avaliação

Com PostgreSQL, Redis e Qdrant do Compose acessíveis pelas portas locais:

```bash
make test
make test-integration
make evaluate
make lint
```

O cenário end-to-end usa providers determinísticos, mas PostgreSQL, Redis, Qdrant, upload,
chunking, persistência, recuperação e citações reais. Assim a CI não depende de downloads grandes
nem da variabilidade do LLM. O conjunto versionado em `tests/evaluation/cases.json` cobre português,
inglês, três níveis educacionais, continuação e perguntas sem evidência. A avaliação humana com o
Ollama deve verificar os termos, a fonte esperada e a recusa nos casos cujo `expected_source` é
`null`.

## Operação, métricas e backup

- Liveness: `/api/v1/health/live`.
- Readiness: `/api/v1/health/ready` verifica PostgreSQL, Redis e Qdrant.
- Métricas Prometheus: `/metrics`, restritas a endereços de rede privada.
- Logs: JSON com `request_id`, rota, status e duração; conteúdo de perguntas/respostas e segredos é
  redigido.

Faça backup lógico do PostgreSQL com `docker compose exec postgres pg_dump -U rag -d rag`, e copie
regularmente os volumes `qdrant_data`, `uploads` e `ollama_data` usando a política de backup da sua
instalação Docker. O `model_cache` pode ser recriado por download e não precisa de backup. Restaure
PostgreSQL e Qdrant de um mesmo ponto no tempo. Antes de atualizar,
guarde também `.env` em um cofre seguro, nunca no Git.
