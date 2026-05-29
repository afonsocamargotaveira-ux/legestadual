import streamlit as st
import requests
import pandas as pd
from io import BytesIO
import time

# Configuração da página do Streamlit
st.set_page_config(
    page_title="Busca de Legislação Mineira - ALMG",
    page_icon="⚖️",
    layout="wide"
)

# Cabeçalho da aplicação
st.title("⚖️ Sistema de Busca de Legislação Mineira (ALMG)")
st.markdown(
    """
    Este sistema realiza buscas em tempo real na base de dados de **Legislação** da Assembleia Legislativa de Minas Gerais.
    Digite uma palavra-chave para obter o nome da lei, ementa e o link direto, com opção de exportar para Excel.
    """
)

# Campo de entrada para o termo de pesquisa
termo_busca = st.text_input("Digite o termo ou palavra-chave para buscar na legislação:", placeholder="Ex: ICMS")

def buscar_legislacao_almg(termo):
    url = "https://dadosabertos.almg.gov.br/api/v2/leis/pesquisa"
    
    params = {
        "texto": termo,
        "limite": "50",  # Reduzido para 50 para evitar sobrecarregar o servidor deles (evita o Erro 500)
        "ordenacao": "relevancia"
    }
    
    # Cabeçalhos completos e idênticos aos de um navegador web real
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
        "Connection": "keep-alive",
        "Referer": "https://www.almg.gov.br/atividade-parlamentar/leis/legislacao-mineira/",
        "Cache-Control": "no-cache",
        "Pragma": "no-cache"
    }
    
    # Sistema de retentativas automáticas em caso de erro 500 do servidor
    tentativas = 3
    for tentativa in range(tentativas):
        try:
            session = requests.Session()
            response = session.get(url, params=params, headers=headers, timeout=20)
            
            if response.status_code == 200:
                dados = response.json()
                return dados.get("resultados", [])
            elif response.status_code == 500:
                if tentativa < tentativas - 1:
                    time.sleep(2)  # Aguarda 2 segundos antes de tentar de novo
                    continue
                else:
                    st.error("O servidor da ALMG está instável no momento (Erro 500). Tente buscar por uma palavra-chave diferente ou mais específica.")
                    return []
            else:
                st.error(f"Erro ao conectar com o servidor da ALMG (Código: {response.status_code}).")
                return []
        except Exception as e:
            if tentativa < tentativas - 1:
                time.sleep(2)
                continue
            st.error(f"Ocorreu um erro de conexão: {e}")
            return []
    return []

def para_excel(df):
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Legislação Mineira')
    processed_data = output.getvalue()
    return processed_data

# Botão de ação para iniciar a busca
if st.button("Buscar Legislação", type="primary"):
    if not termo_busca.strip():
        st.warning("Por favor, digite um termo para pesquisar.")
    else:
        with st.spinner("Buscando dados diretamente na ALMG... Por favor, aguarde."):
            resultados_brutos = buscar_legislacao_almg(termo_busca)
            
            if resultados_brutos:
                lista_leis = []
                
                for item in resultados_brutos:
                    id_lei = item.get('id', '')
                    tipo = item.get('tipo', '')
                    numero = item.get('numero', '')
                    ano = item.get('ano', '')
                    
                    # Nome da Lei formatado
                    nome_lei = f"{tipo} nº {numero}/{ano}" if numero else tipo
                    
                    # Ementa/Resumo
                    ementa = item.get('ementa', 'Ementa não disponibilizada.')
                    
                    # Link oficial da lei na Assembleia de Minas
                    link_lei = f"https://www.almg.gov.br/atividade-parlamentar/leis/legislacao-mineira/texto/?id={id_lei}"
                    
                    lista_leis.append({
                        "Nome da Lei": nome_lei,
                        "Ementa": ementa,
                        "Link da Lei na Assembleia": link_lei
                    })
                
                df_leis = pd.DataFrame(lista_leis)
                
                st.success(f"Foram encontrados {len(df_leis)} resultados para '{termo_busca}'!")
                
                # Botão de download do Excel
                excel_data = para_excel(df_leis)
                st.download_button(
                    label="📥 Baixar Planilha em Excel",
                    data=excel_data,
                    file_name=f"legislacao_mineira_{termo_busca.replace(' ', '_')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )
                
                # Tabela de visualização prévia
                st.markdown("### Pré-visualização dos Resultados")
                st.dataframe(
                    df_leis,
                    column_config={
                        "Link da Lei na Assembleia": st.column_config.LinkColumn("Link da Lei na Assembleia")
                    },
                    use_container_width=True
                )
                
            else:
                st.info("Nenhum resultado foi retornado. Se o erro persistir, o site da ALMG pode estar fora do ar para manutenção interna.")

st.markdown("---")
st.caption("Desenvolvido consumindo a API de Legislação do Portal de Dados Abertos da ALMG.")