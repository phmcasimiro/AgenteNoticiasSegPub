import streamlit as st
import os
import httpx
import yaml
from yaml.loader import SafeLoader
import streamlit_authenticator as stauth
from backend.utils import get_current_date_str

API_URL = os.getenv("API_URL", "http://localhost:8001")
APP_API_KEY = os.getenv("APP_API_KEY", "Senha@871113")

# Configuração da Página
st.set_page_config(
    page_title="Agente de Notícias PCDF",
    page_icon="🚔",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- AUTHENTICATION CONFIGURATION ---
config = None

try:
    if 'credentials' in st.secrets:
        def to_dict(obj):
            return {k: to_dict(v) if isinstance(v, dict) else v for k, v in obj.items()}
        config = to_dict(st.secrets)
except Exception:
    pass

if not config:
    try:
        with open('auth_config.yaml') as file:
            config = yaml.load(file, Loader=SafeLoader)
    except FileNotFoundError:
        st.error("❌ Erro Crítico: Configuração de autenticação (auth_config.yaml) não encontrada.")
        st.stop()
    except Exception as e:
        st.error(f"❌ Erro ao ler config local: {e}")
        st.stop()

try:
    authenticator = stauth.Authenticate(
        config['credentials'],
        config['cookie']['name'],
        config['cookie']['key'],
        config['cookie']['expiry_days']
    )
except Exception as e:
    st.error(f"Erro na inicialização do autenticador: {e}")
    st.stop()

# Render Login Widget
try:
    authenticator.login('main')
except Exception as e:
    st.error(f"Erro no login widget: {e}")

if st.session_state.get('authentication_status') is False:
    st.error('Usuário ou senha incorretos')
elif st.session_state.get('authentication_status') is None:
    st.warning('Por favor, digite seu usuário e senha para acessar o painel')

if st.session_state.get('authentication_status'):
    # --- APP MAIN LOGIC (PROTECTED) ---
    st.sidebar.write(f"Bem-vindo, **{st.session_state.get('name')}**")
    authenticator.logout('Logout', 'sidebar')

    # Estilização Customizada
    st.markdown("""
        <style>
        .main {
            background-color: #f8f9fa;
        }
        .stButton>button {
            background-color: #0d1b2a;
            color: white;
            border-radius: 8px;
            font-weight: bold;
            padding: 0.6rem 1.2rem;
            border: none;
        }
        .stButton>button:hover {
            background-color: #1b263b;
            color: #e0e1dd;
        }
        h1 {
            color: #0d1b2a;
        }
        .news-card {
            padding: 1.2rem;
            background-color: white;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.08);
            margin-bottom: 1rem;
            border-left: 5px solid #0d1b2a;
        }
        </style>
        """, unsafe_allow_html=True)

    # Sidebar Configs
    with st.sidebar:
        st.image("https://cdn-icons-png.flaticon.com/512/1087/1087840.png", width=90)
        st.title("Painel de Controle")
        st.markdown("**Palavras-Chave Monitoradas:**")
        st.code("• Polícia Civil do Distrito Federal\n• PCDF\n• Delegado", language="text")
        st.markdown("---")
        st.markdown("**Fonte Primária:**")
        st.info("📰 Metrópoles RSS (https://www.metropoles.com/feed)")
        st.markdown("**Processador de Inteligência:**")
        st.success("🤖 OpenRouter AI API")

    # Cabeçalho
    st.title("🚔 Agente de Notícias: Polícia Civil do DF (PCDF)")
    st.markdown(f"*Monitoramento e Análise em Tempo Real • Data: {get_current_date_str()}*")

    # Tabs
    tab1, tab2 = st.tabs(["🚀 Coleta & Relatório PCDF", "📂 Histórico de Notícias Gravadas"])

    with tab1:
        st.subheader("Disparo Manual de Coleta e Análise")
        st.write("Clique no botão abaixo para buscar matérias recentes sobre a **PCDF**, **Polícia Civil do DF** e **Delegados** diretamente no feed do Metrópoles, deduplicar no banco, gerar o relatório de inteligência via IA e enviar por e-mail.")
        
        col1, col2 = st.columns([2, 2])
        with col1:
            buscar_btn = st.button("Buscar Notícias PCDF 🔎", use_container_width=True)

        if buscar_btn:
            with st.spinner("🔍 Acessando feed do Metrópoles, deduplicando no SQLite, consultando IA OpenRouter e disparando e-mail..."):
                try:
                    headers = {"X-API-Key": APP_API_KEY}
                    response = httpx.post(f"{API_URL}/trigger-pcdf-pipeline", headers=headers, timeout=60.0)

                    if response.status_code == 200:
                        res_data = response.json()
                        st.success(res_data.get("message", "Pipeline executado com sucesso!"))

                        if res_data.get("email_sent"):
                            st.info("📧 **E-mail Enviado**: O relatório de inteligência foi disparado para a caixa de e-mail do usuário cadastrado.")
                        else:
                            st.caption("ℹ️ Nota: O e-mail não foi enviado (verifique as credenciais SMTP no .env caso deseje o envio por e-mail).")

                        # Exibe Relatório da IA
                        st.divider()
                        st.markdown("### 🤖 Relatório de Inteligência da PCDF (OpenRouter AI)")
                        st.markdown(res_data.get("report", "Sem conteúdo de relatório."))

                        # Exibe Notícias Processadas
                        news_processed = res_data.get("news", [])
                        if news_processed:
                            st.divider()
                            st.markdown("### 📰 Matérias da PCDF Processadas")
                            for item in news_processed:
                                with st.expander(f"📌 {item['title']} - Metrópoles"):
                                    st.write(item['snippet'])
                                    st.markdown(f"[🔗 Acessar Matéria Completa no Metrópoles]({item['url']})")
                                    st.caption(f"📅 Publicado em: {item['publishedAt']}")

                    else:
                        st.error(f"Erro na API Backend: Status {response.status_code}")
                        st.text(response.text)

                except Exception as e:
                    st.error(f"Erro de conexão com o servidor Backend ({API_URL}): {e}")

    with tab2:
        st.header("📂 Histórico Arquivado no Banco SQLite")
        if st.button("Atualizar Lista de Notícias Salvas"):
            st.rerun()

        try:
            headers = {"X-API-Key": APP_API_KEY}
            response = httpx.get(f"{API_URL}/news", headers=headers, timeout=15.0)

            if response.status_code == 200:
                noticias = response.json()
                if noticias:
                    st.caption(f"Total de {len(noticias)} matérias armazenadas no SQLite (`data/historico_noticias.db`).")
                    for n in noticias:
                        st.markdown(f"""
                        <div class="news-card">
                            <h4 style="margin:0 0 5px 0;">{n['title']}</h4>
                            <p style="color:gray; font-size:0.85rem; margin:0 0 10px 0;">📅 {n['publishedAt']} | Fonte: {n['source']}</p>
                            <p style="margin:0 0 10px 0;">{n['snippet']}</p>
                            <a href="{n['url']}" target="_blank" style="color:#0d1b2a; font-weight:bold;">🔗 Ler Matéria no Metrópoles</a>
                        </div>
                        """, unsafe_allow_html=True)
                else:
                    st.info("Nenhuma notícia salva no banco SQLite no momento. Execute uma busca para popular o banco.")
            else:
                st.error("Falha ao buscar histórico no banco de dados.")
        except Exception as e:
            st.warning(f"Servidor Backend offline ou inacessível ({API_URL}). Detalhes: {e}")
