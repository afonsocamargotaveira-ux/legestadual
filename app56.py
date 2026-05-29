import streamlit as st
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import pandas as pd
from io import BytesIO
from xml.etree import ElementTree as ET
import urllib.parse
import re
from bs4 import BeautifulSoup

# ── Configuração da página ──────────────────────────────────────────────────
st.set_page_config(
    page_title="Busca de Legislação Estadual – LexML",
    page_icon="⚖️",
    layout="wide",
)

st.title("⚖️ Busca de Legislação Estadual – LexML")
st.markdown(
    "Pesquise legislação estadual brasileira diretamente na base de dados do "
    "[LexML Brasil](https://www.lexml.gov.br/) e exporte os resultados para Excel."
)

# ── Constantes ───────────────────────────────────────────────────────────────
LEXML_SRU = "https://www.lexml.gov.br/busca/SRU"  # endpoint primário (histórico)
LEXML_SRU_ALT = "https://www.lexml.gov.br/pesquisa/SRU"  # endpoint alternativo
LEXML_BUSCA_HTML = "https://www.lexml.gov.br/busca"       # fallback HTML

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
}

NS = {
    "srw": "http://www.loc.gov/zing/srw/",
    "dc":  "http://purl.org/dc/elements/1.1/",
    "dcterms": "http://purl.org/dc/terms/",
}

# ── Mapeamento de estados ────────────────────────────────────────────────────
ESTADOS = {
    "Todos os estados": "",
    "Acre (AC)": "br;s:ac",
    "Alagoas (AL)": "br;s:al",
    "Amapá (AP)": "br;s:ap",
    "Amazonas (AM)": "br;s:am",
    "Bahia (BA)": "br;s:ba",
    "Ceará (CE)": "br;s:ce",
    "Distrito Federal (DF)": "br;s:df",
    "Espírito Santo (ES)": "br;s:es",
    "Goiás (GO)": "br;s:go",
    "Maranhão (MA)": "br;s:ma",
    "Mato Grosso (MT)": "br;s:mt",
    "Mato Grosso do Sul (MS)": "br;s:ms",
    "Minas Gerais (MG)": "br;s:mg",
    "Pará (PA)": "br;s:pa",
    "Paraíba (PB)": "br;s:pb",
    "Paraná (PR)": "br;s:pr",
    "Pernambuco (PE)": "br;s:pe",
    "Piauí (PI)": "br;s:pi",
    "Rio de Janeiro (RJ)": "br;s:rj",
    "Rio Grande do Norte (RN)": "br;s:rn",
    "Rio Grande do Sul (RS)": "br;s:rs",
    "Rondônia (RO)": "br;s:ro",
    "Roraima (RR)": "br;s:rr",
    "Santa Catarina (SC)": "br;s:sc",
    "São Paulo (SP)": "br;s:sp",
    "Sergipe (SE)": "br;s:se",
    "Tocantins (TO)": "br;s:to",
}

# Mapa inverso: código → nome legível
CODIGO_PARA_NOME = {v: k.split(" (")[0] for k, v in ESTADOS.items() if v}

TIPOS_NORMA = {
    "Todos": "",
    "Lei": "lei",
    "Lei Complementar": "lei.complementar",
    "Decreto": "decreto",
    "Decreto-Lei": "decreto.lei",
    "Resolução": "resolucao",
    "Portaria": "portaria",
}

# ── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("🔎 Parâmetros de busca")

    tema = st.text_input(
        "Tema / palavras-chave *",
        placeholder="Ex: meio ambiente, saúde pública, ICMS…",
    )
    estado_selecionado = st.selectbox("Estado", list(ESTADOS.keys()), index=0)
    tipo_norma = st.selectbox("Tipo de norma", list(TIPOS_NORMA.keys()), index=0)
    max_resultados = st.slider(
        "Máximo de resultados", min_value=10, max_value=200, value=50, step=10
    )
    buscar = st.button("🔍 Buscar", use_container_width=True, type="primary")

    st.divider()
    st.caption(
        "**Dica:** O LexML pode bloquear buscas automatizadas. "
        "Se ocorrer erro, aguarde alguns segundos e tente novamente."
    )

# ── Funções auxiliares ───────────────────────────────────────────────────────

def criar_sessao() -> requests.Session:
    """Sessão com retry automático e headers de browser."""
    session = requests.Session()
    retry = Retry(total=3, backoff_factor=1.5,
                  status_forcelist=[429, 500, 502, 503, 504])
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update(HEADERS)
    return session


