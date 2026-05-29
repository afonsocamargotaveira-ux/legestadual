import streamlit as st
from deep_translator import GoogleTranslator
from gtts import gTTS
import io

# 1. Configuração da página do Streamlit
st.set_page_config(
    page_title="Tradutor Multilíngue com Áudio",
    page_icon="🌐",
    layout="centered"
)

# 2. Título e Descrição
st.title("🌐 Tradutor Multilíngue com Áudio")
st.markdown("Traduza textos e ouça a pronúncia correta em vários idiomas.")
st.markdown("---")

# 3. Dicionário de Idiomas Suportados
IDIOMAS = {
    "Português": "pt",
    "Inglês": "en",
    "Espanhol": "es",
    "Francês": "fr",
    "Alemão": "de",
    "Italiano": "it",
    "Japonês": "ja",
    "Chinês (Simplificado)": "zh-CN",
    "Russo": "ru"
}

# 4. Interface de Seleção de Idiomas
col1, col2 = st.columns(2)

with col1:
    idioma_origem = st.selectbox("Traduzir de:", list(IDIOMAS.keys()), index=1) # Padrão: Inglês

with col2:
    idioma_destino = st.selectbox("Traduzir para:", list(IDIOMAS.keys()), index=0) # Padrão: Português

if idioma_origem == idioma_destino:
    st.warning("⚠️ O idioma de origem e de destino são iguais. Escolha idiomas diferentes.")

# 5. Área de Texto para Entrada do Usuário
texto_usuario = st.text_area("Digite o texto que deseja traduzir:", placeholder="Escreva algo aqui...", height=150)

# Função auxiliar para gerar áudio em memória (sem precisar salvar arquivos no PC)
def gerar_audio(texto, idioma_codigo):
    tts = gTTS(text=texto, lang=idioma_codigo, slow=False)
    fp = io.BytesIO()
    tts.write_to_fp(fp)
    fp.seek(0)
    return fp

# 6. Botão de Ação e Lógica de Tradução
if st.button("Traduzir Texto", type="primary"):
    if not texto_usuario.strip():
        st.error("❌ Por favor, digite algum texto antes de traduzir.")
    elif idioma_origem == idioma_destino:
        st.error("❌ Altere um dos idiomas para prosseguir.")
    else:
        with st.spinner("Traduzindo e preparando áudio... Por favor, aguarde."):
            try:
                cod_origem = IDIOMAS[idioma_origem]
                cod_destino = IDIOMAS[idioma_destino]
                
                # Tradução do Texto
                traducao = GoogleTranslator(source=cod_origem, target=cod_destino).translate(texto_usuario)
                
                # Exibição dos Resultados
                st.markdown("---")
                
                # Layout em duas colunas para Original vs Traduzido com seus respectivos áudios
                col_original, col_traduzido = st.columns(2)
                
                with col_original:
                    st.subheader("🗣️ Texto Original:")
                    st.info(texto_usuario)
                    # Gerar e player de áudio do texto original
                    audio_origem = gerar_audio(texto_usuario, cod_origem)
                    st.audio(audio_origem, format="audio/mp3")
                
                with col_traduzido:
                    st.subheader("📝 Tradução:")
                    st.success(traducao)
                    # Gerar e player de áudio do texto traduzido
                    audio_destino = gerar_audio(traducao, cod_destino)
                    st.audio(audio_destino, format="audio/mp3")
                
                # Bloco de código para copiar a tradução facilmente
                st.markdown("### 📋 Copiar Tradução:")
                st.code(traducao, language="text")
                
            except Exception as e:
                st.error(f"Ocorreu um erro ao tentar processar: {e}")

# 7. Rodapé do app
st.markdown("---")
st.caption("Desenvolvido com ❤️ usando Streamlit, Deep Translator e gTTS.")