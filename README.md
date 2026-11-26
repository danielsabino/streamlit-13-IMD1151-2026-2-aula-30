# Aula 30: Dashboards com Streamlit

IMD1151 Ciência de Dados, 2026.2. Prof. Daniel Sabino. 30/11/2026.

## Objetivos

1. Distinguir relatório estático e dashboard interativo quanto à finalidade e ao público.
2. Compreender o modelo de execução do Streamlit e o papel do cache.
3. Construir um dashboard com filtros, indicadores e visualizações a partir de dados reais.
4. Integrar os resultados de um agrupamento (K-Means) ao dashboard.

A aplicação desenvolvida segue a mesma estrutura exigida para o dashboard da entrega final do Projeto U3.

## 1. Conjunto de dados

Utiliza-se o conjunto **Consumo Energético por Campus**, disponível no Portal de Dados Abertos da UFRN:
<https://dados.ufrn.br/dataset/consumo-energetico-por-campus>

O arquivo original (`dados/consumo-energetico-por-campus.csv`) contém um registro por **item** de fatura de energia (consumo, demanda, tributos, iluminação pública, entre outros). O script `preparar_dados.py` agrega esses registros em um por **fatura**, isto é, por unidade consumidora e mês, e grava o arquivo `dados/energia_ufrn.csv`, lido por todas as aplicações.

| Coluna | Descrição |
|---|---|
| `data`, `ano`, `mes` | mês de referência da fatura (a leitura cobre aproximadamente os 30 dias anteriores) |
| `unidade` | nome da unidade consumidora conforme publicado no portal; quando dois medidores têm o mesmo nome, os quatro últimos dígitos do medidor aparecem entre parênteses |
| `medidor` | número do medidor |
| `cidade` | cidade da unidade consumidora |
| `grupo_tarifario` | A (alta tensão: 13,8 kV, 69 kV e 138 kV) ou B (baixa tensão: 380/220 V e 220 V) |
| `tensao` | tensão de fornecimento |
| `valor_rs` | valor total da fatura, em reais |
| `consumo_kwh` | energia consumida no mês, em kWh |
| `consumo_ponta_kwh`, `consumo_fora_ponta_kwh` | consumo no horário de ponta e fora dele (disponível apenas para o grupo A) |
| `numero_fatura` | identificador da fatura |

### 1.1 Tratamentos aplicados

- Leitura com separador `;` e conversão da vírgula decimal.
- Correção da codificação de caracteres em parte da base (`CONTRIBUIÃ§Ã£O` em vez de `CONTRIBUIÇÃO`).
- Exclusão das linhas TUSD nas faturas do grupo A, em que o mesmo consumo em kWh aparece também nas linhas TE. A soma das duas componentes duplicaria o consumo.
- Imputação da cidade, ausente em 31% das faturas, a partir do medidor, do CEP e, por último, do nome da unidade.

### 1.2 Limitações conhecidas

- **Lacuna:** não há faturas entre fev/2016 e fev/2017. A base cobre o período de ago/2009 a fev/2023.
- **Faturas ausentes:** em mai/2018 e dez/2020 falta na base a fatura do medidor principal do Campus Central. As quedas observadas nesses meses decorrem dessa ausência.
- **Cobertura variável:** o número de unidades consumidoras varia ao longo dos anos. Comparações entre totais anuais refletem, portanto, tanto a variação do consumo quanto a inclusão ou exclusão de unidades.

## 2. Arquivos

| Arquivo | Conteúdo |
|---|---|
| `passo_01_ola.py` | `st.title`, `st.write`, widgets e modelo de execução |
| `passo_02_dados.py` | `@st.cache_data`, `st.dataframe` e `st.metric` |
| `passo_03_grafico.py` | gráficos nativos (`st.bar_chart`) e Plotly (`st.plotly_chart`) |
| `passo_04_filtros.py` | barra lateral, `st.slider`, `st.multiselect` e filtragem dos dados |
| `passo_05_layout.py` | `st.set_page_config`, `st.columns`, `st.tabs`, `st.download_button` e `st.stop` |
| `app.py` | versão completa: `st.pills`, `st.segmented_control`, anotações no gráfico, mapa de calor e agrupamento com K-Means |
| `preparar_dados.py` | pré-processamento da base original |
| `requirements.txt` | dependências |
| `.streamlit/config.toml` | tema da aplicação |

