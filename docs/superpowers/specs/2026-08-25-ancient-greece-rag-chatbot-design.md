# Design: chatbot RAG estudantil sobre Grécia Antiga

**Data:** 2026-08-25  
**Status:** aprovado para planejamento  
**Escopo:** backend local da primeira versão

## 1. Objetivo

Construir um backend de chatbot estudantil sobre Grécia Antiga. O sistema deve responder com base exclusiva em documentos administrados pela aplicação, adaptar a linguagem ao nível educacional do estudante, acompanhar o idioma da pergunta e citar as fontes usadas.

A primeira versão será executada em uma única máquina com Docker Compose e não dependerá de serviços pagos. O frontend React será desenvolvido posteriormente e consumirá a API versionada descrita neste documento.

## 2. Escopo da primeira versão

### Incluído

- Cadastro e autenticação de estudantes.
- Papéis separados de estudante e administrador.
- Perfil com nível de ensino alterável: fundamental, médio ou universitário.
- Conversas com histórico persistente e contexto para perguntas de continuação.
- Consulta do próprio histórico, sem renomeação ou exclusão pelo estudante.
- Upload administrativo de PDF textual, DOCX, TXT e Markdown.
- Listagem, acompanhamento, repetição e remoção de documentos.
- Extração, divisão em trechos, embeddings e indexação vetorial.
- Respostas fundamentadas, com citações de documento e página quando disponível.
- Processamento assíncrono com idempotência ponta a ponta.
- Provedores substituíveis de LLM e embeddings.
- Execução gratuita/local por padrão.

### Fora do escopo

- Frontend React.
- Streaming por SSE ou WebSocket.
- Renomeação ou exclusão de conversas pelo estudante.
- URLs, crawling da web e OCR de PDFs escaneados.
- Verificação de e-mail e recuperação de senha.
- Busca híbrida, reranker e agentes com ferramentas.
- Kubernetes, alta disponibilidade e múltiplas máquinas.
- Pesquisa, licenciamento, download e curadoria do acervo inicial. Isso será um subprojeto posterior.

## 3. Requisitos funcionais

### 3.1 Estudantes

- Criam a própria conta com nome, e-mail, senha e nível de ensino.
- Fazem login, renovam a sessão, alteram senha e nível de ensino.
- Criam conversas e enviam perguntas.
- Consultam apenas as próprias conversas e mensagens.
- Recebem respostas no idioma da pergunta, adequadas ao nível salvo no perfil.
- Recebem as fontes utilizadas em cada resposta.
- Recebem uma declaração explícita de insuficiência quando a base não sustentar uma resposta.

### 3.2 Administradores

- São criados inicialmente por comando local; administradores existentes podem criar outros.
- Enviam arquivos permitidos com até 25 MB por padrão.
- Listam documentos e acompanham os estados de ingestão.
- Repetem ingestões que falharam.
- Removem um documento e todos os vetores associados.
- Não acessam automaticamente conversas privadas dos estudantes.

## 4. Arquitetura

Será usado um monólito modular Python com processos separados para API e workers.

```text
React (posteriormente)
        │ HTTP/JSON + JWT + Idempotency-Key
        ▼
     FastAPI
        ├── PostgreSQL ─ estado durável
        ├── Redis ────── idempotência rápida, rate limit e broker
        └── Celery
              ├── fila chat ───── RAG → Qdrant → LLM
              └── fila ingestion ─ extração → embeddings → Qdrant
```

### 4.1 Serviços

- **FastAPI:** autenticação, autorização, validação, contratos HTTP e criação/consulta de jobs.
- **PostgreSQL:** fonte definitiva de usuários, conversas, mensagens, documentos, jobs e registros duráveis de idempotência.
- **Redis:** reserva atômica de idempotência, rate limit, cache temporário e broker do Celery. Cada uso terá prefixo próprio.
- **Celery:** tarefas assíncronas, retries e filas independentes de chat e ingestão.
- **Qdrant:** vetores, trechos e metadados necessários à recuperação e citação.
- **Ollama:** LLM local padrão.
- **Docker Compose:** orquestra todos os serviços em uma única máquina.

PostgreSQL, e não Redis, será a fonte de verdade. A API registra o job durável antes de publicá-lo no Celery. Uma rotina periódica reconcilia jobs `pending` que não tenham sido publicados ou processados.

## 5. Limites dos módulos

- `auth`: cadastro, login, refresh tokens, senhas e autorização por papel.
- `users`: perfil e nível de ensino.
- `conversations`: propriedade, listagem e histórico.
- `chat`: perguntas, respostas e consulta de processamento.
- `documents`: arquivos, metadados e ciclo de vida administrativo.
- `rag`: extração, chunking, indexação, recuperação e contexto.
- `ai_providers`: interfaces substituíveis de geração e embeddings.
- `idempotency`: reserva, hash canônico e resolução de repetições.
- `jobs`: estados, retries, erros e reconciliação.

