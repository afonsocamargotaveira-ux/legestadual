import streamlit as st
import pandas as pd
st.set_page_config (page_title="Olá, Mundo!")
with st.container():
    st.subheader("Olá!!")
st.title("Como está?")
st.write("[Clique aqui!](https://camaranet.camara.gov.br)")
with st.container():
 st.write("---") 
 dados = pd.read_csv("resultados.csv")
st.area_chart(dados,x="Data",y="Contratos")