def montar_query_cql(tema: str, localidade: str, tipo: str) -> str:
    """Monta a query CQL para o endpoint SRU do LexML."""
    partes = []
    if tema:
        t = tema.replace('"', '')
        partes.append(f'(dc.title any "{t}" or dc.description any "{t}")')
    if localidade:
        partes.append(f'lex.localidade = "{localidade}"')
    if tipo:
        partes.append(f'lex.tipoDocumento = "{tipo}"')
    if not localidade:
        partes.append('lex.autoridade = "estadual"')
    return " and ".join(partes) if partes else 'dc.title any ""'


def nome_localidade(codigo: str) -> str:
    """Converte código de localidade para nome legível."""
    if not codigo:
        return codigo
    # tenta mapa direto
    if codigo in CODIGO_PARA_NOME:
        return CODIGO_PARA_NOME[codigo]
    # extrai sigla do estado do código (ex: "br;s:ba" → "Bahia")
    m = re.search(r"s:(\w+)", codigo)
    if m:
        sigla = m.group(1).upper()
        for k, v in ESTADOS.items():
            if f"({sigla})" in k:
                return k.split(" (")[0]
    return codigo


def extrair_registro_xml(record_el) -> dict | None:
    """Extrai campos de um <srw:record> retornado pelo endpoint SRU."""
    data = record_el.find(".//srw:recordData", NS)
    if data is None:
        return None

    def txt(tag, ns="dc"):
        prefixes = {
            "dc": "http://purl.org/dc/elements/1.1/",
            "dcterms": "http://purl.org/dc/terms/",
        }
        el = data.find(f"{{{prefixes[ns]}}}{tag}") if ns in prefixes else None
        # fallback: busca sem namespace
        if el is None:
            el = data.find(f".//{tag}")
        return el.text.strip() if el is not None and el.text else ""

    # Campos sem namespace (schema próprio do LexML)
    def txtn(tag):
        el = data.find(f".//{tag}")
        return el.text.strip() if el is not None and el.text else ""

    localidade_raw = txtn("localidade") or txt("spatial", "dcterms") or txt("coverage")
    localidade = localidade_raw or nome_localidade(txtn("urn").split(":")[2] if txtn("urn") else "")

    titulo = txt("title") or txtn("dc:title")
    ementa = txt("description") or txtn("dc:description")

    # Monta link a partir da URN
    urn = txtn("urn") or txtn("identifier") or txt("identifier")
    if urn and urn.startswith("urn:lex:"):
        link = f"https://www.lexml.gov.br/urn/{urllib.parse.quote(urn, safe=':;')}"
    elif urn and urn.startswith("http"):
        link = urn
    elif urn:
        link = f"https://www.lexml.gov.br/urn/{urllib.parse.quote(urn, safe=':;')}"
    else:
        link = ""

    if not titulo and not ementa:
        return None

    return {"Localidade": localidade, "Título": titulo, "Ementa": ementa, "Link": link}


def buscar_via_sru(session, query: str, max_res: int) -> tuple[list[dict], str | None]:
    """
    Tenta busca via endpoint SRU (primário e alternativo).
    Retorna (lista_de_resultados, mensagem_de_erro_ou_None).
    """
    endpoints = [LEXML_SRU, LEXML_SRU_ALT]
    tamanho_pagina = min(20, max_res)
    resultados: list[dict] = []
    erro_msg = None

    barra = st.progress(0, text="Conectando ao LexML…")

    for endpoint in endpoints:
        resultados = []
        inicio = 1
        erro_msg = None

        while len(resultados) < max_res:
            params = {
                "operation": "searchRetrieve",
                "version": "1.1",
                "query": query,
                "startRecord": inicio,
                "maximumRecords": tamanho_pagina,
            }
            try:
                resp = session.get(endpoint, params=params, timeout=25)
                if resp.status_code in (403, 404, 410):
                    erro_msg = f"Endpoint `{endpoint}` retornou HTTP {resp.status_code}."
                    break
                resp.raise_for_status()
            except requests.RequestException as e:
                erro_msg = str(e)
                break

            # Verifica se a resposta é XML válido
            content_type = resp.headers.get("content-type", "")
            if "xml" not in content_type and not resp.text.strip().startswith("<"):
                erro_msg = f"Endpoint `{endpoint}` não retornou XML (recebeu: {content_type})."
                break

            try:
                root = ET.fromstring(resp.content)
            except ET.ParseError as e:
                erro_msg = f"Erro ao interpretar XML: {e}"
                break

            total_el = root.find(".//srw:numberOfRecords", NS)
            total = int(total_el.text) if total_el is not None and total_el.text else 0
            if total == 0:
                break

            registros = root.findall(".//srw:record", NS)
            if not registros:
                break

            for rec in registros:
                dados = extrair_registro_xml(rec)
                if dados:
                    resultados.append(dados)

            inicio += tamanho_pagina
            prog = min(len(resultados) / max(max_res, 1), 1.0)
            barra.progress(prog, text=f"{len(resultados)} de {min(total, max_res)} registros…")

            if inicio > total or len(resultados) >= max_res:
                break

        if not erro_msg:
            break  # sucesso com este endpoint

    barra.empty()
    return resultados[:max_res], erro_msg


