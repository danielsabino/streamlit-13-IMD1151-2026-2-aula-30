"""
Passo 6 (versão completa): Dashboard de energia elétrica da UFRN.

Rodar:  streamlit run app.py
Dados:  Portal de Dados Abertos da UFRN, "Consumo Energético por Campus"
        (preparados por preparar_dados.py, uma linha por fatura)
"""
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

st.set_page_config(page_title="Energia na UFRN", page_icon="⚡", layout="wide")

ARQUIVO = Path(__file__).parent / "dados" / "energia_ufrn.csv"
AZUL = "#164194"
# Ordem fixa de cores categóricas, verificada para daltonismo; cada grupo mantém sua cor
CORES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#6250d6"]
RAMPA_AZUL = ["#cde2fb", "#86b6ef", "#3987e5", "#256abf", "#104281", "#0d366b"]
MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
METRICAS = {
    "Gasto (R$)": ("valor_rs", "R$"),
    "Consumo (kWh)": ("consumo_kwh", "kWh"),
}


# ---------------------------------------------------------------------------
# Funções auxiliares
# ---------------------------------------------------------------------------
def numero_br(valor, casas=0):
    """1234567.8 -> '1.234.568' (separadores brasileiros)."""
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def compacto(valor, unidade=""):
    """Números grandes de forma legível: 'R$ 12,3 mi', '4,5 mil kWh'."""
    for limite, sufixo in [(1e9, "bi"), (1e6, "mi"), (1e3, "mil")]:
        if abs(valor) >= limite:
            texto = f"{numero_br(valor / limite, 1)} {sufixo}"
            break
    else:
        texto = numero_br(valor, 0)
    if unidade == "R$":
        return f"R$ {texto}"
    return f"{texto} {unidade}".strip()


@st.cache_data
def carregar_dados():
    # Com o cache, o CSV é lido uma única vez e reaproveitado nas interações seguintes.
    return pd.read_csv(ARQUIVO, parse_dates=["data"],
                       dtype={"medidor": str, "numero_fatura": str})


def meses_sem_dados(df):
    """Intervalos de meses sem nenhuma fatura no portal (lacunas da base)."""
    todos = pd.date_range(df["data"].min(), df["data"].max(), freq="MS")
    faltando = todos.difference(pd.DatetimeIndex(df["data"].unique())).to_series()
    if faltando.empty:
        return []
    novo_bloco = faltando.diff().dt.days.fillna(999) > 31
    return [(bloco.min(), bloco.max() + pd.offsets.MonthBegin(1))
            for _, bloco in faltando.groupby(novo_bloco.cumsum())]


@st.cache_data
def perfis_de_unidades(df, k):
    """Agrupa as unidades consumidoras pelo perfil de consumo (K-Means)."""
    por_unidade = df.groupby("unidade").agg(
        faturas=("valor_rs", "size"),
        gasto=("valor_rs", "sum"),
        kwh_total=("consumo_kwh", "sum"),
        kwh_medio=("consumo_kwh", "mean"),
        kwh_desvio=("consumo_kwh", "std"),
        cidade=("cidade", "first"),
        grupo_tarifario=("grupo_tarifario", "first"),
    )
    # Apenas unidades com histórico suficiente (12 faturas ou mais) e consumo registrado
    por_unidade = por_unidade[(por_unidade["faturas"] >= 12) & (por_unidade["kwh_total"] > 0)]
    if len(por_unidade) < k + 2:  # silhueta exige ao menos k + 2 pontos
        return None, None, None
    por_unidade["custo_kwh"] = por_unidade["gasto"] / por_unidade["kwh_total"]
    por_unidade["variacao"] = por_unidade["kwh_desvio"] / por_unidade["kwh_medio"]

    atributos = pd.DataFrame({
        "log_consumo": np.log10(por_unidade["kwh_medio"]),  # escala log: valores de 10 a 1 milhão de kWh
        "custo_kwh": por_unidade["custo_kwh"],
        "variacao": por_unidade["variacao"],
    })
    X = StandardScaler().fit_transform(atributos)

    # Inércia (cotovelo) e silhueta para vários valores de k, como apoio à escolha
    avaliacao = []
    for k_teste in range(2, min(9, len(por_unidade) - 1)):
        modelo = KMeans(n_clusters=k_teste, n_init=10, random_state=42).fit(X)
        avaliacao.append({"k": k_teste, "inercia": modelo.inertia_,
                          "silhueta": silhouette_score(X, modelo.labels_)})

    modelo = KMeans(n_clusters=k, n_init=10, random_state=42).fit(X)
    por_unidade["cluster"] = modelo.labels_
    # Renumeração dos perfis em ordem crescente de consumo, para manter rótulos estáveis
    ordem = por_unidade.groupby("cluster")["kwh_medio"].median().sort_values().index
    novo_nome = {antigo: f"Perfil {i + 1}" for i, antigo in enumerate(ordem)}
    por_unidade["perfil"] = por_unidade["cluster"].map(novo_nome)
    silhueta = silhouette_score(X, modelo.labels_)
    return por_unidade.reset_index(), pd.DataFrame(avaliacao), silhueta


