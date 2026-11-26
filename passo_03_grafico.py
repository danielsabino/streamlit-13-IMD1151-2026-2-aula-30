"""
Passo 3: o primeiro gráfico.

Rodar:  streamlit run passo_03_grafico.py

Conceito: o Streamlit oferece gráficos nativos (st.line_chart, st.bar_chart).
Para controlar títulos, cores e o texto exibido ao passar o cursor, utiliza-se
o Plotly, apresentado na aula de visualização, por meio de st.plotly_chart.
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

st.title("Passo 3: gráficos")

# 1) Gráfico nativo: uma linha de código e poucas opções de configuração
st.subheader("Gasto por ano (st.bar_chart)")
por_ano = df.groupby("ano")["valor_rs"].sum()
st.bar_chart(por_ano)

# 2) Plotly: mais código e maior controle sobre a apresentação
st.subheader("Gasto mensal (Plotly)")
mensal = df.groupby("data", as_index=False)["valor_rs"].sum()
fig = px.line(mensal, x="data", y="valor_rs",
              labels={"data": "", "valor_rs": "Gasto (R$)"},
              color_discrete_sequence=["#164194"])
fig.update_layout(separators=",.")  # vírgula decimal, ponto de milhar
st.plotly_chart(fig)

st.info("O gráfico do Plotly permite inspecionar valores com o cursor, ampliar uma região "
        "selecionada e restaurar a visualização com um clique duplo.")
