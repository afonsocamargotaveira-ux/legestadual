# app.py
# Calculadora Financeira Web Avançada com Streamlit
# Execute com:
# streamlit run app.py

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go

st.set_page_config(
    page_title="Calculadora Financeira Avançada",
    page_icon="💰",
    layout="wide"
)

st.title("💰 Calculadora Financeira Avançada")
st.markdown("Simulação completa de investimentos, juros compostos e financiamentos.")

# SIDEBAR
st.sidebar.header("⚙️ Configurações")

tipo = st.sidebar.selectbox(
    "Escolha o cálculo:",
    [
        "Investimento com Aportes",
        "Financiamento",
        "Valor Futuro",
        "Valor Presente"
    ]
)

# =========================
# INVESTIMENTO
# =========================
if tipo == "Investimento com Aportes":

    st.header("📈 Simulador de Investimentos")

    col1, col2, col3 = st.columns(3)

    with col1:
        valor_inicial = st.number_input(
            "Valor Inicial (R$)",
            min_value=0.0,
            value=1000.0,
            step=100.0
        )

    with col2:
        aporte_mensal = st.number_input(
            "Aporte Mensal (R$)",
            min_value=0.0,
            value=500.0,
            step=50.0
        )

    with col3:
        taxa = st.number_input(
            "Taxa de Juros Mensal (%)",
            min_value=0.0,
            value=1.0,
            step=0.1
        )

    prazo = st.slider(
        "Prazo (meses)",
        min_value=1,
        max_value=600,
        value=120
    )

    taxa_decimal = taxa / 100

    saldo = valor_inicial
    dados = []

    for mes in range(1, prazo + 1):

        juros = saldo * taxa_decimal
        saldo += juros + aporte_mensal

        investido = valor_inicial + (aporte_mensal * mes)

        dados.append({
            "Mês": mes,
            "Saldo": round(saldo, 2),
            "Total Investido": round(investido, 2),
            "Juros Acumulados": round(saldo - investido, 2)
        })

    df = pd.DataFrame(dados)

    saldo_final = df["Saldo"].iloc[-1]
    total_investido = df["Total Investido"].iloc[-1]
    juros_total = df["Juros Acumulados"].iloc[-1]

    # MÉTRICAS
    c1, c2, c3 = st.columns(3)

    c1.metric(
        "💵 Saldo Final",
        f"R$ {saldo_final:,.2f}"
    )

    c2.metric(
        "📥 Total Investido",
        f"R$ {total_investido:,.2f}"
    )

    c3.metric(
        "📈 Juros Ganhos",
        f"R$ {juros_total:,.2f}"
    )

    st.divider()

    # GRÁFICO
    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=df["Mês"],
        y=df["Saldo"],
        mode='lines',
        name='Saldo Total'
    ))

    fig.add_trace(go.Scatter(
        x=df["Mês"],
        y=df["Total Investido"],
        mode='lines',
        name='Valor Investido'
    ))

    fig.update_layout(
        title="Evolução do Investimento",
        xaxis_title="Meses",
        yaxis_title="Valor (R$)",
        hovermode="x unified",
        height=600
    )

    st.plotly_chart(fig, use_container_width=True)

    st.subheader("📋 Tabela Completa")
    st.dataframe(df, use_container_width=True)

    # DOWNLOAD
    excel = "simulacao_investimento.xlsx"

    with pd.ExcelWriter(excel, engine="openpyxl") as writer:
        df.to_excel(writer, index=False)

    with open(excel, "rb") as file:
        st.download_button(
            label="📥 Baixar Excel",
            data=file,
            file_name=excel,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

# =========================
# FINANCIAMENTO
# =========================
elif tipo == "Financiamento":

    st.header("🏦 Simulador de Financiamento")

    col1, col2, col3 = st.columns(3)

    with col1:
        valor = st.number_input(
            "Valor Financiado (R$)",
            min_value=0.0,
            value=200000.0
        )

    with col2:
        taxa = st.number_input(
            "Taxa de Juros Mensal (%)",
            min_value=0.0,
            value=1.0
        )

    with col3:
        parcelas = st.number_input(
            "Número de Parcelas",
            min_value=1,
            value=360
        )

    taxa_decimal = taxa / 100

    parcela = (
        valor *
        (taxa_decimal * (1 + taxa_decimal) ** parcelas)
        /
        ((1 + taxa_decimal) ** parcelas - 1)
    )

    saldo = valor
    dados = []

    for mes in range(1, parcelas + 1):

        juros = saldo * taxa_decimal
        amortizacao = parcela - juros
        saldo -= amortizacao

        saldo = max(saldo, 0)

        dados.append({
            "Parcela": mes,
            "Prestação": round(parcela, 2),
            "Juros": round(juros, 2),
            "Amortização": round(amortizacao, 2),
            "Saldo Devedor": round(saldo, 2)
        })

    df = pd.DataFrame(dados)

    total_pago = df["Prestação"].sum()
    total_juros = df["Juros"].sum()

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "💳 Prestação",
        f"R$ {parcela:,.2f}"
    )

    c2.metric(
        "💰 Total Pago",
        f"R$ {total_pago:,.2f}"
    )

    c3.metric(
        "📈 Total em Juros",
        f"R$ {total_juros:,.2f}"
    )

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=df["Parcela"],
        y=df["Saldo Devedor"],
        mode='lines',
        name='Saldo Devedor'
    ))

    fig.update_layout(
        title="Evolução do Saldo Devedor",
        xaxis_title="Parcelas",
        yaxis_title="Saldo (R$)",
        height=600
    )

    st.plotly_chart(fig, use_container_width=True)

    st.dataframe(df, use_container_width=True)

# =========================
# VALOR FUTURO
# =========================
elif tipo == "Valor Futuro":

    st.header("🔮 Cálculo de Valor Futuro")

    vp = st.number_input("Valor Presente (R$)", value=1000.0)
    taxa = st.number_input("Taxa (%)", value=1.0)
    periodo = st.number_input("Períodos", value=12)

    vf = vp * ((1 + taxa / 100) ** periodo)

    st.success(f"Valor Futuro: R$ {vf:,.2f}")

# =========================
# VALOR PRESENTE
# =========================
elif tipo == "Valor Presente":

    st.header("⏳ Cálculo de Valor Presente")

    vf = st.number_input("Valor Futuro (R$)", value=10000.0)
    taxa = st.number_input("Taxa (%)", value=1.0)
    periodo = st.number_input("Períodos", value=12)

    vp = vf / ((1 + taxa / 100) ** periodo)

    st.success(f"Valor Presente: R$ {vp:,.2f}")

# RODAPÉ
st.divider()
st.caption("Desenvolvido em Streamlit • Calculadora Financeira Avançada")