# ---------------------------------------------------------------------------
# Dados e barra lateral
# ---------------------------------------------------------------------------
df = carregar_dados()

with st.sidebar:
    st.header("Filtros")
    ano_min, ano_max = int(df["ano"].min()), int(df["ano"].max())
    anos = st.slider("Período (ano de referência)", ano_min, ano_max, (2010, 2022))

    cidades_ordenadas = (df.groupby("cidade")["valor_rs"].sum()
                         .sort_values(ascending=False).index.tolist())
    cidades = st.multiselect("Cidades", cidades_ordenadas, placeholder="Todas as cidades")

    grupos = st.pills("Grupo tarifário", ["A (alta tensão)", "B (baixa tensão)"],
                      selection_mode="multi", default=["A (alta tensão)", "B (baixa tensão)"])

    nome_metrica = st.segmented_control("Métrica", list(METRICAS), default="Gasto (R$)")
    nome_metrica = nome_metrica or "Gasto (R$)"  # valor padrão quando nenhuma opção está selecionada
    st.divider()
    st.caption("Fonte: [Portal de Dados Abertos da UFRN]"
               "(https://dados.ufrn.br/dataset/consumo-energetico-por-campus), "
               "faturas de ago/2009 a fev/2023.")

coluna, unidade_medida = METRICAS[nome_metrica]

filtro = df["ano"].between(*anos) & df["grupo_tarifario"].isin(grupos)
if cidades:  # lista vazia equivale à seleção de todas as cidades
    filtro &= df["cidade"].isin(cidades)
dados = df[filtro]

st.title("⚡ Energia elétrica na UFRN")
st.caption("Gasto e consumo de energia elétrica das unidades da UFRN. "
           "Cada registro da base corresponde à fatura mensal de uma unidade consumidora.")

if dados.empty:
    st.warning("Nenhuma fatura com esses filtros. Ajuste a barra lateral.")
    st.stop()

# ---------------------------------------------------------------------------
# Indicadores (KPIs)
# ---------------------------------------------------------------------------
anual = dados.groupby("ano").agg(valor_rs=("valor_rs", "sum"),
                                 consumo_kwh=("consumo_kwh", "sum"),
                                 unidades=("unidade", "nunique"))
gasto, consumo = dados["valor_rs"].sum(), dados["consumo_kwh"].sum()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Gasto total", compacto(gasto, "R$"), border=True,
          chart_data=anual["valor_rs"].round(0).tolist(), chart_type="bar",
          help="Soma do valor das faturas no período filtrado.")
c2.metric("Consumo total", compacto(consumo, "kWh"), border=True,
          chart_data=anual["consumo_kwh"].round(0).tolist(), chart_type="bar")
c3.metric("Custo médio do kWh", f"R$ {numero_br(gasto / consumo, 2)}", border=True,
          chart_data=(anual["valor_rs"] / anual["consumo_kwh"]).round(3).tolist(),
          help="Gasto total dividido pelo consumo total (inclui demanda e tributos).")
