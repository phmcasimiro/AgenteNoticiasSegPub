# Agente de Notícias — Segurança Pública DF

> **Sistema de monitoramento e notificação de notícias sobre Segurança Pública no Distrito Federal.**
> Fonte exclusiva: [Metrópoles RSS](https://www.metropoles.com/feed). Alertas automáticos por e-mail.

![Status](https://img.shields.io/badge/Status-Production-green)
![Python](https://img.shields.io/badge/Python-3.12%2B-blue)
![Docker](https://img.shields.io/badge/Docker-Enabled-blue)

---

## Sumário

- [Arquitetura](#arquitetura)
- [Fluxo de Dados](#fluxo-de-dados)
- [Endpoints](#endpoints)
- [Tecnologias](#tecnologias)
- [Pré-requisitos](#pré-requisitos)
- [Ativação e Recarregamento do Ecossistema](#ativação-e-recarregamento-do-ecossistema)
- [Execução Local](#execução-local)
- [Execução com Docker](#execução-com-docker)
- [Variáveis de Ambiente](#variáveis-de-ambiente)
- [Autenticação](#autenticação)
- [Estrutura do Projeto](#estrutura-do-projeto)
- [Testes](#testes)

---

## Arquitetura

```
┌─────────────────────────────────────────────────────────┐
│                   app.py  (Streamlit)                   │
│  ┌─────────────────┬─────────────────┬───────────────┐  │
│  │  Investigar 🔎  │    PCDF 🚔      │  Histórico 📋  │  │
│  └────────┬────────┴────────┬────────┴───────┬───────┘  │
└───────────┼─────────────────┼────────────────┼──────────┘
            │                 │                │
            ▼                 ▼                ▼
     GET /news          GET /pesquisar    GET /history
     ?q=<termo>              -pcdf         ?q=<termo>
            │                 │                │
            │                 ▼                │
            │    buscar_e_notificar_pcdf()      │
            │    ├── fetch RSS (Metrópoles)     │
            │    ├── check_existing_ids()       │
            │    ├── save_to_db(novas)          │
            │    ├── Redis cache  TTL 600 s     │
            │    └── enviar_alerta_pcdf()       │
            │         └─→ SMTP Gmail            │
            │                 │                │
            └────────┬────────┘                │
                     ▼                         │
           Resposta JSON (NewsItem)  ←─────────┘
           título · fonte · snippet · link · data
```

```
┌──────────────────────────────────────────┐
│         Scheduler  (APScheduler)         │
│                                          │
│   09 h ──┐                              │
│   13 h ──┼──► buscar_e_notificar_pcdf() │
│   19 h ──┘                              │
└──────────────────────────────────────────┘
```

### Fluxo de Dados — Resumo

**Busca interativa (`/news` · `/pesquisar-pcdf` · `/history`)**

1. **Streamlit** recebe a ação do usuário e dispara a requisição HTTP ao backend (FastAPI), passando a chave de API no cabeçalho `X-API-Key`.
2. **Redis cache** é consultado primeiro — se houver hit, retorna imediatamente o JSON cacheado.
3. **Fetch RSS** — `feedparser` coleta os artigos do feed do Metrópoles e filtra por termo/frase exata.
4. **Deduplicação** — cada URL é hasheada (SHA-256); duplicatas intra-resultado são descartadas.
5. **`check_existing_ids()`** — classifica os artigos filtrados em *novas* (ausentes no banco) e *antigas* (já conhecidas).
6. **`save_to_db(novas)`** — persiste somente os artigos novos via SQLAlchemy async (PostgreSQL ou SQLite).
7. **`enviar_alerta_pcdf()`** — se houver pelo menos 1 artigo novo, envia e-mail SMTP via Gmail com as notícias separadas em "Recentes" e "Anteriores".
8. **Redis `SETEX`** — armazena o resultado por 600 s (TTL).
9. **Resposta JSON** — `List[NewsItem]` (título, fonte, snippet, link, data) retornado ao Streamlit e exibido como cartões expansíveis.

**Scheduler (autônomo)**

1. **APScheduler** dispara `buscar_e_notificar_pcdf()` nos horários fixos (09 h, 13 h e 19 h).
2. Executa exatamente o mesmo fluxo acima (passos 2–8), sem intervenção do usuário.
3. O e-mail só é disparado se houver artigos **novos em relação ao banco** — nunca repete notificações.

---

## Fluxo de Dados

O sistema opera em **3 níveis** para cada requisição:

### `GET /news?q=<termo>` — Busca Livre

```
1. Redis cache? ──> Hit? ──> Retorna cached
        │ Miss
2. Fetch Metrópoles RSS
3. Filtra entries por termo (frases exatas entre aspas, AND entre palavras soltas)
4. Deduplica intra-resultado (hash SHA-256 da URL)
5. save_to_db (só itens novos)
6. Redis setex TTL 600s
7. Retorna JSON
```

### `GET /pesquisar-pcdf` — Busca PCDF (com e-mail)

```
1. Redis cache? ──> Hit? ──> Retorna cached
        │ Miss
2. Fetch Metrópoles RSS
3. Filtra entries por "PCDF" (frase exata) ou "Polícia Civil do Distrito Federal" (frase exata)
4. Deduplica intra-resultado (hash SHA-256 da URL)
5. check_existing_ids() → classifica em novas vs antigas
6. save_to_db(novas)
7. enviar_alerta_pcdf(novas, antigas) → e-mail (só se houver novas)
8. Redis setex TTL 600s
9. Retorna JSON
```

### Scheduler (09h, 13h, 19h)

Executa o mesmo fluxo do `/pesquisar-pcdf` automaticamente. O e-mail só é disparado se houver **pelo menos 1 notícia nova** em relação ao banco.

---

## Endpoints

Todas as rotas protegidas por `X-API-Key` (exceto `/`, `/docs`, `/openapi.json`).

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/` | Health check |
| `GET` | `/news?q=termo&q=termo2` | Busca no Metrópoles (múltiplos termos aceitos) |
| `GET` | `/pesquisar-pcdf` | Busca PCDF + e-mail automático |
| `GET` | `/history?q=termo` | Consulta somente o banco (histórico) |

### `GET /news?q=...`

```bash
curl -H "X-API-Key: sua_chave" "http://localhost:8001/news?q=PCDF&q=Ceil%C3%A2ndia"
```

**Resposta:** `List[NewsItem]` — `id`, `title`, `url`, `publishedAt`, `source`, `snippet`, `language`.

### `GET /pesquisar-pcdf`

```bash
curl -H "X-API-Key: sua_chave" "http://localhost:8001/pesquisar-pcdf"
```

**Resposta:** `List[NewsItem]` — resultados da busca por `"PCDF"` e `"Polícia Civil do Distrito Federal"` (frases exatas). Dispara e-mail se houver novidades.

---

### Sintaxe de Busca

Tanto o `GET /news` quanto o campo de busca "Investigar 🔎" suportam a seguinte sintaxe:

| Entrada | Comportamento | Exemplo de match |
|---|---|---|
| `PCDF` | Todas as palavras devem aparecer no texto (AND) | Artigos com "pcdf" |
| `Crimes Ceilândia` | "crimes" **e** "ceilândia" presentes (qualquer ordem) | Artigos com ambas as palavras |
| `"Polícia Civil"` | Frase exata na ordem especificada | Só artigos com "polícia civil" exatamente nessa sequência |
| `"Operação" Polícia` | Frase exata "operação" + palavra "polícia" em qualquer lugar | Artigos com "operação" e "polícia" |
| `"PCDF" "Polícia Civil"` | Ambas as frases exatas | Artigos com ambas as frases |

**Regras:**
- **Aspas `"..."`**: a frase entre aspas deve aparecer **exatamente na ordem** no texto
- **Palavras soltas**: cada palavra deve aparecer no texto, em **qualquer ordem** (AND implícito)
- Os dois modos podem ser combinados livremente

### `GET /history?q=...`

```bash
curl -H "X-API-Key: sua_chave" "http://localhost:8001/history?q=segurança"
```

**Resposta:** `List[NewsItem]` — somente dados já salvos no banco (sem fetch externo).

### E-mail de Alerta

```
De: phmcasimiro@gmail.com
Para: phmcasimiro.pcdf@gmail.com
Assunto: 🔔 Alerta PCDF — N nova(s) notícia(s)

Conteúdo:
  🆕 Notícias Recentes (N)    ← itens que não estavam no DB
  📂 Notícias Anteriores (M)  ← itens já conhecidos
```

> O e-mail **só é enviado** se houver pelo menos 1 notícia nova. Configuração SMTP via variáveis de ambiente.

---

## Tecnologias

| Camada | Tecnologia | Versão |
|---|---|---|
| Linguagem | Python | 3.12 |
| Frontend | Streamlit | 1.58 |
| Backend | FastAPI + Uvicorn | — |
| ORM | SQLAlchemy (async) | 2.0 |
| Banco | PostgreSQL + PostGIS | 16 |
| Cache | Redis | 7 |
| RSS | feedparser | — |
| E-mail | smtplib (stdlib) | — |
| Scheduler | APScheduler (AsyncIO) | — |
| Container | Docker + Docker Compose | — |
| Testes | Pytest + Ruff | — |

---

## Pré-requisitos

- Python 3.12+
- Docker + Docker Compose (para Redis e PostGIS)
- Conta Gmail com [Senha de App](https://myaccount.google.com/apppasswords) para envio de e-mail

---

## Ativação e Recarregamento do Ecossistema

### Primeira ativação

```bash
# 1. Clonar e entrar no diretório
git clone <repo>
cd AgenteNoticiasSegPub

# 2. Ambiente virtual
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 3. Configurar ambiente
cp .env.example .env
# Preencher: APP_API_KEY, SMTP_USER, SMTP_PASS

# 4. Autenticação do frontend
python generate_keys.py        # gerar hash bcrypt
# Colar o hash em auth_config.yaml

# 5. Infraestrutura (Redis)
docker run -d -p 6379:6379 --name agent_redis redis:7-alpine

# 6. Iniciar
uvicorn backend.main:app --reload --port 8001   # terminal 1
streamlit run app.py                             # terminal 2
```

Acessar: http://localhost:8501

### Reiniciar após mudanças

```bash
# Se alterou código do backend:
# O --reload do uvicorn recarrega automaticamente.
# Se precisar reiniciar manualmente:
kill $(lsof -ti:8001) 2>/dev/null
uvicorn backend.main:app --reload --port 8001

# Se alterou o frontend (app.py):
# Streamlit recarrega sozinho ao salvar o arquivo.
# Se precisar reiniciar:
kill $(lsof -ti:8501) 2>/dev/null
streamlit run app.py

# Para reiniciar tudo (back + front + redis):
docker compose down
docker compose up --build
```

### Verificar status do ecossistema

```bash
# Health check da API
curl http://localhost:8001

# Logs do backend
tail -f app.log

# Verificar scheduler ativo
# Os jobs rodam em 09h, 13h, 19h (PCDF).
# Para testar manualmente sem esperar o scheduler:
curl -H "X-API-Key: sua_chave" http://localhost:8001/pesquisar-pcdf

# Verificar Redis
redis-cli ping

# Cache Redis armazenado
redis-cli keys 'noticias:*'
# Verificar banco PostgreSQL

psql -U gdsbr -h localhost -p 5433 -d gdsbr -c "SELECT COUNT(*) FROM noticias;"

# Forçar execução do scheduler (via health check + trigger manual)
# Não há endpoint de force-fetch — use /pesquisar-pcdf para disparar manualmente.
```

### Docker Compose (ecossistema completo)

```bash
# Subir tudo
docker compose up --build -d

# Ver logs
docker compose logs -f

# Parar
docker compose down

# Verificar
docker compose ps
```

---

## Execução Local

### 1. Ambiente virtual

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install aiosqlite  # apenas se for usar SQLite como fallback
```

### 2. Configurar variáveis

```bash
cp .env.example .env
# Editar: APP_API_KEY, SMTP_USER, SMTP_PASS
```

### 3. Iniciar dependências

```bash
# Redis (opcional, apenas para cache)
docker run -d -p 6379:6379 --name agent_redis redis:7-alpine
```

### 4. Rodar o projeto

```bash
# Terminal 1 — Backend
uvicorn backend.main:app --reload --port 8001

# Terminal 2 — Frontend
streamlit run app.py
```

Acessar: http://localhost:8501

---

## Execução com Docker

```bash
docker compose up --build
```

Acessar: http://localhost:8501

---

## Variáveis de Ambiente

| Variável | Obrigatória | Descrição |
|---|---|---|
| `APP_API_KEY` | ✅ | Chave de autenticação frontend ↔ backend |
| `DATABASE_URL` | ❌ | Default: `sqlite+aiosqlite:///./data/historico_noticias.db` (use `postgresql+asyncpg://user:pass@host/db` para PostgreSQL) |
| `REDIS_URL` | ❌ | Default: `redis://localhost:6379/0` |
| `SMTP_HOST` | ❌ | Default: `smtp.gmail.com` |
| `SMTP_PORT` | ❌ | Default: `587` |
| `SMTP_USER` | ✅ (para e-mail) | Usuário SMTP (Gmail) |
| `SMTP_PASS` | ✅ (para e-mail) | Senha de App do Gmail |
| `EMAIL_TO` | ✅ (para e-mail) | Destinatário dos alertas |
| `ENV` | ❌ | `development` ou `production` |
| `LOG_LEVEL` | ❌ | Default: `INFO` |

---

## Autenticação

O frontend utiliza **Streamlit Authenticator** com sessão baseada em cookies.

### Criar usuários

```bash
python generate_keys.py
```

Cole os hashes no `auth_config.yaml`:

```yaml
credentials:
  usernames:
    admin:
      name: Administrador
      password: "$2b$12$..."   # hash gerado
      email: admin@exemplo.com
cookie:
  name: agente_segpub
  key: "chave_aleatoria_32_bytes"
  expiry_days: 7
```

---

## Estrutura do Projeto

```
AgenteNoticiasSegPub/
├── app.py                    # Frontend Streamlit
├── auth_config.yaml          # Usuários e senhas (gitignored)
├── .env                      # Variáveis de ambiente (gitignored)
├── .env.example              # Template das variáveis
├── .gitignore
├── .dockerignore
├── docker-compose.yml        # Orquestração Docker
├── Dockerfile                # Docker image do frontend (Streamlit)
├── requirements.txt          # Dependências Python
├── render.yaml               # Deploy config Render.com
├── generate_keys.py          # Gera hashes bcrypt para auth_config.yaml
├── LICENSE                   # MIT License
│
├── backend/                  # API FastAPI
│   ├── Dockerfile            # Docker image do backend (FastAPI)
│   ├── main.py               # Rotas, scheduler, buscar_e_notificar
│   ├── fetchers.py           # Coletor Metrópoles RSS (fetch_by_queries)
│   ├── database.py           # SQLAlchemy async + check_existing_ids
│   ├── email_service.py      # Envio de e-mail SMTP (template HTML)
│   ├── models.py             # Pydantic NewsItem
│   ├── logging_config.py     # Logging estruturado
│   └── utils.py              # Utilitários
│
├── tests/                    # Testes
│   ├── test_api.py
│   ├── test_core_logic.py
│   ├── test_scheduler.py
│   └── test_agent_mock.py    # (pendente — depende de backend/agent.py)
│
├── data/                     # Dados persistentes (SQLite fallback)
├── .devcontainer/            # Configuração DevContainer
├── .github/workflows/        # CI/CD
└── planejamento.md           # Documentação de planejamento
```

---

## Testes

```bash
pytest tests/ -v
```

| Teste | O que verifica |
|---|---|---|
| `test_api.py` | Endpoints (health, news, history) e autenticação |
| `test_core_logic.py` | Banco de dados, modelos e parser do RSS Metrópoles |
| `test_scheduler.py` | Agendador (jobs 09h, 13h, 19h) e fluxo PCDF |

---

## Licença

MIT
