"""
Preparação da base de energia elétrica da UFRN para o dashboard.

Fonte: Portal de Dados Abertos da UFRN, conjunto "Consumo Energético por Campus"
https://dados.ufrn.br/dataset/consumo-energetico-por-campus

O arquivo original tem UMA LINHA POR ITEM DE FATURA (consumo, demanda, tributo,
bandeira...). Para o dashboard queremos UMA LINHA POR FATURA (unidade x mês).

Uso:
    python preparar_dados.py
Entrada:  dados/consumo-energetico-por-campus.csv  (baixado do portal)
Saída:    dados/energia_ufrn.csv
"""
from pathlib import Path

import numpy as np
import pandas as pd

PASTA = Path(__file__).parent / "dados"
ENTRADA = PASTA / "consumo-energetico-por-campus.csv"
SAIDA = PASTA / "energia_ufrn.csv"


def corrigir_acentos(texto):
    """Corrige textos em UTF-8 lidos como Latin-1 (ex.: 'CONTRIBUIÃ§Ã£O')."""
    if not isinstance(texto, str):
        return texto
    try:
        return texto.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return texto


NOMES_CIDADES = {
    "NATAL": "Natal", "MACAIBA": "Macaíba", "SANTA CRUZ": "Santa Cruz",
    "EXTREMOZ": "Extremoz", "CAICO": "Caicó", "NOVA CRUZ": "Nova Cruz",
    "ASSU": "Assu", "CURRAIS NOVOS": "Currais Novos", "MACAU": "Macau",
    "RIACHUELO": "Riachuelo", "PARNAMIRIM": "Parnamirim",
    "SANTO ANTONIO": "Santo Antônio",
}

# Último critério para faturas sem cidade e sem CEP: termos do nome da unidade
PALAVRAS_CIDADE = [
    ("SANTA CRUZ", "Santa Cruz"), ("FACISA", "Santa Cruz"),
    ("CAIC", "Caicó"), ("SERID", "Caicó"),
    ("CURRAIS NOVOS", "Currais Novos"), ("MACAU", "Macau"),
    ("NOVA CRUZ", "Nova Cruz"), ("SANTO ANTONIO", "Santo Antônio"),
    ("RIACHUELO", "Riachuelo"), ("JUNDIA", "Macaíba"),
    ("CEREBRO", "Natal"), ("CÉREBRO", "Natal"), ("NEOROCI", "Natal"),
]


