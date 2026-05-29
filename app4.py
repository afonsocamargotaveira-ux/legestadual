import streamlit as st
from deep_translator import GoogleTranslator
from gtts import gTTS
import io

# Mapeamento básico de transliteração do Árabe para Caracteres Latinos (Arabizi simplificado)
ARABIC_TO_LATIN = {
    'ا': 'a', 'ب': 'b', 'ت': 't', 'ث': 'th', 'ج': 'j', 'ح': '7', 'خ': 'kh',
    'د': 'd', 'ذ': 'dh', 'ر': 'r', 'ز': 'z', 'س': 's', 'ش': 'sh', 'ص': '9',
    'ض': 'dh', 'ط': '6', 'ظ': 'zh', 'ع': '3', 'غ': 'gh', 'ف': 'f', 'ق': 'q',
    'ك': 'k', 'ل': 'l', 'م': 'm', 'ن': 'n', 'ه': 'h', 'و': 'w', 'ي': 'y',
    'ة': 'a', 'ء': '2', 'ئ': '2', 'ؤ': '2', 'ى': 'a', 'لا': 'la'
}

def transliterate_arabic(text):
    """Converte o texto em alfabeto árabe para caracteres latinos fonéticos"""
    words = text.split()
    transliterated_words = []
    
    for word in words:
        new_word = ""
        for char in word:
            new_word += ARABIC_TO_LATIN.get(char, char)
        transliterated_words.append(new_word)
        
    return " ".join(transliterated_words)

def text_to_speech(text, lang):
    """Gera o áudio a partir do texto"""
    fp = io.BytesIO()
    tts = gTTS(text=text, lang=lang, slow=False)
    tts.write_to_fp(fp)
    fp.seek(0)
    return fp

# --- Configuração da Página do Streamlit ---
st.set_page_config(page_title="Tradutor Português-Árabe (Fonético)", page_icon="🌐", layout="centered")

st.title("🌐 Tradutor Oral & Escrito")
st.subheader("Português $\leftrightarrow$ Árabe (Transliterado)")
st.write("Traduções com leitura em áudio e escrita adaptada para o alfabeto latino.")

st.markdown("---")

# Seleção da direção da tradução
direcao = st.radio(
    "Selecione o sentido da tradução:",
    ("Português para Árabe", "Árabe (Em caracteres latinos) para Português"),
    horizontal=True
)

# Área de texto para entrada do usuário
texto_entrada = st.text_area("Digite o texto que deseja traduzir:", height=150)

if st.button("Traduzir", type="primary"):
    if texto_entrada.strip() == "":
        st.warning("Por favor, digite algum texto para traduzir.")
    else:
        try:
            if direcao == "Português para Árabe":
                # 1. Traduz do PT para o Árabe padrão
                traducao_arabe = GoogleTranslator(source='pt', target='ar').translate(texto_entrada)
                
                # 2. Translitera o resultado para caracteres latinos
                traducao_latina = transliterate_arabic(traducao_arabe)
                
                # Exibição dos resultados
                st.markdown("### 📝 Tradução Fonética (Letras Latinas):")
                st.info(traducao_latina)
                
                # Geração do áudio (usando o texto em árabe original para a pronúncia correta)
                st.markdown("### 🔊 Ouvir Pronúncia:")
                audio_fp = text_to_speech(traducao_arabe, 'ar')
                st.audio(audio_fp, format="audio/mp3")
                
                with st.expander("Ver escrita em alfabeto árabe original"):
                    st.write(traducao_arabe)

            else:
                # Se a entrada for Árabe em caracteres latinos, o tradutor automático pode falhar.
                # Tentamos traduzir diretamente identificando o idioma ou forçando do árabe/inglês.
                # Nota: Tradutores automáticos têm limitação com Arabizi puro, então usamos aproximação.
                traducao_pt = GoogleTranslator(source='auto', target='pt').translate(texto_entrada)
                
                st.markdown("### 📝 Tradução para o Português:")
                st.success(traducao_pt)
                
                st.markdown("### 🔊 Ouvir Pronúncia (Português):")
                audio_fp = text_to_speech(traducao_pt, 'pt')
                st.audio(audio_fp, format="audio/mp3")

        except Exception as e:
            st.error(f"Ocorreu um erro ao processar a tradução: {e}")

st.markdown("---")
st.caption("Nota: A transliteração utiliza o sistema *Arabizi* simplificado (onde números como 3, 7 e 9 representam sons específicos do árabe).")