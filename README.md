# AgenteNoticiasSegPub - Agente de Notícias da PCDF

> **Sistema de Inteligência Artificial para Coleta, Análise Cronológica e Notificação da Polícia Civil do Distrito Federal (PCDF).**
>
> *Transformando o feed de notícias em relatórios executivos de inteligência entregues por e-mail e disponíveis em painel web.*

![Status](https://img.shields.io/badge/Status-Production%20Ready-green)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Architecture](https://img.shields.io/badge/Architecture-Decoupled%20Microservice-purple)
![AI](https://img.shields.io/badge/AI%20Engine-OpenRouter%20%2F%20Gemini-orange)

---

## Guia de Instalação e Execução

### 1. Configuração do Ambiente Local

1. **Clone o repositório e crie o ambiente virtual Python**:
   ```bash
   python -m venv venv
   # No Windows (PowerShell):
   .\venv\Scripts\activate
   ```

2. **Instale as dependências**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure o arquivo `.env`**:
   Copie o modelo `.env.example` para `.env` e preencha suas chaves:
   ```bash
   copy .env.example .env
   ```
   *Preencha no `.env`:*
   - `OPENROUTER_API_KEY`: Sua chave de API do OpenRouter.
   - `SMTP_USER` / `SMTP_PASSWORD`: Suas credenciais de e-mail (ex: Gmail com Senha de App).
   - `DESTINATION_EMAIL`: E-mail que receberá os relatórios diários.

---

### 2. Execução da Aplicação

#### Passo A: Iniciar o Backend (API FastAPI)
Em um terminal aberto na raiz do projeto:
```bash
python -m uvicorn backend.main:app --reload --port 8001
```

#### Passo B: Iniciar o Frontend (Interface Streamlit)
Em um segundo terminal:
```bash
streamlit run app.py
```
O aplicativo abrirá automaticamente no seu navegador em `http://localhost:8501`.

Ao clicar no botão **"Buscar Notícias PCDF"**, o sistema executará a coleta no Metrópoles, filtrará os termos da PCDF, gerará o resumo com a IA do OpenRouter e enviará o e-mail.

---

### 3. Configuração do Agendador de Tarefas do Windows (Task Scheduler)

Para que a coleta e envio ocorram automaticamente **todos os dias às 11:00 e às 19:00**:

1. Abra o **Agendador de Tarefas do Windows** (`taskschd.msc`).
2. Clique em **Criar Tarefa Básica...** no menu à direita.
3. Nomeie a tarefa como: `Agente Notícias PCDF - Manhã`.
4. Defina o disparador para **Diariamente** e defina o horário inicial para **11:00:00**.
5. Selecione a ação **Iniciar um programa**.
6. Em **Programa/script**, selecione o executável do Python do seu projeto:
   `C:\Caminho\Para\AgenteNoticiasSegPub\venv\Scripts\python.exe`
7. Em **Adicione argumentos**, preencha:
   `-m backend.fetch_script`
8. Em **Iniciar em**, preencha o caminho da pasta raiz do seu projeto:
   `C:\Caminho\Para\AgenteNoticiasSegPub`
9. Repita o processo criando uma segunda tarefa para as **19:00:00** (`Agente Notícias PCDF - Noite`).

Pronto! Seu computador executará o script nos dois horários agendados de forma autônoma.

---

## Arquitetura de Software

A arquitetura do **AgenteNoticiasSegPub** foi projetada para atuar em um fluxo automatizado e sob demanda. Abaixo, detalhamos cronologicamente o funcionamento do sistema:

1. **Gatilhos de Entrada**: O fluxo pode ser iniciado de duas formas independentes:
   - **Manual**: O usuário interage com o frontend em Streamlit (`app.py`), clicando no botão "Buscar Notícias PCDF", o que faz uma requisição HTTP POST para a API FastAPI (`/trigger-pcdf-pipeline`).
   - **Agendada**: O Agendador de Tarefas do Windows aciona o script CLI (`backend/fetch_script.py`) em horários pré-determinados (11:00 e 19:00).
2. **Coleta de Dados Direta**: Uma vez acionado, o sistema lê o feed RSS do portal Metrópoles (`https://www.metropoles.com/feed`) através do módulo `fetchers.py`.
3. **Filtragem de Palavras-Chave**: No próprio módulo de coleta, as notícias são filtradas. O sistema retém estritamente matérias que contenham os termos "Polícia Civil do Distrito Federal", "PCDF" ou "Delegado" no título, descrição ou conteúdo.
4. **Deduplicação Local (SQLite)**: As notícias filtradas são enviadas para o módulo `database.py`. Ele compara os IDs ou URLs das notícias recentes com os registros existentes no banco de dados local (`data/historico_noticias.db`). Notícias repetidas são descartadas; apenas as **inéditas** prosseguem no fluxo.
5. **Resumo e Organização via Inteligência Artificial**: As matérias inéditas são passadas para o módulo `agent.py`. Este módulo solicita à API do **OpenRouter** (com fallback para Google Gemini) que leia as notícias, extraia os pontos principais, e gere um relatório executivo formatado com os resumos em ordem estritamente cronológica, acompanhados de seus links originais.
6. **Notificação por E-mail**: O relatório de inteligência gerado pela IA é enviado ao módulo `email_service.py`. Este componente formata a mensagem adequadamente (em formato MIME) e dispara o e-mail utilizando as configurações SMTP fornecidas, entregando o relatório diretamente na caixa de entrada do usuário.
7. **Persistência do Histórico**: Após o processamento e envio bem-sucedidos, as notícias inéditas são inseridas no banco de dados SQLite (`data/historico_noticias.db`). Isso encerra o ciclo e garante que elas não serão reprocessadas na próxima execução.

---

## Estrutura do Projeto

```text
AgenteNoticiasSegPub/
├── app.py                    # Frontend (Streamlit) - Interface visual e botão 'Buscar Notícias PCDF'.
├── auth_config.yaml          # Configurações de autenticação de usuários e cookies (bcrypt).
├── generate_keys.py          # Utilitário para geração de hashes de senhas seguras (bcrypt).
├── requirements.txt          # Dependências Python do projeto.
├── Dockerfile                # Dockerfile da aplicação Frontend.
├── docker-compose.yml        # Orquestração conteinerizada local (Backend + Frontend).
├── .env                      # Variáveis de ambiente (Chaves de API e SMTP). IGNORADO no Git.
├── .env.example              # Modelo de configuração de variáveis de ambiente.
├── .gitignore                # Arquivos excluídos do controle de versão.
│
├── backend/                  # Serviços Backend (FastAPI e Regras de Negócio)
│   ├── main.py               # Servidor FastAPI e endpoint /trigger-pcdf-pipeline.
│   ├── fetch_script.py       # Script CLI executável pelo Agendador do Windows (11:00 e 19:00).
│   ├── agent.py              # Agente de IA (OpenRouter API com Fallback Gemini).
│   ├── fetchers.py           # Coletor exclusivo Metrópoles RSS e filtro pelas palavras-chave da PCDF.
│   ├── database.py           # Conexão e deduplicação no banco SQLite local.
│   ├── email_service.py      # Serviço independente de formatação e disparo de e-mails via SMTP.
│   ├── models.py             # Modelos de dados Pydantic (NewsItem).
│   ├── logging_config.py     # Configuração de logs estruturados.
│   └── utils.py              # Funções utilitárias.
│
├── data/                     # Armazenamento Persistente Local
│   └── historico_noticias.db # Banco de dados SQLite com as notícias armazenadas.
│
└── tests/                    # Suíte de Testes Automatizados (Pytest)
    ├── test_api.py           # Testes dos endpoints da API e autenticação.
    └── test_core_logic.py    # Testes do parser Metrópoles, filtragem PCDF e deduplicação.
```

---

## Características de Arquitetura

* **Desacoplamento Cliente-Servidor (Microsserviço)**: A camada de visualização (Streamlit em `app.py`) é separada da API e das regras de negócio (FastAPI em `backend/main.py`).
* **Degradação Graciosa (Resiliência em IA)**: O agente de IA consulta primariamente a API do **OpenRouter** (`OPENROUTER_API_KEY`). Caso ocorra indisponibilidade ou a chave não esteja configurada, o sistema ativa transparentemente o fallback para a API do **Google Gemini**.
* **Zero Overhead de Infraestrutura Externa**: O sistema funciona 100% localmente, eliminando dependências de serviços de nuvem ou caches pesados (como Redis).
* **Persistência Relacional Leve**: Armazenamento em banco **SQLite** assíncrono em arquivo local (`data/historico_noticias.db`), garantindo portabilidade e deduplicação eficiente baseada em hash de URL/ID.
* **Comunicação Segura**: A comunicação entre cliente e API é protegida por Middleware de autenticação baseado em cabeçalho `X-API-Key`.

---

## Princípios de Design

1. **Single Responsibility Principle (SRP)**:
   - `fetchers.py`: Exclusivamente responsável pela leitura e filtragem do feed RSS.
   - `agent.py`: Exclusivamente responsável pela sumarização e organização cronológica via LLM.
   - `email_service.py`: Exclusivamente responsável pela formatação e disparo da mensagem SMTP.
   - `database.py`: Exclusivamente responsável pela persistência e deduplicação.
2. **Resilience First (Resiliência em Primeiro Lugar)**:
   - Se o envio de e-mail falhar por oscilação de rede, as notícias são salvas no banco de dados e exibidas na tela do usuário normalmente.
3. **12-Factor App (Configuração por Ambiente)**:
   - Nenhuma credencial ou URL é codificada de forma rígida (*hardcoded*). Todas as chaves (`OPENROUTER_API_KEY`, `GOOGLE_API_KEY`, `SMTP_PASSWORD`) são injetadas via `.env`.

---

## Registro de Decisões de Arquitetura (ADRs)

### ADR-01: Substituição do Redis por Deduplicação Nativa em SQLite
* **Contexto**: O projeto originalmente previa o uso de Redis para cache.
* **Decisão**: Como o objetivo é a execução 100% local e direta, removemos o Redis para simplificar a infraestrutura. A deduplicação passou a ser realizada diretamente em SQLite através da função `filter_new_items()`, que verifica IDs e URLs inéditas antes da persistência.

### ADR-02: Integração com OpenRouter AI como Provedor Primário
* **Contexto**: Necessidade de resumos executivos de alta qualidade estruturados em ordem cronológica com links diretos.
* **Decisão**: Adotada a API do OpenRouter (`OPENROUTER_API_KEY`) com fallback transparente para Google Gemini (`GOOGLE_API_KEY`), garantindo disponibilidade contínua na análise das notícias.

### ADR-03: Desacoplamento do Disparo de E-mail
* **Contexto**: O agente de IA produz o relatório textual, mas não deve gerenciar protocolos de rede SMTP.
* **Decisão**: O agente de IA apenas devolve a string formatada. O módulo `email_service.py` recebe essa resposta e cuida do empacotamento MIME e envio SMTP.

---

## Testes Automatizados

O sistema foi concebido com uma suíte de testes robusta utilizando o framework **pytest**, o qual permite assegurar a estabilidade das regras de negócios principais e da API.

### Executando os Testes
Para rodar todos os testes unitários e de integração, acesse a pasta raiz do projeto via terminal e digite:
```bash
pytest tests/ -v
```

### O que está sendo testado?

1. **Testes da Lógica Core (`test_core_logic.py`)**:
   - **Parser do Metrópoles**: Verifica se a função de leitura (`fetch_metropoles_rss`) consegue extrair corretamente as informações essenciais (título, link, data e descrição) do feed RSS real ou mockado.
   - **Filtro de Palavras-Chave**: Assegura que matérias sem as palavras "Polícia Civil do Distrito Federal", "PCDF" ou "Delegado" sejam completamente ignoradas.
   - **Deduplicação de Banco de Dados**: Valida se o banco SQLite (`database.py`) consegue identificar notícias já registradas, impedindo duplicação no envio de e-mails ou na listagem no painel.

2. **Testes da API (`test_api.py`)**:
   - **Autenticação**: Garante que os endpoints da API recusem conexões não autorizadas (ausência da chave de API no cabeçalho).
   - **Gatilho do Pipeline (`/trigger-pcdf-pipeline`)**: Valida o comportamento da API no cenário completo (end-to-end simulado), garantindo que ao receber a requisição do usuário (ou do script agendado), ela engatilhe a coleta, a inteligência artificial e o envio do e-mail de forma correta e síncrona.