c4.metric("Unidades consumidoras", numero_br(dados["unidade"].nunique()), border=True,
          chart_data=anual["unidades"].tolist(), chart_type="bar",
          help="Unidades com ao menos uma fatura no período. Barras: unidades por ano.")

# ---------------------------------------------------------------------------
# Abas
# ---------------------------------------------------------------------------
aba_tempo, aba_onde, aba_sazonal, aba_perfis, aba_dados = st.tabs(
    ["📈 Evolução", "🏢 Onde se gasta", "🗓️ Sazonalidade", "🧩 Perfis de unidades", "📋 Dados"])

with aba_tempo:
    separar = st.toggle("Separar por grupo tarifário")
    chaves = ["data", "grupo_tarifario"] if separar else ["data"]
    mensal = dados.groupby(chaves, as_index=False).agg(
        **{coluna: (coluna, "sum")}, faturas=("valor_rs", "size"))

    # Reindexação para todos os meses do período: meses sem fatura aparecem como
    # lacunas no gráfico, em vez de segmentos que ligam os meses vizinhos.
    meses = pd.date_range(f"{anos[0]}-01-01", f"{anos[1]}-12-01", freq="MS")
    meses = meses[(meses >= df["data"].min()) & (meses <= df["data"].max())]
    if separar:
        indice = pd.MultiIndex.from_product([meses, grupos], names=chaves)
        mensal = mensal.set_index(chaves).reindex(indice).reset_index()
    else:
        mensal = mensal.set_index("data").reindex(meses).rename_axis("data").reset_index()

    fig = px.line(mensal, x="data", y=coluna, custom_data=["faturas"],
                  color="grupo_tarifario" if separar else None,
                  color_discrete_sequence=CORES if separar else [AZUL],
                  labels={"data": "", coluna: nome_metrica, "grupo_tarifario": "Grupo"})
    fig.update_traces(line_width=2, hovertemplate="%{y:,.0f} " + unidade_medida
                      + " (%{customdata[0]} faturas)")

    for inicio, fim in meses_sem_dados(df):
        if fim.year >= anos[0] and inicio.year <= anos[1]:
            fig.add_shape(type="rect", x0=inicio, x1=fim, y0=0, y1=1, yref="paper",
                          fillcolor="#e5e5e5", opacity=0.6, line_width=0, layer="below")
            fig.add_annotation(x=inicio, y=1, yref="paper", text="sem dados no portal",
                               showarrow=False, xanchor="left", yanchor="bottom",
                               font=dict(size=11, color="#52514e"))
    if anos[0] <= 2020 <= anos[1]:
        fig.add_shape(type="line", x0="2020-03-01", x1="2020-03-01", y0=0, y1=1,
                      yref="paper", line=dict(color="#52514e", width=1, dash="dot"))
        fig.add_annotation(x="2020-03-01", y=1, yref="paper", showarrow=False,
                           text="mar/2020: atividades presenciais suspensas",
                           xanchor="left", yanchor="bottom", font=dict(size=11, color="#52514e"))
    fig.update_layout(separators=",.", hovermode="x unified", legend_title_text="",
                      margin=dict(t=30, b=10), yaxis_tickformat=",.0f",
                      xaxis_hoverformat="%m/%Y")
    st.plotly_chart(fig)
    st.caption("Quedas abruptas em um único mês podem indicar faturas ausentes: em mai/2018 e "
               "dez/2020, falta na base a fatura do medidor principal do Campus Central. O número "
               "de faturas de cada mês é exibido ao passar o cursor sobre a linha. O mês "
               "corresponde à referência da fatura, cuja leitura cobre cerca dos 30 dias anteriores.")

