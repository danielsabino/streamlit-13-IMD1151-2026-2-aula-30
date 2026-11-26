"""
Passo 4: filtros na barra lateral.

Rodar:  streamlit run passo_04_filtros.py

Conceito: o valor retornado pelo widget é armazenado em uma variável, usado
para filtrar o DataFrame e, em seguida, para gerar a visualização. A cada
alteração do filtro, o script é reexecutado e todos os elementos que dependem
desse valor são recalculados.
"""
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ARQUIVO = Path(__file__).parent / "dados" / "energia_ufrn.csv"


@st.cache_data
def carregar_dados():
    return pd.read_csv(ARQUIVO, parse_dates=["data"])


df = carregar_dados()

# --- Barra lateral: os elementos do bloco "with st.sidebar" ficam à esquerda ---
with st.sidebar:
    st.header("Filtros")
    anos = st.slider("Período", int(df["ano"].min()), int(df["ano"].max()), (2010, 2022))
    cidades = st.multiselect("Cidades", sorted(df["cidade"].unique()),
                             placeholder="Todas as cidades")

# --- Filtragem com pandas ---
filtro = df["ano"].between(anos[0], anos[1])
if cidades:  # lista vazia equivale à seleção de todas as cidades
    filtro = filtro & df["cidade"].isin(cidades)
dados = df[filtro]

st.title("Passo 4: filtros")
st.write(f"**{len(dados):,}** faturas selecionadas".replace(",", "."))

mensal = dados.groupby("data", as_index=False)["valor_rs"].sum()
fig = px.line(mensal, x="data", y="valor_rs",
              labels={"data": "", "valor_rs": "Gasto (R$)"},
              color_discrete_sequence=["#164194"])
fig.update_layout(separators=",.")
st.plotly_chart(fig)

st.dataframe(dados, hide_index=True)
