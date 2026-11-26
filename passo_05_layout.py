"""
Passo 5: layout de dashboard (indicadores, colunas e abas).

Rodar:  streamlit run passo_05_layout.py

Conceito: os indicadores (KPIs) no topo sintetizam o recorte escolhido na
barra lateral, e as abas organizam visões complementares. st.columns divide a
largura da página; st.tabs agrupa visões sem exigir rolagem.
"""
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Energia na UFRN", page_icon="⚡", layout="wide")

ARQUIVO = Path(__file__).parent / "dados" / "energia_ufrn.csv"
AZUL = "#164194"


def numero_br(valor, casas=0):
    return f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


@st.cache_data
def carregar_dados():
    return pd.read_csv(ARQUIVO, parse_dates=["data"])


df = carregar_dados()

with st.sidebar:
    st.header("Filtros")
    anos = st.slider("Período", int(df["ano"].min()), int(df["ano"].max()), (2010, 2022))
    cidades = st.multiselect("Cidades", sorted(df["cidade"].unique()),
                             placeholder="Todas as cidades")

filtro = df["ano"].between(*anos)
if cidades:
    filtro &= df["cidade"].isin(cidades)
dados = df[filtro]

st.title("⚡ Energia elétrica na UFRN")
st.caption("Fonte: Portal de Dados Abertos da UFRN (dados.ufrn.br)")

if dados.empty:
    st.warning("Nenhuma fatura com esses filtros.")
    st.stop()  # interrompe a execução; os elementos seguintes não são exibidos

# --- Linha de indicadores ---
gasto, consumo = dados["valor_rs"].sum(), dados["consumo_kwh"].sum()
c1, c2, c3, c4 = st.columns(4)
c1.metric("Gasto total", f"R$ {numero_br(gasto / 1e6, 1)} mi", border=True)
c2.metric("Consumo total", f"{numero_br(consumo / 1e6, 1)} mi kWh", border=True)
c3.metric("Custo médio do kWh", f"R$ {numero_br(gasto / consumo, 2)}", border=True)
c4.metric("Unidades", dados["unidade"].nunique(), border=True)

# --- Abas ---
aba1, aba2, aba3 = st.tabs(["📈 Evolução", "🏢 Onde se gasta", "📋 Dados"])

with aba1:
    mensal = dados.groupby("data", as_index=False)["valor_rs"].sum()
    fig = px.line(mensal, x="data", y="valor_rs", color_discrete_sequence=[AZUL],
                  labels={"data": "", "valor_rs": "Gasto (R$)"})
    st.plotly_chart(fig.update_layout(separators=",."))

with aba2:
    esquerda, direita = st.columns(2)
    por_cidade = dados.groupby("cidade", as_index=False)["valor_rs"].sum().sort_values("valor_rs")
    fig = px.bar(por_cidade, x="valor_rs", y="cidade", orientation="h",
                 color_discrete_sequence=[AZUL], labels={"valor_rs": "Gasto (R$)", "cidade": ""})
    esquerda.plotly_chart(fig.update_layout(separators=",."))

    top_n = direita.slider("Quantas unidades mostrar", 5, 20, 10)
    por_unidade = (dados.groupby("unidade", as_index=False)["valor_rs"].sum()
                   .nlargest(top_n, "valor_rs").sort_values("valor_rs"))
    fig = px.bar(por_unidade, x="valor_rs", y="unidade", orientation="h",
                 color_discrete_sequence=[AZUL], labels={"valor_rs": "Gasto (R$)", "unidade": ""})
    direita.plotly_chart(fig.update_layout(separators=",."))

with aba3:
    st.dataframe(dados, hide_index=True)
    st.download_button("Baixar CSV filtrado", dados.to_csv(index=False),
                       file_name="energia_filtrada.csv", mime="text/csv")
