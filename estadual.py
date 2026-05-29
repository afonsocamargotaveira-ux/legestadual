import streamlit as st
import pandas as pd
from urllib.parse import quote
from pathlib import Path

# Caminho sempre relativo ao próprio estadual.py, independente de onde o terminal está
XLSX_PATH = Path(__file__).parent / "nova.xlsx"

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Sistema de Busca Legislativa",
    page_icon="⚖️",
    layout="wide",
)

# ── CSS ───────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .main-title {
        font-size: 2rem;
        font-weight: 700;
        color: #1a3a5c;
        margin-bottom: 0.2rem;
    }
    .subtitle {
        color: #555;
        margin-bottom: 1.5rem;
        font-size: 0.95rem;
    }
    .section-header {
        background: #1a3a5c;
        color: white;
        padding: 0.5rem 1rem;
        border-radius: 6px;
        font-weight: 600;
        margin-bottom: 0.5rem;
        font-size: 1.05rem;
    }
    .result-card {
        background: #f8f9fc;
        border: 1px solid #dde3f0;
        border-left: 4px solid #2563eb;
        border-radius: 6px;
        padding: 0.75rem 1rem;
        margin-bottom: 0.5rem;
    }
    .result-card a {
        color: #2563eb;
        font-weight: 600;
        text-decoration: none;
    }
    .result-card a:hover { text-decoration: underline; }
    .tag {
        display: inline-block;
        background: #e0eaff;
        color: #1a3a5c;
        border-radius: 4px;
        padding: 1px 8px;
        font-size: 0.78rem;
        margin-right: 6px;
    }
    .no-results {
        color: #888;
        font-style: italic;
        padding: 0.5rem 0;
    }