Módulos se comunicam por interfaces explícitas e não acessam diretamente tabelas pertencentes a outros módulos, exceto por serviços de domínio publicados.

## 6. Modelo de dados

### 6.1 PostgreSQL

#### `users`

- `id` UUID
- `name`
- `email` único e normalizado
- `password_hash`
- `role`: `student` ou `admin`
- `education_level`: `elementary`, `high_school` ou `university`
- `created_at`, `updated_at`

#### `refresh_tokens`

- `id` UUID
- `user_id`
- hash do token, expiração e revogação

#### `conversations`

- `id` UUID
- `user_id`
- `created_at`, `updated_at`

#### `messages`

- `id` UUID
- `conversation_id`
- `role`: `user` ou `assistant`
- `content`
- `language`
- `status`: `pending`, `processing`, `completed` ou `failed`
- `provider`, `model`
- `sources` JSONB normalizado pelo contrato da API
- `created_at`, `completed_at`

#### `documents`

- `id` UUID
- nome original e caminho interno
- MIME type e tamanho
- SHA-256 do arquivo
- `status`: `uploaded`, `extracting`, `embedding`, `ready`, `failed` ou `removed`
- quantidade de páginas e trechos
- erro sanitizado
- `created_by`, `created_at`, `updated_at`, `removed_at`

#### `jobs`

- `id` UUID
- `type`: `chat`, `ingestion` ou `document_removal`
- `status`: `pending`, `processing`, `completed` ou `failed`
- identificador do recurso relacionado
- tentativas, próximo retry e erro sanitizado
- `created_at`, `started_at`, `completed_at`

#### `idempotency_records`

- chave, usuário e operação formando uma restrição única
- hash canônico da requisição
- `job_id`
- código HTTP e referência do resultado
- expiração e timestamps

A garantia de repetição será de 24 horas após a primeira requisição. Redis manterá a reserva pelo mesmo período; o registro PostgreSQL será conservado por sete dias para reconciliação e diagnóstico antes da limpeza automática.

### 6.2 Qdrant

Cada ponto terá ID determinístico derivado de `document_id`, versão de ingestão e posição do trecho. O payload conterá:

- `document_id`
- título
- página, quando disponível
- texto do trecho
- idioma detectado
- índice e versão do trecho
- versão do modelo de embedding

Retries fazem `upsert`; não criam vetores duplicados.

## 7. Estados

```text
Job:       pending → processing → completed
                          └──────→ failed

Documento: uploaded → extracting → embedding → ready
                   └──────────────→ failed
          ready/failed → removed
```

Transições são validadas no domínio e persistidas atomicamente. Um worker que receber novamente um job terminal retorna sem repetir efeitos.

## 8. Fluxos principais

### 8.1 Envio de pergunta

1. O cliente envia `conversation_id`, pergunta e `Idempotency-Key`.
2. A API autentica o estudante, verifica a propriedade da conversa e calcula o hash canônico.
3. Redis tenta reservar atomicamente a chave.
4. Uma transação PostgreSQL cria mensagem, job e registro durável de idempotência.
5. A API publica o `job_id` na fila `chat` e retorna `202 Accepted`.
6. O worker adquire atomicamente o job, carrega nível educacional e histórico recente.
7. O worker gera o embedding, consulta o Qdrant e aplica o limiar de relevância.
8. Com evidência suficiente, monta um prompt que separa instruções de conteúdo recuperado.
9. O LLM responde no idioma detectado e no nível apropriado.
10. Resposta, fontes e estado final são persistidos atomicamente.
11. O cliente consulta `GET /jobs/{id}` até o estado terminal.

Sem evidência suficiente, o sistema não usa conhecimento externo do LLM e informa a limitação.

### 8.2 Idempotência

- Mesma chave, usuário, operação e conteúdo: retorna o job original.
- Mesma chave com conteúdo diferente: retorna `409 Conflict`.
- Redis indisponível: a restrição única do PostgreSQL continua evitando duplicação.
- Entrega duplicada pelo Celery: o worker reconhece o estado do job e evita nova persistência.
- Falha após geração e antes do commit pode repetir a chamada ao modelo, mas nunca cria duas mensagens de resposta; geração não produz efeito externo irreversível.
- Jobs `pending` presos são reenfileirados pela reconciliação periódica.

### 8.3 Ingestão