## 3. Execução

### 3.1 Computador local (opção principal)

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run passo_01_ola.py
```

A aplicação abre no navegador em `http://localhost:8501`. Para executar outra etapa, interrompe-se o servidor com `Ctrl+C` e informa-se o novo arquivo. Alterações no código salvas com a aplicação aberta são aplicadas pelo botão **Rerun**, no canto superior direito da página, ou automaticamente, com a opção **Always rerun**.

### 3.2 Google Colab (alternativa)

No Colab, a aplicação é executada em um servidor remoto e precisa de um túnel para ser acessada pelo navegador. Após enviar o arquivo `.zip` da aula ao ambiente do Colab, executam-se, em células separadas:

```python
!unzip -q streamlit-13-IMD1151-2026-2-aula-30.zip
%cd streamlit-13-IMD1151-2026-2-aula-30
!pip install -q -r requirements.txt
!wget -q -O cloudflared https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 && chmod +x cloudflared
```

```python
!streamlit run app.py &>/content/streamlit.log &
!./cloudflared tunnel --url http://localhost:8501
```

O endereço `https://....trycloudflare.com` é exibido na saída da última célula. Para executar outro arquivo, interrompe-se a célula, executa-se `!pkill -f streamlit` e repete-se a última célula com o novo nome. O túnel pode ser bloqueado por algumas redes; nesse caso, recomenda-se a opção 3.1 ou 3.3.

### 3.3 GitHub Codespaces

Para projetos já hospedados no GitHub: **Code > Codespaces > Create codespace**. No terminal, executam-se `pip install -r requirements.txt` e `streamlit run app.py`. O Codespaces oferece a abertura da porta 8501 no navegador.

## 4. Roteiro da atividade

### Etapa 1: estrutura básica
Execute `passo_01_ola.py`, preencha o campo de nome e altere o valor do slider.
**Observação:** o horário exibido no rodapé muda a cada interação, porque o Streamlit reexecuta o script inteiro, de cima para baixo. Os conceitos das etapas seguintes decorrem desse modelo de execução.

### Etapa 2: dados e cache
Execute `passo_02_dados.py`. A primeira carga leva cerca de 2 segundos, tempo simulado por `time.sleep` para representar uma base volumosa. Ao marcar e desmarcar a caixa de seleção, a carga passa a levar milésimos de segundo.
**Atividade:** comente a linha `@st.cache_data` e repita a interação.

### Etapa 3: gráficos
Execute `passo_03_grafico.py` e compare o `st.bar_chart`, que exige uma única linha de código, com o gráfico do Plotly, que oferece maior controle sobre rótulos, cores e texto exibido ao passar o cursor.

### Etapa 4: filtros
Execute `passo_04_filtros.py`. Selecione as cidades de Caicó e Currais Novos e restrinja o período a 2018 a 2022.
**Observação:** o fluxo de dados segue a sequência widget, variável, filtragem do DataFrame e visualização. A cada alteração do filtro, o script é reexecutado e todos os elementos que dependem de `dados` são recalculados.

### Etapa 5: layout
Execute `passo_05_layout.py`, que organiza indicadores em `st.columns`, visões em `st.tabs` e inclui um botão de exportação.
**Atividade:** selecione apenas Assu e o período de 2018 a 2022 (não há faturas de Assu após 2016). A função `st.stop()` interrompe a execução e evita a exibição de gráficos vazios.

### Etapa 6: versão completa
Execute `app.py` e examine as cinco abas.