with aba_onde:
    esquerda, direita = st.columns(2)
    with esquerda:
        st.subheader("Por cidade")
        por_cidade = (dados.groupby("cidade", as_index=False)[coluna].sum()
                      .sort_values(coluna))
        por_cidade["rotulo"] = por_cidade[coluna].map(lambda v: compacto(v, unidade_medida))
        fig = px.bar(por_cidade, x=coluna, y="cidade", orientation="h", text="rotulo",
                     color_discrete_sequence=[AZUL], labels={coluna: nome_metrica, "cidade": ""})
        fig.update_traces(textposition="outside", cliponaxis=False,
                          hovertemplate="%{y}: %{text}<extra></extra>")
        fig.update_layout(separators=",.", xaxis_visible=False, margin=dict(t=10, r=60))
        st.plotly_chart(fig)
    with direita:
        st.subheader("Maiores unidades")
        top_n = st.slider("Quantas unidades mostrar", 5, 20, 10)
        por_unidade = (dados.groupby("unidade", as_index=False)[coluna].sum()
                       .nlargest(top_n, coluna).sort_values(coluna))
        por_unidade["rotulo"] = por_unidade[coluna].map(lambda v: compacto(v, unidade_medida))
        fig = px.bar(por_unidade, x=coluna, y="unidade", orientation="h", text="rotulo",
                     color_discrete_sequence=[AZUL], labels={coluna: nome_metrica, "unidade": ""})
        fig.update_traces(textposition="outside", cliponaxis=False,
                          hovertemplate="%{y}: %{text}<extra></extra>")
        fig.update_layout(separators=",.", xaxis_visible=False, margin=dict(t=10, r=60),
                          height=max(350, 28 * top_n))
        st.plotly_chart(fig)

with aba_sazonal:
    relativo = st.toggle("Mostrar cada mês em relação à média do ano", value=True,
                         help="Tira o efeito do crescimento ao longo dos anos "
                              "(tarifa, inflação, novas unidades) e deixa só o padrão do calendário.")
    tabela = dados.pivot_table(index="ano", columns="mes", values=coluna, aggfunc="sum")
    tabela = tabela.reindex(columns=range(1, 13))
    tabela.columns = MESES
    if relativo:
        tabela = tabela.div(tabela.mean(axis=1), axis=0) - 1  # -0,10 = 10% abaixo da média
        tabela = tabela[tabela.notna().sum(axis=1) >= 6]  # exclui anos com menos de 6 meses de dados
        fig = px.imshow(tabela, aspect="auto", zmin=-0.3, zmax=0.3,
                        color_continuous_scale=["#e34948", "#f0efec", "#2a78d6"],
                        labels=dict(x="", y="", color="vs. média"))
        fig.update_traces(hovertemplate="%{x}/%{y}: %{z:+.0%} em relação à média do ano"
                                        "<extra></extra>")
        fig.update_coloraxes(colorbar_tickformat="+.0%")
    else:
        fig = px.imshow(tabela, aspect="auto", color_continuous_scale=RAMPA_AZUL,
                        labels=dict(x="", y="", color=unidade_medida))
        fig.update_traces(hovertemplate="%{x}/%{y}: %{z:,.0f} " + unidade_medida
                                        + "<extra></extra>")
        fig.update_coloraxes(colorbar_tickformat=",.0f")
    fig.update_layout(separators=",.", yaxis=dict(dtick=1), margin=dict(t=10))
    st.plotly_chart(fig)
    st.caption("Vermelho indica mês abaixo da média do ano, e azul, acima. Células vazias "
               "correspondem a meses sem fatura na base. Janeiro e julho, meses de férias, "
               "ficam abaixo da média na maior parte dos anos.")