</style>
""", unsafe_allow_html=True)


# ── Load & parse data ─────────────────────────────────────────────────────────
@st.cache_data
def load_data():
    xls = pd.read_excel(XLSX_PATH, sheet_name=None)

    # ── Federal ──────────────────────────────────────────────────────────────
    federal_raw = xls["federal"]
    federal = federal_raw[["Fonte", "Termos", "Resultado", "Link"]].copy()
    federal.columns = ["fonte", "termos", "resultado", "link"]
    federal = federal.dropna(subset=["fonte", "link"])
    federal["categoria"] = "Federal"
    federal["subcategoria"] = federal["fonte"]

    # ── Estadual ─────────────────────────────────────────────────────────────
    estadual_raw = xls["estadual"]
    estadual = estadual_raw[["Estado", "Termo", "concatenar"]].copy()
    estadual.columns = ["subcategoria", "termos", "link"]
    estadual = estadual.dropna(subset=["subcategoria", "link"])
    estadual["categoria"] = "Estadual"
    estadual["fonte"] = estadual["subcategoria"]
    estadual["resultado"] = "clique aqui"

    # ── Consultoria ───────────────────────────────────────────────────────────
    cons_raw = xls["consultoria"]
    cons = cons_raw[["Consultoria", "Termo", "Resultado", "Busca "]].copy()
    cons.columns = ["subcategoria", "termos", "resultado", "link"]
    cons = cons.dropna(subset=["subcategoria", "link"])
    cons["categoria"] = "Consultoria"
    cons["fonte"] = cons["subcategoria"].map({"CD": "Câmara dos Deputados", "SF": "Senado Federal"}).fillna(cons["subcategoria"])

    # ── Estrangeira ───────────────────────────────────────────────────────────
    ext_raw = xls["estrangeira"]
    # Real data starts at row 123 (index) with proper País column
    ext_clean = ext_raw.iloc[123:].copy()
    ext_clean.columns = ["pais", "sub", "termos", "resultado", "link"]
    ext_clean = ext_clean.dropna(subset=["link"])
    ext_clean = ext_clean[ext_clean["link"].astype(str).str.startswith("http")]
    # Forward-fill país
    ext_clean["pais"] = ext_clean["pais"].replace("NaN", pd.NA).ffill()
    # Sub-region (state for USA entries)
    ext_clean["subcategoria"] = ext_clean.apply(
        lambda r: r["sub"] if pd.notna(r["sub"]) and str(r["sub"]) not in ["NaN", "nan"] else str(r["pais"]),
        axis=1,
    )
    ext_clean["categoria"] = "Estrangeira"
    ext_clean["fonte"] = ext_clean["pais"].fillna("").astype(str)
    ext_clean = ext_clean.rename(columns={"termos": "termos"})[
        ["categoria", "fonte", "subcategoria", "termos", "resultado", "link"]
    ]

    # ── Merge ─────────────────────────────────────────────────────────────────
    cols = ["categoria", "fonte", "subcategoria", "termos", "resultado", "link"]
    all_rows = []
    for df in [federal[cols], estadual[cols], cons[cols], ext_clean[cols]]:
        all_rows.append(df)
    combined = pd.concat(all_rows, ignore_index=True)
    combined["link"] = combined["link"].astype(str).str.strip()
    combined["termos"] = combined["termos"].astype(str).str.strip()
    return combined


# ── Rebuild URL with user term ────────────────────────────────────────────────
def rebuild_url(original_url: str, old_term: str, new_term: str) -> str:
    """Replace the search term inside a pre-built Google URL."""
    if not new_term or new_term == old_term:
        return original_url
    encoded_old = quote(old_term, safe="")
    # Try encoded form first
    new_url = original_url.replace(encoded_old, quote(new_term, safe=""))
    if new_url != original_url:
        return new_url
    # Fallback: literal replacement
    return original_url.replace(old_term, new_term)


# ── App ───────────────────────────────────────────────────────────────────────
st.markdown('<div class="main-title">⚖️ Sistema de Busca Legislativa</div>', unsafe_allow_html=True)
st.markdown('<div class="subtitle">Pesquise legislação federal, estadual, estrangeira e trabalhos de consultoria</div>', unsafe_allow_html=True)

df = load_data()

# ── Sidebar filters ───────────────────────────────────────────────────────────
with st.sidebar:
    st.header("🔍 Filtros")

    search_term = st.text_input(
        "Termo de busca",
        value="",
        placeholder="Ex: animal, meio ambiente…",
        help="Deixe em branco para ver todos os links com o termo padrão da planilha.",
    )

    categorias = ["Todas"] + sorted(df["categoria"].unique().tolist())
    cat_sel = st.selectbox("Categoria", categorias)

    if cat_sel != "Todas":
        fontes = ["Todas"] + sorted(df[df["categoria"] == cat_sel]["fonte"].dropna().unique().tolist())
        fonte_sel = st.selectbox("Fonte / País", fontes)
    else:
        fonte_sel = "Todas"

    st.markdown("---")
    st.caption("Os links abrem o Google com o termo inserido dentro do site-alvo.")

# ── Filter rows ───────────────────────────────────────────────────────────────
filtered = df.copy()
if cat_sel != "Todas":
    filtered = filtered[filtered["categoria"] == cat_sel]
if fonte_sel != "Todas":
    filtered = filtered[filtered["fonte"] == fonte_sel]

# ── Stats ─────────────────────────────────────────────────────────────────────
col1, col2, col3, col4 = st.columns(4)
counts = df["categoria"].value_counts()
col1.metric("Federal", counts.get("Federal", 0))
col2.metric("Estadual", counts.get("Estadual", 0))
col3.metric("Consultoria", counts.get("Consultoria", 0))
col4.metric("Estrangeira", counts.get("Estrangeira", 0))

st.divider()

# ── Results ───────────────────────────────────────────────────────────────────
if filtered.empty:
    st.markdown('<p class="no-results">Nenhum resultado encontrado para os filtros selecionados.</p>', unsafe_allow_html=True)
else:
    # Group by categoria → fonte
    for categoria in filtered["categoria"].unique():
        st.markdown(f'<div class="section-header">🗂 {categoria}</div>', unsafe_allow_html=True)
        cat_df = filtered[filtered["categoria"] == categoria]

        for fonte in cat_df["fonte"].dropna().unique():
            fonte_df = cat_df[cat_df["fonte"] == fonte]
            with st.expander(f"**{fonte}** — {len(fonte_df)} link(s)", expanded=(len(filtered) <= 30)):
                for _, row in fonte_df.iterrows():
                    original_term = str(row["termos"])
                    # Build final URL (with user-supplied term if provided)
                    if search_term.strip():
                        final_url = rebuild_url(str(row["link"]), original_term, search_term.strip())
                        display_term = search_term.strip()
                    else:
                        final_url = str(row["link"])
                        display_term = original_term

                    label = str(row["subcategoria"]) if str(row["subcategoria"]) != str(fonte) else fonte
                    st.markdown(
                        f"""
                        <div class="result-card">
                            <span class="tag">{label}</span>
                            <a href="{final_url}" target="_blank">🔗 Buscar: <em>{display_term}</em></a>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

# ── Footer ────────────────────────────────────────────────────────────────────
st.divider()
st.caption("Fonte: nova.xlsx · Sistema de busca legislativa via Google · Links abrem em nova aba")