def buscar_via_html(session, tema: str, localidade: str, tipo: str,
                    max_res: int) -> tuple[list[dict], str | None]:
    """
    Fallback: raspa a interface HTML do LexML quando a API SRU falha.
    Retorna (lista_de_resultados, mensagem_de_erro_ou_None).
    """
    resultados: list[dict] = []
    pagina = 1
    barra = st.progress(0, text="Buscando via interface web do LexML…")

    # Parâmetros da interface web (inspecionados no site)
    params_base: dict = {"pesquisaLivre": tema}
    if localidade:
        params_base["facet-localidade"] = f"Estados::{nome_localidade(localidade)}"
    if tipo:
        params_base["facet-tipoDocumento"] = f"Legislação::{tipo.capitalize()}"

    while len(resultados) < max_res:
        params = {**params_base, "p": pagina}
        try:
            resp = session.get(LEXML_BUSCA_HTML, params=params, timeout=25)
            resp.raise_for_status()
        except requests.RequestException as e:
            barra.empty()
            return resultados, str(e)

        soup = BeautifulSoup(resp.text, "html.parser")

        # Cada resultado fica num elemento com classe "resultadoBusca" ou "resultado"
        items = (
            soup.select("div.resultadoBusca")
            or soup.select("li.resultado")
            or soup.select("div.resultado")
            or soup.select("article.resultado")
        )

        if not items:
            # tenta extrair de forma genérica por links com URN
            items_urn = soup.find_all("a", href=re.compile(r"/urn/urn:lex"))
            if not items_urn:
                barra.empty()
                return resultados, (
                    "Não foi possível interpretar a página de resultados do LexML. "
                    "O layout do site pode ter mudado."
                )
            for a in items_urn[:max_res - len(resultados)]:
                href = a.get("href", "")
                titulo = a.get_text(strip=True)
                link = href if href.startswith("http") else f"https://www.lexml.gov.br{href}"
                # tenta pegar ementa no próximo sibling
                ementa_el = a.find_next("span") or a.find_next("p")
                ementa = ementa_el.get_text(strip=True) if ementa_el else ""
                resultados.append({
                    "Localidade": "",
                    "Título": titulo,
                    "Ementa": ementa,
                    "Link": link,
                })
            break

        for item in items:
            if len(resultados) >= max_res:
                break
            a_tag = item.find("a", href=re.compile(r"urn:lex|/urn/"))
            titulo = a_tag.get_text(strip=True) if a_tag else item.get_text(" ", strip=True)[:120]
            href = a_tag.get("href", "") if a_tag else ""
            link = href if href.startswith("http") else f"https://www.lexml.gov.br{href}"

            ementa_el = (
                item.select_one(".ementa")
                or item.select_one(".descricao")
                or item.select_one("p")
            )
            ementa = ementa_el.get_text(strip=True) if ementa_el else ""

            loc_el = item.select_one(".localidade") or item.select_one(".estado")
            localidade_txt = loc_el.get_text(strip=True) if loc_el else nome_localidade(localidade)

            resultados.append({
                "Localidade": localidade_txt,
                "Título": titulo,
                "Ementa": ementa,
                "Link": link,
            })

        barra.progress(min(len(resultados) / max(max_res, 1), 1.0),
                       text=f"{len(resultados)} resultados coletados…")

        # Verifica se há próxima página
        prox = soup.select_one("a.proxima") or soup.select_one('a[rel="next"]')
        if not prox or len(resultados) >= max_res:
            break
        pagina += 1

    barra.empty()
    return resultados[:max_res], None