- **Evolução:** a faixa cinza indica o período sem dados, e a linha pontilhada marca março de 2020. O texto exibido ao passar o cursor sobre mai/2018 e dez/2020 informa o número de faturas de cada mês.
- **Sazonalidade:** com a opção ativada, cada mês é apresentado em relação à média do respectivo ano. Janeiro e julho ficam abaixo da média na maior parte dos anos.
- **Perfis de unidades:** agrupamento K-Means sobre três atributos de cada unidade (logaritmo do consumo médio mensal, custo médio do kWh e coeficiente de variação mensal). A alteração de `k` refaz o agrupamento e atualiza a silhueta. O painel expansível apresenta a inércia e a silhueta para k de 2 a 8.

## 5. Exercícios

Os exercícios 1 a 4 partem de uma cópia de `passo_05_layout.py`, e suas soluções estão implementadas em `app.py`.

1. **Título e fonte.** Altere o título e inclua na barra lateral um `st.caption` com a referência da fonte dos dados.
2. **Filtro por grupo tarifário.** Utilize `st.pills(..., selection_mode="multi")` para filtrar os grupos A, B ou ambos.
3. **Alternância de métrica.** Com `st.segmented_control`, permita alternar entre gasto (R$) e consumo (kWh), com atualização dos gráficos e dos rótulos.
4. **Sazonalidade.** Crie uma aba com mapa de calor de ano por mês (`pivot_table` e `px.imshow`).
5. **Variação anual.** Exiba no `st.metric` do gasto a variação do último ano do período em relação ao anterior. Sugestão: `delta=f"{variacao:+.1%}"` e `delta_color="inverse"`, pois o aumento de gasto é desfavorável.
6. **Meses com faturas ausentes.** Proponha uma regra que identifique mai/2018 e dez/2020 e marque esses meses no gráfico. A contagem de faturas por mês identifica dez/2020, mas não mai/2018, em que falta uma única fatura, a de maior valor. Uma alternativa é comparar cada unidade com o próprio histórico.
7. **Filtragem por seleção no gráfico.** No gráfico de barras por cidade, utilize `st.plotly_chart(fig, on_select="rerun", selection_mode="points")`. O objeto retornado contém `.selection.points`; use a cidade selecionada para filtrar a tabela da aba Dados.
8. **Atributos do agrupamento.** Inclua a fração do consumo no horário de ponta entre os atributos do K-Means (aplicável apenas ao grupo A) e avalie a alteração dos perfis e da silhueta.
9. **Implantação.** Publique a aplicação conforme a seção 6 e compartilhe o endereço com a turma.

## 6. Implantação no Streamlit Community Cloud

1. Crie um repositório no GitHub com `app.py`, `requirements.txt`, a pasta `.streamlit/` e `dados/energia_ufrn.csv`.
2. Acesse <https://share.streamlit.io> com a conta do GitHub.
3. Crie a aplicação informando o repositório, a branch e o arquivo principal (`app.py`).
4. Após alguns minutos, a aplicação recebe um endereço público, atualizado a cada `git push`.

Aplicações publicadas são de acesso público. Dados pessoais identificáveis não devem ser expostos, conforme discutido na aula sobre ética, privacidade e LGPD.

## 8. Referências

FEW, Stephen. **Information dashboard design**: the effective visual communication of data. Sebastopol: O'Reilly, 2006.

KNAFLIC, Cole Nussbaumer. **Storytelling with data**: a data visualization guide for business professionals. Hoboken: Wiley, 2015.

WEXLER, Steve; SHAFFER, Jeffrey; COTGREAVE, Andy. **The big book of dashboards**: visualizing your data using real-world business scenarios. Hoboken: Wiley, 2017.

STREAMLIT. **Streamlit documentation**. Disponível em: <https://docs.streamlit.io>. Acesso em: 20 nov. 2026.

UNIVERSIDADE FEDERAL DO RIO GRANDE DO NORTE. **Consumo energético por campus**. Portal de Dados Abertos da UFRN. Disponível em: <https://dados.ufrn.br/dataset/consumo-energetico-por-campus>. Acesso em: 20 nov. 2026.