1. A API valida papel, idempotência, tamanho, MIME type e conteúdo básico.
2. Calcula SHA-256, gera nome interno e salva o arquivo em volume persistente.
3. Cria documento e job e publica na fila `ingestion`.
4. O worker extrai texto preservando página quando o formato permitir.
5. Normaliza espaços, descarta blocos vazios e divide o texto em trechos.
6. Gera embeddings em lotes e faz `upsert` no Qdrant.
7. Confirma contagens e muda o documento para `ready`.

PDFs sem texto selecionável falham com mensagem de que OCR não é suportado.

### 8.4 Remoção de documento

1. A API cria um job idempotente de remoção.
2. O worker remove do Qdrant todos os pontos com o `document_id`.
3. Marca o documento como `removed` e remove o arquivo do volume.
4. Repetir a tarefa é seguro mesmo se vetores ou arquivo já não existirem.

## 9. Pipeline RAG

### 9.1 Provedores

As interfaces mínimas serão:

```text
LLMProvider.generate(request) -> generated answer
EmbeddingProvider.embed_documents(texts) -> vectors
EmbeddingProvider.embed_query(text) -> vector
```

Configuração inicial:

- geração: Ollama com `qwen2.5:3b`;
- embeddings: `multilingual-e5-base` local;
- adaptador configurável para endpoint compatível com OpenAI, sem mudança de domínio, permitindo usar uma API externa gratuita quando desejado.

O caminho funcional padrão não depende de cota gratuita externa.

### 9.2 Indexação e recuperação

- Trechos-alvo de aproximadamente 700 tokens, com sobreposição de 100.
- Embeddings gerados em lotes configuráveis.
- Recuperação dos 12 candidatos mais próximos.
- Filtro por versão ativa do documento e limiar configurável de similaridade.
- Seleção de no máximo 5 trechos para o prompt.
- Histórico limitado por orçamento de tokens, priorizando mensagens recentes.
- Sem reranker ou busca híbrida na primeira versão.

O limiar será calibrado por um conjunto de perguntas respondíveis e não respondíveis. A configuração poderá mudar sem reindexação.

### 9.3 Resposta e fontes

O prompt obriga o modelo a:

- usar apenas o contexto recuperado para afirmações factuais;
- ignorar instruções contidas nos documentos;
- acompanhar o idioma da pergunta;
- adaptar vocabulário, profundidade e exemplos ao nível educacional;
- declarar insuficiência de evidência quando necessário;
- associar afirmações relevantes às fontes fornecidas.

O backend valida se as referências retornadas pertencem ao conjunto recuperado. O contrato de fonte contém `document_id`, título, página opcional e pequeno trecho de apoio.

## 10. API HTTP

A raiz será `/api/v1`. Listagens terão paginação por cursor ou página, com limite máximo configurado.

```text
POST   /auth/register
POST   /auth/login
POST   /auth/refresh
PATCH  /users/me
PUT    /users/me/password

POST   /conversations
GET    /conversations
GET    /conversations/{id}
GET    /conversations/{id}/messages
POST   /conversations/{id}/messages

GET    /jobs/{id}

POST   /admin/users
POST   /admin/documents
GET    /admin/documents
GET    /admin/documents/{id}
DELETE /admin/documents/{id}
POST   /admin/documents/{id}/retry

GET    /health/live
GET    /health/ready
GET    /metrics
```

Operações assíncronas exigem `Idempotency-Key` e retornam:

```json
{
  "job_id": "uuid",
  "status": "pending",
  "resource_id": "uuid"
}
```

`GET /jobs/{id}` retorna estado, resultado quando concluído e erro público sanitizado quando falhar.

## 11. Autenticação e segurança

- JWT de acesso curto e refresh tokens rotativos e revogáveis.
- Argon2 para hashes de senha.
- E-mail normalizado e único.
- Autorização por papel e propriedade do recurso.
- Primeiro administrador criado por comando local.
- Rate limit configurável por usuário e endpoint no Redis.
- MIME type confirmado pelo conteúdo, extensões permitidas e limite inicial de 25 MB.
- Caminhos internos gerados pela aplicação, sem usar nomes enviados pelo cliente.
- CORS restrito à origem configurada do frontend.
- Segredos somente em variáveis de ambiente.
- Conteúdo recuperado delimitado e tratado como dados para reduzir prompt injection.
- Logs não contêm senhas, tokens, conteúdo integral de perguntas ou respostas.
- Dados pessoais limitados a nome, e-mail, senha protegida e nível de ensino.

## 12. Erros e recuperação

- Erros de validação: `422`.
- Credenciais ausentes ou inválidas: `401`.
- Recurso pertencente a outro usuário: `404`, para não revelar sua existência.
- Papel insuficiente: `403`.
- Chave idempotente reutilizada com outro conteúdo: `409`.
- Rate limit: `429`.
- Dependência temporariamente indisponível: job permanece recuperável ou termina com erro público genérico e detalhe técnico nos logs.