def main():
    # 1. Leitura com separador ';' e todas as colunas como texto (conversão posterior)
    bruto = pd.read_csv(ENTRADA, sep=";", dtype=str)

    # Os nomes da base estão em maiúsculas; o upper() após a correção converte
    # resíduos do erro de codificação, como "COLéGIO", em "COLÉGIO".
    for col in ["localidade", "tipo_conceito_faturado", "cidade"]:
        bruto[col] = bruto[col].map(corrigir_acentos).str.strip().str.upper()

    # 2. Números com vírgula decimal
    for col in ["quantidade_conceito_faturado", "valor_conceito_faturado", "valor_fatura"]:
        bruto[col] = pd.to_numeric(bruto[col].str.replace(",", "."), errors="coerce")

    bruto["numero_fatura"] = bruto["numero_fatura"].str.strip()
    bruto["medidor"] = bruto["numero_medidor"].str.strip().str.lstrip("0")
    bruto["cep5"] = bruto["cep"].str.replace(r"\D", "", regex=True).str[:5]

    # 3. Consumo em kWh. Nas faturas do grupo A, o mesmo kWh aparece nas
    #    componentes TE e TUSD da tarifa. Para evitar a duplicação do consumo,
    #    as linhas TUSD são excluídas.
    conceito = bruto["tipo_conceito_faturado"].str.upper()
    eh_consumo = conceito.str.startswith("CONSUMO ATIVO") & ~conceito.str.contains("TUSD")
    kwh = bruto["quantidade_conceito_faturado"].where(eh_consumo, 0).fillna(0)
    bruto["consumo_kwh"] = kwh
    bruto["consumo_ponta_kwh"] = kwh.where(conceito.str.contains("NA PONTA"), 0)
    bruto["consumo_fora_ponta_kwh"] = kwh.where(conceito.str.contains("FORA"), 0)

    # 4. Uma linha por fatura
    chave = ["numero_fatura", "ano", "mes_referencia_fatura"]
    faturas = bruto.groupby(chave, as_index=False).agg(
        medidor=("medidor", "first"),
        localidade=("localidade", "first"),
        cidade_bruta=("cidade", "first"),
        cep5=("cep5", "first"),
        tensao=("tensao", "first"),
        valor_rs=("valor_fatura", "first"),
        consumo_kwh=("consumo_kwh", "sum"),
        consumo_ponta_kwh=("consumo_ponta_kwh", "sum"),
        consumo_fora_ponta_kwh=("consumo_fora_ponta_kwh", "sum"),
    )
    faturas["ano"] = faturas["ano"].astype(int)
    faturas["mes"] = faturas["mes_referencia_fatura"].astype(int)
    faturas["data"] = pd.to_datetime(dict(year=faturas["ano"], month=faturas["mes"], day=1))

    # 5. Cidade: o campo está vazio em 31% das faturas e é imputado em etapas.
    cid = (faturas["cidade_bruta"].str.replace(r"^\d+\s*", "", regex=True)
           .str.replace(r"\s+RN$", "", regex=True).str.strip().map(NOMES_CIDADES))
    por_medidor = cid.groupby(faturas["medidor"]).agg(
        lambda s: s.mode().iloc[0] if s.notna().any() else np.nan)
    cid = cid.fillna(faturas["medidor"].map(por_medidor))
    por_cep = cid.groupby(faturas["cep5"]).agg(
        lambda s: s.mode().iloc[0] if s.notna().any() else np.nan)
    cid = cid.fillna(faturas["cep5"].map(por_cep))
    nome = faturas["localidade"].fillna("").str.upper()
    for palavra, cidade in PALAVRAS_CIDADE:
        cid = cid.mask(cid.isna() & nome.str.contains(palavra, regex=False), cidade)
    faturas["cidade"] = cid.fillna("Não informada")

    # 6. Nome da unidade: o nome mais recente de cada medidor
    ordenado = faturas.dropna(subset=["localidade"]).sort_values("data")
    nome_medidor = ordenado.groupby("medidor")["localidade"].last()
    faturas["unidade"] = faturas["medidor"].map(nome_medidor).fillna(faturas["localidade"])
    sem_nome = faturas["unidade"].isna() & faturas["medidor"].notna()
    faturas.loc[sem_nome, "unidade"] = "Sem nome (medidor " + faturas.loc[sem_nome, "medidor"].str[-4:] + ")"
    repetidos = faturas.groupby("unidade")["medidor"].transform("nunique") > 1
    faturas.loc[repetidos, "unidade"] = (faturas.loc[repetidos, "unidade"] + " (medidor "
                                         + faturas.loc[repetidos, "medidor"].str[-4:] + ")")
    faturas["unidade"] = faturas["unidade"].fillna("Sem identificação")

    # 7. Grupo tarifário a partir da tensão de fornecimento
    alta = faturas["tensao"].str.strip().isin(["13800 V", "69000 V", "138000 V"])
    faturas["grupo_tarifario"] = np.where(alta, "A (alta tensão)", "B (baixa tensão)")
    faturas["tensao"] = faturas["tensao"].str.strip()

    colunas = ["data", "ano", "mes", "unidade", "medidor", "cidade", "grupo_tarifario",
               "tensao", "valor_rs", "consumo_kwh", "consumo_ponta_kwh",
               "consumo_fora_ponta_kwh", "numero_fatura"]
    final = faturas[colunas].sort_values(["data", "unidade"]).reset_index(drop=True)
    final.to_csv(SAIDA, index=False)
    print(f"{len(bruto):,} itens de fatura -> {len(final):,} faturas em {SAIDA.name}")
    print(f"Período: {final['data'].min():%m/%Y} a {final['data'].max():%m/%Y}")


if __name__ == "__main__":
    main()