def gerar_excel(df: pd.DataFrame) -> bytes:
    """Gera arquivo .xlsx formatado em memória."""
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Legislação")

        wb = writer.book
        ws = writer.sheets["Legislação"]

        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter

        header_font  = Font(name="Arial", bold=True, color="FFFFFF", size=11)
        header_fill  = PatternFill("solid", fgColor="1F4E79")
        header_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
        thin   = Side(style="thin", color="CCCCCC")
        border = Border(left=thin, right=thin, top=thin, bottom=thin)

        for col_idx in range(1, len(df.columns) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.font  = header_font
            cell.fill  = header_fill
            cell.alignment = header_align
            cell.border = border

        row_font   = Font(name="Arial", size=10)
        alt_fill   = PatternFill("solid", fgColor="EBF3FB")
        align_wrap = Alignment(vertical="top", wrap_text=True)
        align_link = Alignment(vertical="top", wrap_text=False)

        col_widths = {"Localidade": 22, "Título": 45, "Ementa": 60, "Link": 55}

        for row_idx in range(2, len(df) + 2):
            fill = alt_fill if row_idx % 2 == 0 else None
            for col_idx, col_name in enumerate(df.columns, 1):
                cell = ws.cell(row=row_idx, column=col_idx)
                cell.font   = row_font
                cell.border = border
                cell.alignment = align_link if col_name == "Link" else align_wrap
                if fill:
                    cell.fill = fill

        for col_idx, col_name in enumerate(df.columns, 1):
            ws.column_dimensions[get_column_letter(col_idx)].width = col_widths.get(col_name, 30)

        ws.row_dimensions[1].height = 30
        ws.freeze_panes = "A2"

    return output.getvalue()


# ── Lógica principal ─────────────────────────────────────────────────────────
if buscar:
    if not tema.strip():
        st.warning("⚠️ Por favor, informe ao menos um tema ou palavra-chave.")
    else:
        localidade = ESTADOS[estado_selecionado]
        tipo = TIPOS_NORMA[tipo_norma]
        query_cql = montar_query_cql(tema.strip(), localidade, tipo)

        with st.expander("🔧 Detalhes técnicos da busca", expanded=False):
            st.code(f"Query CQL: {query_cql}", language="text")
            st.code(f"Endpoints tentados:\n  1. {LEXML_SRU}\n  2. {LEXML_SRU_ALT}\n  3. {LEXML_BUSCA_HTML} (fallback HTML)", language="text")

        session = criar_sessao()

        with st.spinner("Buscando legislação no LexML…"):
            registros, erro_sru = buscar_via_sru(session, query_cql, max_resultados)

        if not registros:
            if erro_sru:
                st.warning(
                    f"⚠️ API SRU indisponível ({erro_sru}). "
                    "Tentando via interface web do LexML…"
                )
            with st.spinner("Usando modo alternativo (scraping HTML)…"):
                registros, erro_html = buscar_via_html(
                    session, tema.strip(), localidade, tipo, max_resultados
                )
            if erro_html:
                st.error(
                    f"❌ Falha na busca alternativa: {erro_html}\n\n"
                    "**Possíveis causas:**\n"
                    "- O LexML está temporariamente fora do ar\n"
                    "- A rede está bloqueando o acesso (firewall / proxy corporativo)\n"
                    "- O site mudou seu layout\n\n"
                    "Acesse diretamente: https://www.lexml.gov.br/busca"
                )
                st.stop()

        if not registros:
            st.info("ℹ️ Nenhum resultado encontrado. Tente outros termos ou parâmetros.")
        else:
            df = pd.DataFrame(registros, columns=["Localidade", "Título", "Ementa", "Link"])
            st.success(f"✅ {len(df)} resultado(s) encontrado(s).")

            st.dataframe(
                df,
                use_container_width=True,
                column_config={
                    "Link": st.column_config.LinkColumn("Link", display_text="Abrir ↗"),
                },
                height=400,
            )

            xlsx_bytes = gerar_excel(df)
            nome_arquivo = f"legislacao_{tema.replace(' ', '_')[:30]}.xlsx"

            st.download_button(
                label="📥 Baixar resultados em Excel",
                data=xlsx_bytes,
                file_name=nome_arquivo,
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
                type="primary",
            )

# ── Rodapé ───────────────────────────────────────────────────────────────────
st.divider()
st.caption(
    "Dados obtidos via API SRU e interface web do [LexML Brasil](https://www.lexml.gov.br/). "
    "Este aplicativo não possui vínculo oficial com o LexML ou qualquer órgão governamental."
)
