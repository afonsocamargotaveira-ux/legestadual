import streamlit as st
import requests
from bs4 import BeautifulSoup
import pandas as pd
from io import BytesIO
import re
from datetime import date
import time
import urllib.parse

# ── Configuração da página ──────────────────────────────────────────────────
st.set_page_config(
    page_title="Busca de Proposições – Senado Federal",
    page_icon="🏛️",
    layout="wide",
)

BASE_URL = "https://www25.senado.leg.br"
SEARCH_URL = f"{BASE_URL}/web/atividade/materias/-/materia/pesquisa-basica"

TIPOS_PROPOSICAO = [
    "", "PEC", "PL", "PLP", "PDL", "PDS", "PLV",
    "MPV", "MSC", "REQ", "INC", "RQS", "RIC",
    "SCD", "SUG", "EMC", "EMI", "EMS",
]

SITUACOES = [
    "", "Em tramitação", "Aprovada", "Rejeitada", "Arquivada",
    "Retirada", "Transformada em norma jurídica",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0 Safari/537.36"
    ),
    "Accept-Language": "pt-BR,pt;q=0.9",
}


# ── Helpers de scraping ─────────────────────────────────────────────────────

def build_params(termo, tipo, ano_ini, ano_fim, autor, situacao,
                 data_ini, data_fim, pagina=1):
    params = {"p": pagina}
    if termo:
        params["texto"] = termo
    if tipo:
        params["tipo"] = tipo
    if ano_ini:
        params["anoInicio"] = ano_ini
    if ano_fim:
        params["anoFim"] = ano_fim
    if autor:
        params["autor"] = autor
    if situacao:
        params["situacao"] = situacao
    if data_ini:
        params["dataApresentacaoInicio"] = data_ini.strftime("%d/%m/%Y")
    if data_fim:
        params["dataApresentacaoFim"] = data_fim.strftime("%d/%m/%Y")
    return params


def fetch_page(params):
    try:
        r = requests.get(SEARCH_URL, params=params, headers=HEADERS, timeout=20)
        r.raise_for_status()
        return BeautifulSoup(r.text, "html.parser")
    except requests.RequestException as e:
        st.error(f"Erro na requisição: {e}")
        return None


def parse_total(soup):
    """Tenta extrair o total de resultados da página."""
    for tag in soup.find_all(string=re.compile(r"\d+\s+materi")):
        nums = re.findall(r"\d+", tag)
        if nums:
            return int(nums[0])
    # fallback: conta linhas da tabela
    rows = soup.select("table tbody tr")
    return len(rows) if rows else 0


def parse_rows(soup):
    rows = []
    for tr in soup.select("table.table tbody tr"):
        tds = tr.find_all("td")
        if len(tds) < 3:
            continue

        # Sigla + número + ano
        sigla_tag = tds[0].find("a")
        sigla = sigla_tag.get_text(strip=True) if sigla_tag else tds[0].get_text(strip=True)
        link_rel = sigla_tag["href"] if sigla_tag and sigla_tag.get("href") else ""
        link = BASE_URL + link_rel if link_rel.startswith("/") else link_rel

        ementa = tds[1].get_text(" ", strip=True) if len(tds) > 1 else ""
        autor = tds[2].get_text(" ", strip=True) if len(tds) > 2 else ""
        data_apres = tds[3].get_text(strip=True) if len(tds) > 3 else ""
        situacao = tds[4].get_text(strip=True) if len(tds) > 4 else ""

        rows.append({
            "Proposição": sigla,
            "Ementa": ementa,
            "Autor": autor,
            "Data de Apresentação": data_apres,
            "Situação": situacao,
            "Link": link,
        })
    return rows


def scrape_all(params_base, max_paginas=10, progress_bar=None):
    all_rows = []
    for pagina in range(1, max_paginas + 1):
        params = {**params_base, "p": pagina}
        soup = fetch_page(params)
        if soup is None:
            break
        rows = parse_rows(soup)
        if not rows:
            break
        all_rows.extend(rows)
        if progress_bar:
            progress_bar.progress(min(pagina / max_paginas, 1.0),
                                  text=f"Coletando página {pagina}…")
        time.sleep(0.4)   # respeitar o servidor
    return all_rows


# ── Exportação para Excel ────────────────────────────────────────────────────