with aba_perfis:
    st.markdown("Unidades com perfis parecidos de **tamanho** (consumo médio mensal), "
                "**preço pago** (R$/kWh) e **regularidade** (variação mês a mês), "
                "agrupadas com K-Means.")
    k = st.slider("Número de perfis (k)", 2, 6, 4)
    unidades, avaliacao, silhueta = perfis_de_unidades(dados, k)

    if unidades is None:
        st.info("Poucas unidades com 12 faturas ou mais neste filtro. Amplie o período.")
    else:
        m1, m2 = st.columns(2)
        m1.metric("Unidades agrupadas", numero_br(len(unidades)), border=True)
        m2.metric("Silhueta", numero_br(silhueta, 2), border=True,
                  help="De -1 a 1. Quanto maior, mais separados os grupos.")

        perfis = sorted(unidades["perfil"].unique())
        fig = px.scatter(unidades, x="kwh_medio", y="custo_kwh", color="perfil",
                         symbol="perfil", log_x=True, hover_name="unidade",
                         category_orders={"perfil": perfis},
                         color_discrete_sequence=CORES,
                         hover_data={"cidade": True, "grupo_tarifario": True, "perfil": False,
                                     "kwh_medio": ":,.0f", "custo_kwh": ":.2f"},
                         labels={"kwh_medio": "Consumo médio mensal (kWh, escala log)",
                                 "custo_kwh": "Custo médio (R$/kWh)", "perfil": "",
                                 "cidade": "Cidade", "grupo_tarifario": "Grupo"})
        fig.update_traces(marker=dict(size=10, line=dict(width=1, color="white")))
        fig.update_xaxes(dtick=1, tickformat=",.0f")
        fig.update_layout(separators=",.", margin=dict(t=40), legend_title_text="",
                          legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0))
        st.plotly_chart(fig)

        resumo = unidades.groupby("perfil").agg(
            unidades=("unidade", "size"),
            consumo_mediano=("kwh_medio", "median"),
            custo_mediano=("custo_kwh", "median"),
            variacao_mediana=("variacao", "median"),
            gasto=("gasto", "sum"),
            alta_tensao=("grupo_tarifario", lambda s: s.str.startswith("A").mean()),
        )
        resumo["fatia_do_gasto"] = resumo["gasto"] / resumo["gasto"].sum()
        resumo["consumo_mediano"] = resumo["consumo_mediano"].round(0)
        resumo.index.name = "Perfil"
        st.dataframe(
            resumo.drop(columns="gasto"),
            column_config={
                "unidades": st.column_config.NumberColumn("Unidades"),
                "consumo_mediano": st.column_config.NumberColumn("Consumo mediano (kWh/mês)",
                                                                 format="localized"),
                "custo_mediano": st.column_config.NumberColumn("Custo mediano (R$/kWh)",
                                                               format="%.2f"),
                "variacao_mediana": st.column_config.NumberColumn("Variação mês a mês",
                                                                  format="%.2f"),
                "alta_tensao": st.column_config.ProgressColumn("Em alta tensão",
                                                               format="percent"),
                "fatia_do_gasto": st.column_config.ProgressColumn("Fatia do gasto",
                                                                  format="percent"),
            },
        )
        with st.expander("Como escolher k: cotovelo e silhueta"):
            e1, e2 = st.columns(2)
            fig = px.line(avaliacao, x="k", y="inercia", markers=True,
                          color_discrete_sequence=[AZUL], title="Inércia (cotovelo)")
            e1.plotly_chart(fig.update_layout(separators=",.", margin=dict(t=40)))
            fig = px.line(avaliacao, x="k", y="silhueta", markers=True,
                          color_discrete_sequence=[AZUL], title="Silhueta")
            e2.plotly_chart(fig.update_layout(separators=",.", margin=dict(t=40)))
            st.caption("Atributos padronizados com StandardScaler; consumo em log10. "
                       "Entram só unidades com 12 faturas ou mais no período.")

with aba_dados:
    st.dataframe(
        dados.sort_values("data", ascending=False),
        hide_index=True,
        column_order=["data", "unidade", "cidade", "grupo_tarifario", "valor_rs",
                      "consumo_kwh", "consumo_ponta_kwh", "consumo_fora_ponta_kwh"],
        column_config={
            "data": st.column_config.DateColumn("Mês", format="MM/YYYY"),
            "unidade": "Unidade",
            "cidade": "Cidade",
            "grupo_tarifario": "Grupo tarifário",
            "valor_rs": st.column_config.NumberColumn("Valor (R$)", format="localized"),
            "consumo_kwh": st.column_config.NumberColumn("Consumo (kWh)", format="localized"),
            "consumo_ponta_kwh": st.column_config.NumberColumn("Ponta (kWh)", format="localized"),
            "consumo_fora_ponta_kwh": st.column_config.NumberColumn("Fora de ponta (kWh)",
                                                                    format="localized"),
        },
    )
    st.download_button("Baixar dados filtrados (CSV)", dados.to_csv(index=False),
                       file_name="energia_ufrn_filtrado.csv", mime="text/csv", icon="⬇️")
