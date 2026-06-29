# Planejamento de Implementação — AgenteNoticiasSegPub

## Objetivo

Reestruturar o projeto `AgenteNoticiasSegPub` para:
- Python 3.12.3
- PostgreSQL/PostGIS compartilhado via Docker
- OpenCode Zen como provedor de LLM (`deepseek-v4-flash-free`)
- Arquitetura assíncrona e eficiente

---

## 1. Infraestrutura Compartilhada

### `~/Documentos/infra_dev/docker-compose.yml`

Criação de container **PostGIS 16** compartilhado entre todos os projetos.

```yaml
services:
  postgis:
    image: postgis/postgis:16-3.4
    container_name: gdsbr_postgis
    ports:
      - "5433:5432"
    environment:
      POSTGRES_USER: gdsbr
      POSTGRES_PASSWORD: gdsbr_pass
      POSTGRES_DB: gdsbr
    volumes:
      - postgis_data:/var/lib/postgresql/data
    networks:
      - gdsbr_network
    restart: unless-stopped
```

**Uso**: `docker compose -f ~/Documentos/infra_dev/docker-compose.yml up -d`

**Para criar databases adicionais para outros projetos**:
```bash
docker exec -it gdsbr_postgis psql -U gdsbr -c "CREATE DATABASE nome_do_projeto;"
```

---

## 2. Migração Python 3.12.3

| Arquivo | Mudança |
|---|---|
| `Dockerfile` (frontend) | `python:3.10-slim` → `python:3.12-slim` |
| `backend/Dockerfile` | `python:3.10-slim` → `python:3.12-slim` |
| `.github/workflows/ci.yml` | Versão 3.10 → 3.12, actions v3 → v5 |
| `.github/workflows/schedule_test.yml` | Versão 3.10 → 3.12, actions v4 → v5 |
| `render.yaml` | `PYTHON_VERSION: 3.10.0` → `3.12.3` |

Python 3.12.3 já disponível no sistema (`pyenv`).

---

## 3. OpenCode Zen (LLM Provider)

### Substituição: Groq + Gemini → OpenCode Zen

| Item | Antes | Depois |
|---|---|---|
| Provider | Groq (Llama 3.3) + Google Gemini | OpenCode Zen |
| Modelo | `llama-3.3-70b-versatile` | `deepseek-v4-flash-free` |
| API | `api.groq.com` | `opencode.ai/zen/v1` |
| SDK | `groq` + `google-genai` | `openai` |
| Fallback | Gemini | Retry com backoff exponencial |

### Arquivo alterado: `backend/agent.py`

- Remove `Groq`, `RateLimitError`, `google.genai`
- Adiciona `openai.OpenAI`
- Mantém `DDGS` para busca de notícias
- Implementa retry automático (3 tentativas com backoff exponencial)
- Tool calling preservado (função `buscar_noticias_seguranca_df`)

### Variáveis de ambiente:

```
ZEN_API_KEY=          # Obrigatória
ZEN_MODEL=deepseek-v4-flash-free
ZEN_BASE_URL=https://opencode.ai/zen/v1
ZEN_MAX_RETRIES=3
ZEN_TIMEOUT=60
```

---

## 4. Banco de Dados: SQLite → PostgreSQL + SQLAlchemy Async

### Mudanças arquiteturais

| Característica | Antes | Depois |
|---|---|---|
| ORM | Nenhum (SQLite raw) | SQLAlchemy 2.0 async |
| Driver | `sqlite3` | `asyncpg` (PG) / `aiosqlite` (SQLite) |
| Async | ❌ Síncrono | ✅ Async/await |
| Pool de conexões | ❌ | ✅ (SQLAlchemy engine) |
| PostGIS | ❌ | ✅ (coluna `location Geometry`) |

### Fallback inteligente

- `DATABASE_URL` define qual banco usar
- Padrão: `sqlite+aiosqlite:///./data/historico_noticias.db` (dev)
- Opcional: `postgresql+asyncpg://gdsbr:gdsbr_pass@localhost:5433/gdsbr`
- `USE_POSTGIS=true` para ativar coluna geoespacial