def to_excel(df: pd.DataFrame) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = "Proposições"

    header_fill = PatternFill("solid", start_color="1F3864")
    header_font = Font(name="Arial", bold=True, color="FFFFFF", size=11)
    link_font = Font(name="Arial", color="1155CC", underline="single", size=10)
    body_font = Font(name="Arial", size=10)
    thin = Side(style="thin", color="CCCCCC")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    columns = list(df.columns)
    for col_idx, col_name in enumerate(columns, 1):
        cell = ws.cell(row=1, column=col_idx, value=col_name)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
    ws.row_dimensions[1].height = 28

    link_col = columns.index("Link") + 1 if "Link" in columns else None

    for row_idx, row in enumerate(df.itertuples(index=False), 2):
        for col_idx, value in enumerate(row, 1):
            cell = ws.cell(row=row_idx, column=col_idx)
            if col_idx == link_col and value:
                cell.value = "Abrir"
                cell.hyperlink = value
                cell.font = link_font
            else:
                cell.value = value
                cell.font = body_font
            cell.alignment = Alignment(vertical="top", wrap_text=(col_idx == 2))
            cell.border = border
        ws.row_dimensions[row_idx].height = 40 if len(str(row[1])) > 80 else 22

    col_widths = {"Proposição": 18, "Ementa": 60, "Autor": 30,
                  "Data de Apresentação": 22, "Situação": 28, "Link": 12}
    for col_idx, col_name in enumerate(columns, 1):
        ws.column_dimensions[get_column_letter(col_idx)].width = col_widths.get(col_name, 20)

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ── Interface ────────────────────────────────────────────────────────────────

st.title("🏛️ Busca de Proposições – Senado Federal")
st.caption("Fonte: [senado.leg.br](https://www25.senado.leg.br/web/atividade/materias)")

with st.expander("ℹ️ Como usar", expanded=False):
    st.markdown(
        """
        Preencha um ou mais filtros abaixo e clique em **Buscar**.  
        Os resultados serão exibidos na tela e você poderá baixar um arquivo **Excel** 
        com link clicável para cada proposição.

        > **Dica:** deixe os campos em branco para ampliar a busca.  
        > A ferramenta coleta até **10 páginas** (~200 resultados) por consulta.
        """
    )

# ── Formulário de busca ─────────────────────────────────────────────────────
with st.form("form_busca"):
    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        termo = st.text_input("🔍 Termo de busca (palavra-chave / ementa)",
                              placeholder="Ex.: meio ambiente, saúde pública…")
    with col2:
        tipo = st.selectbox("📄 Tipo de proposição", TIPOS_PROPOSICAO,
                            format_func=lambda x: x if x else "— Todos —")
    with col3:
        situacao = st.selectbox("📌 Situação", SITUACOES,
                                format_func=lambda x: x if x else "— Todas —")

    col4, col5, col6 = st.columns([2, 1, 1])
    with col4:
        autor = st.text_input("👤 Autor (nome ou partido)",
                              placeholder="Ex.: Rodrigo Pacheco, PT…")
    with col5:
        ano_ini = st.number_input("Ano inicial", min_value=1946,
                                  max_value=date.today().year,
                                  value=2020, step=1)
    with col6:
        ano_fim = st.number_input("Ano final", min_value=1946,
                                  max_value=date.today().year,
                                  value=date.today().year, step=1)

    col7, col8, col9 = st.columns([1, 1, 2])
    with col7:
        data_ini = st.date_input("📅 Data de apresentação – início",
                                 value=None, format="DD/MM/YYYY")
    with col8:
        data_fim = st.date_input("📅 Data de apresentação – fim",
                                 value=None, format="DD/MM/YYYY")
    with col9:
        max_pag = st.slider("Máximo de páginas a coletar", 1, 20, 5,
                            help="Cada página contém ~20 resultados.")

    submitted = st.form_submit_button("🔎 Buscar", use_container_width=True,
                                      type="primary")

# ── Execução da busca ───────────────────────────────────────────────────────
if submitted:
    if not any([termo, tipo, autor, situacao]):
        st.warning("Preencha ao menos um critério de busca.")
    else:
        params_base = build_params(
            termo=termo.strip() if termo else "",
            tipo=tipo,
            ano_ini=int(ano_ini),
            ano_fim=int(ano_fim),
            autor=autor.strip() if autor else "",
            situacao=situacao,
            data_ini=data_ini,
            data_fim=data_fim,
        )

        st.info("Realizando busca no Senado Federal… aguarde.")
        pb = st.progress(0, text="Iniciando…")

        resultados = scrape_all(params_base, max_paginas=max_pag, progress_bar=pb)
        pb.empty()

        if not resultados:
            st.warning(
                "Nenhuma proposição encontrada com os filtros informados. "
                "Tente ampliar os critérios de busca."
            )
        else:
            df = pd.DataFrame(resultados)
            st.success(f"✅ **{len(df)}** proposição(ões) encontrada(s).")

            # Preview
            st.dataframe(
                df.drop(columns=["Link"]),
                use_container_width=True,
                height=420,
            )

            # Download Excel
            excel_bytes = to_excel(df)
            st.download_button(
                label="⬇️ Baixar resultado em Excel (.xlsx)",
                data=excel_bytes,
                file_name=f"proposicoes_senado_{date.today():%Y%m%d}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )

            # Links rápidos
            with st.expander("🔗 Links das proposições encontradas"):
                for _, row in df.iterrows():
                    if row["Link"]:
                        st.markdown(f"- [{row['Proposição']}]({row['Link']}) — {row['Ementa'][:80]}…")
