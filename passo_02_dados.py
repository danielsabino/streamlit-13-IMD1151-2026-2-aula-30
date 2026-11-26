"""
Passo 2: carregar a base e mostrar como tabela.

Rodar:  streamlit run passo_02_dados.py

Conceito: como o script é reexecutado a cada interação, a leitura repetida do
CSV tornaria a aplicação lenta. O decorador @st.cache_data armazena o resultado
da função e só a executa novamente se os argumentos ou o código forem alterados.
"""
import time
from pathlib import Path

import pandas as pd
import streamlit as st

ARQUIVO = Path(__file__).parent / "dados" / "energia_ufrn.csv"

st.title("Passo 2: os dados")


@st.cache_data
def carregar_dados():
    time.sleep(2)  # simula uma base volumosa ou uma API lenta; compare com e sem @st.cache_data
    return pd.read_csv(ARQUIVO, parse_dates=["data"])


inicio = time.perf_counter()
df = carregar_dados()
st.caption(f"Dados prontos em {time.perf_counter() - inicio:.3f} s")

col1, col2, col3 = st.columns(3)
col1.metric("Faturas", f"{len(df):,}".replace(",", "."))
col2.metric("Unidades consumidoras", df["unidade"].nunique())
col3.metric("Período", f"{df['data'].min():%m/%Y} a {df['data'].max():%m/%Y}")

so_inicio = st.checkbox("Mostrar só as 100 primeiras linhas", value=True)
st.dataframe(df.head(100) if so_inicio else df)

st.subheader("Resumo estatístico")
st.write(df[["valor_rs", "consumo_kwh"]].describe())