### Arquivos alterados:

- `backend/database.py` — reescrito com SQLAlchemy async
- `backend/models.py` — adicionado `model_config` para Pydantic v2
- `backend/main.py` — funções de DB agora são `async`

---

## 5. Async Fetchers

### `backend/fetchers.py`

- Todos os métodos convertidos para `async`
- `httpx.AsyncClient` em vez de `httpx.Client`
- `asyncio.to_thread` para chamadas bloqueantes (feedparser, DDGS, NewsAPI)
- `asyncio.gather` para paralelizar as 4 fontes de notícias

---

## 6. Melhorias de Arquitetura

### 🔐 Segurança

- **Validação de env vars no startup**: `APP_API_KEY` e `ZEN_API_KEY` são obrigatórias
- **Falha rápida** (`RuntimeError`) se variáveis críticas ausentes
- Removido fallbox `insecure_dev_key` — a API key é exigida

### ⚡ Performance

- Fetchers assíncronos paralelizados com `asyncio.gather`
- Cache Redis preservado com fallback (circuit breaker)
- Pool de conexões SQLAlchemy

### 🐛 Bug corrigido

- `backend/agent.py:76` — variável `prompt` indefinida em `get_gemini_response` (função removida na reescrita)

### 📋 Logging

- `LOG_LEVEL` configurável via env
- Handler SQLite removido (logs agora vão para arquivo + console)
- Formato JSON em produção

---

## 7. Dependências

### Adicionadas:
- `openai` — SDK OpenCode Zen
- `sqlalchemy[asyncio]` — ORM async
- `asyncpg` — driver PostgreSQL
- `geoalchemy2` — suporte PostGIS

### Removidas:
- `groq` — substituído por `openai`
- `google-genai` — substituído por `openai`
- `pandas` — não utilizado no código
- `pydantic-settings` — não utilizado

### Corrigido:
- `httpx` duplicado (linhas 8 e 21) → agora aparece uma vez

---

## 8. Testes

### Atualizações:

| Arquivo | Mudança |
|---|---|
| `tests/test_agent_mock.py` | Mocks de Groq → OpenAI/OpenCode Zen |
| `tests/test_api.py` | Testes async, `ZEN_API_KEY` no env |
| `tests/test_core_logic.py` | Testes async, Pydantic v2 (`model_dump`) |
| `tests/test_scheduler.py` | `AsyncMock` para `fetch_all` |

---

## 9. Pendências para o Usuário

Antes de executar o projeto, é necessário:

### 🔑 API Keys

1. **OpenCode Zen**: Criar conta em https://opencode.ai/zen, gerar `ZEN_API_KEY`
2. **APP_API_KEY**: Definir uma senha forte para autenticação entre frontend e backend
3. **NEWS_API_KEY** (opcional): Chave do NewsAPI.org

### 📁 Arquivos de Configuração

Criar na raiz do projeto:

**`.env`**:
```env
ZEN_API_KEY=sk-...
APP_API_KEY=senha_forte_aqui
NEWS_API_KEY=...
```

**`auth_config.yaml`** (usuários do Streamlit):
```yaml
credentials:
  usernames:
    admin:
      name: Administrador
      password: <hash_bcrypt>
cookie:
  name: agente_segpub
  key: <chave_aleatoria>
  expiry_days: 7
```

### 🐳 Docker

```bash
# 1. Iniciar PostGIS compartilhado
docker compose -f ~/Documentos/infra_dev/docker-compose.yml up -d

# 2. Iniciar o projeto
docker compose up --build
```

### 💻 Desenvolvimento Local

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install aiosqlite  # para SQLite local
uvicorn backend.main:app --reload
```

---

## 10. Como Reverter

### Via Git (recomendado)

```bash
git reset --hard origin/main
```

### Via re-clone

```bash
cd /home/phmcasimiro/Documentos/vibecode
rm -rf AgenteNoticiasSegPub
git clone https://github.com/phmcasimiro/AgenteNoticiasSegPub.git
```
