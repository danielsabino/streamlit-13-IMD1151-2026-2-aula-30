"""
Passo 1: o primeiro app.

Rodar:  streamlit run passo_01_ola.py

Conceito: uma aplicação Streamlit é um script Python. A cada interação do
usuário, como a alteração de um slider ou o preenchimento de um campo, o
Streamlit reexecuta o script inteiro, de cima para baixo, e atualiza a página.
"""
from datetime import datetime

import streamlit as st

st.title("Meu primeiro app com Streamlit")

st.write("Esta página é gerada por um **script Python**, sem código HTML, CSS ou JavaScript.")
st.markdown("""
- `st.title`, `st.write` e `st.markdown` adicionam texto à página;
- widgets como `st.text_input` e `st.slider` **retornam um valor** ao programa.
""")

nome = st.text_input("Qual é o seu nome?")
periodo = st.slider("Em que período do curso você está?", min_value=1, max_value=10, value=3)

if nome:
    st.success(f"Olá, {nome}! Você está no {periodo}º período.")

# O horário muda a cada interação, o que evidencia a reexecução do script.
st.caption(f"Script executado às {datetime.now():%H:%M:%S}")