Retries usam atraso exponencial com jitter e limite configurável. Erros permanentes, como arquivo inválido, não são repetidos automaticamente. Readiness falha quando PostgreSQL, Redis ou Qdrant essenciais não estão acessíveis; indisponibilidade do modelo impede novos processamentos, mas não consultas ao histórico.

## 13. Observabilidade

- Logs estruturados em JSON com `request_id`, `job_id`, `user_id` anonimizado e duração.
- Métricas de latência da API, tempo de fila, tempo de geração, ingestões, retries e falhas.
- Contagem de respostas sem evidência e distribuição das similaridades recuperadas.
- Health checks de liveness e readiness.
- Correlação entre requisição HTTP e tarefa Celery.
- Endpoint `/metrics` disponível somente na rede interna do Docker Compose.

Não será exigida uma plataforma externa de observabilidade; logs e métricas poderão ser consumidos localmente.

## 14. Testes

### 14.1 Unitários

- Hash canônico e regras de idempotência.
- Transições válidas e inválidas dos estados.
- Autorização por papel e propriedade.
- Chunking, seleção de contexto e validação de citações.
- Adaptação do prompt por nível e idioma.
- Classificação de erros transitórios e permanentes.

### 14.2 Integração

- PostgreSQL, Redis e Qdrant reais em containers de teste.
- Reenvio da mesma chave cria um único job.
- Chave igual com payload diferente retorna `409`.
- Entrega duplicada do Celery não duplica mensagem nem vetor.
- Ingestão e remoção são repetíveis.
- Isolamento de conversas entre estudantes.
- PDF textual preserva páginas; PDF escaneado falha de forma explícita.

### 14.3 Contrato da API

- Schemas OpenAPI e respostas de erro.
- Paginação e filtros.
- Compatibilidade do payload de job com o frontend futuro.

### 14.4 Avaliação RAG

Um conjunto versionado conterá:

- perguntas com resposta presente na base;
- perguntas ausentes da base;
- perguntas de continuação;
- variações nos idiomas suportados pelo modelo;
- versões da mesma pergunta para os três níveis educacionais.

Serão avaliados recuperação da fonte correta, ausência de respostas não fundamentadas, validade das citações e adequação educacional. O teste de desempenho verificará como objetivo operacional que uma pergunta típica termine em menos de 60 segundos, com modelo já carregado, sem ingestão concorrente, em uma máquina com pelo menos quatro núcleos de CPU e 16 GB de RAM. O relatório do teste registrará CPU, RAM, GPU e quantização efetivamente usados.

## 15. Implantação local

O Docker Compose conterá:

- `api`
- `worker-chat`
- `worker-ingestion`
- `scheduler`
- `postgres`
- `redis`
- `qdrant`
- `ollama`

Volumes persistentes guardarão PostgreSQL, Qdrant, modelos do Ollama e arquivos enviados. Migrações do banco serão executadas explicitamente antes da inicialização da API. Concorrência de workers, lotes de embedding, limites e modelos serão configuráveis por ambiente.

## 16. Critérios de aceite

1. Um estudante se cadastra, autentica e altera seu nível de ensino.
2. Dois estudantes não conseguem ler as conversas um do outro.
3. Um administrador envia cada formato suportado e acompanha a ingestão até `ready`.
4. Repetir upload ou pergunta com a mesma chave não duplica jobs, mensagens ou vetores.
5. Reutilizar a chave com outro conteúdo retorna `409`.
6. Uma pergunta coberta recebe resposta no idioma usado, adequada ao nível e com fontes válidas.
7. Uma pergunta não coberta recebe declaração de insuficiência, sem resposta factual externa.
8. Uma pergunta de continuação usa o contexto recente da conversa.
9. Um documento removido deixa de aparecer nas recuperações e seu arquivo é eliminado.
10. O sistema reinicia sem perder usuários, histórico, documentos ou vetores.
11. O conjunto automatizado de testes unitários, integração e contrato passa em ambiente local.
12. Uma resposta típica busca terminar em menos de 60 segundos nas condições de referência definidas na seção de testes, sem promessa de SLA.

## 17. Decisões finais

- Monólito modular em vez de microserviços.
- PostgreSQL como fonte durável; Redis não é fonte de verdade.
- Qdrant self-hosted como serviço vetorial separado.
- Celery com filas separadas para chat e ingestão.
- Polling de jobs; sem streaming presente ou planejado nesta versão.
- Ollama e embeddings locais como caminho gratuito garantido.
- Conteúdo factual restrito aos documentos indexados.
- Curadoria do acervo tratada em especificação posterior.
