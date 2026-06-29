import streamlit as st
import os
import httpx
import yaml
from yaml.loader import SafeLoader
from dotenv import load_dotenv
import streamlit_authenticator as stauth
from backend.utils import get_current_date_str

load_dotenv()

API_URL = os.getenv("API_URL", "http://localhost:8001")

# Configuração da Página
st.set_page_config(
    page_title="Agente de Segurança Pública DF",
    page_icon="👮",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- AUTHENTICATION CONFIGURATION ---
config = None

# 1. Tentar carregar de st.secrets (Produção/Streamlit Cloud)
try:
    if 'credentials' in st.secrets:
        # CONVERSÃO CRÍTICA: st.secrets é imutável. O Authenticador precisa escrever nele.
        # Convertemos para um dict padrão do Python recursivamente.
        def to_dict(obj):
            return {k: to_dict(v) if isinstance(v, dict) else v for k, v in obj.items()}
        
        config = to_dict(st.secrets)
except Exception:
    # Se st.secrets falhar (ex: não existe arquivo secrets.toml local),
    # apenas ignoramos e tentamos o arquivo yaml abaixo.
    pass

# 2. Se não houver secrets, tentar carregar arquivo local (Desenvolvimento)
if not config:
    try:
        with open('auth_config.yaml') as file:
            config = yaml.load(file, Loader=SafeLoader)
    except FileNotFoundError:
        st.error("❌ Erro Crítico: Configuração de autenticação não encontrada.")
        st.info("Para resolver no Streamlit Cloud: Adicione o conteúdo de 'auth_config.yaml' na seção 'Secrets' do painel.")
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
    st.error('Username/password is incorrect')
elif st.session_state.get('authentication_status') is None:
    st.warning('Please enter your username and password')

if st.session_state.get('authentication_status'):
    # --- APP MAIN LOGIC (PROTECTED) ---
    st.sidebar.write(f"Bem-vindo, **{st.session_state.get('name')}**")
    authenticator.logout('Logout', 'sidebar')

    # Estilização Customizada
    st.markdown("""
        <style>
        .main {
            background-color: #fce4ec; /* Rosa muito claro, suave */
        }
        .stButton>button {
            background-color: #e91e63; /* Rosa vibrante */
            color: white;
            border-radius: 10px;
            padding: 0.5rem 1rem;
            border: none;
        }
        .stButton>button:hover {
            background-color: #c2185b;
        }
        h1 {
            color: #880e4f;
        }
        .news-card {
            padding: 1.5rem;
            background-color: white;
            border-radius: 10px;
            box_shadow: 0 4px 6px rgba(0,0,0,0.1);
            margin-bottom: 1rem;
            border-left: 5px solid #e91e63;
        }
        </style>
        """, unsafe_allow_html=True)

    # Sidebar Configs
    with st.sidebar:
        st.image("https://cdn-icons-png.flaticon.com/512/1087/1087840.png", width=100) # Ícone genérico
        
        st.title("Configurações")
        
        # API Key agora é gerida no backend, mas mantemos aqui se quisermos enviar via Header futuramente
        api_key_env = os.getenv("ZEN_API_KEY")
        if not api_key_env:
             st.warning("Backend deve estar configurado com a ZEN_API_KEY no .env")

        st.markdown("---")
        st.markdown("**Sobre o Agente**")
        st.info("Este agente busca notícias em tempo real sobre segurança pública no DF usando DuckDuckGo e analisa com OpenCode Zen.")

    # Cabeçalho
    st.title("🚔 Agente de Notícias: Segurança Pública DF")
    st.markdown(f"*Data: {get_current_date_str()}*")

    # Tabs
    tab1, tab2 = st.tabs(["🔍 Buscar Notícias", "📂 Histórico salvo"])

    with tab1:
        col1, col2, col3 = st.columns([3, 1, 1])
        with col1:
            query = st.text_input("O que você deseja investigar?", placeholder="Ex: Operações da PCDF, Crimes em Ceilândia...")
        with col2:
            st.write("")
            st.write("")
            buscar_btn = st.button("Investigar 🔎", use_container_width=True)
        with col3:
            st.write("")
            st.write("")
            pcdf_btn = st.button("Pesquisar PCDF 🚔", use_container_width=True)

        if buscar_btn and query:
            with st.spinner("Buscando notícias..."):
                try:
                    headers = {"X-API-Key": os.getenv("APP_API_KEY", "insecure_dev_key")}
                    response = httpx.get(f"{API_URL}/news", params={"q": query}, headers=headers, timeout=30.0)
                    if response.status_code == 200:
                        news_items = response.json()
                        if not news_items:
                            st.warning("Nenhuma notícia recente encontrada.")
                        for item in news_items:
                            with st.expander(f"{item['title']} ({item['source']})"):
                                st.write(item['snippet'])
                                st.markdown(f"[Ler completa]({item['url']})")
                                st.caption(f"Publicado em: {item['publishedAt']}")
                    else:
                        st.error(f"Erro na API: {response.status_code}")
                        with st.expander("🕵️‍♂️ Detalhes Técnicos (Debug)"):
                            st.write(f"**URL Tentada:** `{API_URL}/news`")
                            st.write(f"**Status Code:** {response.status_code}")
                            st.text(f"Resposta Raw: {response.text}")
                except Exception as e:
                    st.error(f"Erro de conexão com o backend: {e}")

        if pcdf_btn:
            with st.spinner("Buscando notícias da PCDF..."):
                try:
                    headers = {"X-API-Key": os.getenv("APP_API_KEY", "insecure_dev_key")}
                    response = httpx.get(
                        f"{API_URL}/pesquisar-pcdf",
                        headers=headers,
                        timeout=60.0,
                    )
                    if response.status_code == 200:
                        news_items = response.json()
                        st.markdown("### 🚔 Resultados PCDF")
                        if not news_items:
                            st.warning("Nenhuma notícia encontrada.")
                        for item in news_items:
                            with st.expander(f"{item['title']} ({item['source']})"):
                                st.write(item['snippet'])
                                st.markdown(f"[Ler completa]({item['url']})")
                                st.caption(f"Publicado em: {item['publishedAt']}")
                    else:
                        st.error(f"Erro na API: {response.status_code}")
                except Exception as e:
                    st.error(f"Erro de conexão com o backend: {e}")

    with tab2:
        st.header("Arquivo de Inteligência (Via API)")
        if st.button("Atualizar Lista"):
            st.rerun()
            
        try:
            response = httpx.get(f"{API_URL}/history", params={"q": "segurança"}, timeout=10.0)
            if response.status_code == 200:
                noticias = response.json()
                if noticias:
                    for n in noticias:
                        with st.container():
                            st.markdown(f"""
                            <div class="news-card">
                                <h3>{n['title']}</h3>
                                <p style="color:gray; font-size:0.8rem;">📅 {n['publishedAt']}</p>
                                <p>{n['snippet']}</p>
                                <a href="{n['url']}" target="_blank">🔗 Link Original</a>
                            </div>
                            """, unsafe_allow_html=True)
                else:
                    st.info("Nenhuma informação arquivada encontrada para 'segurança'.")
            else:
                st.error("Falha ao buscar histórico.")
        except Exception:
            st.warning("Backend offline ou inacessível.")
