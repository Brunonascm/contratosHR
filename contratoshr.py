import streamlit as st
import pandas as pd
import io
import zipfile
from datetime import date

# --- CONFIGURAÇÃO DA PÁGINA ---
st.set_page_config(
    page_title="Gerador Contratos HR",
    page_icon="🚀",
    layout="wide"
)

# --- ESTILIZAÇÃO APENAS DOS BOTÕES ---
st.markdown("""
<style>
    /* 1. Estilização do Botão da Sidebar (Preencher) */
    [data-testid="stSidebar"] .stButton > button {
        background-color: #198754; /* Verde Sucesso */
        color: white;
        border: none;
        border-radius: 8px; /* Bordas arredondadas */
        font-weight: bold;
        transition: 0.3s;
    }
    [data-testid="stSidebar"] .stButton > button:hover {
        background-color: #157347; /* Verde mais escuro ao passar o mouse */
        box-shadow: 0 4px 8px rgba(0,0,0,0.2);
    }

    /* 2. Estilização do Botão Principal (Gerar Arquivos) */
    /* Seleciona apenas os botões da área principal (não da sidebar) */
    section.main .stButton > button {
        background-color: #0d6efd; /* Azul Destaque */
        color: white;
        border: none;
        border-radius: 8px;
        font-size: 16px;
        padding: 0.75rem 1rem; /* Mais "gordinho" */
        font-weight: bold;
        width: 100%; /* Ocupa a largura da coluna */
    }
    section.main .stButton > button:hover {
        background-color: #0b5ed7; /* Azul mais escuro */
        box-shadow: 0 4px 8px rgba(0,0,0,0.2);
    }
</style>
""", unsafe_allow_html=True)

# --- CABEÇALHO ---
st.title("🚀 Gerador de Importação - Contratos e Faturamento")
st.markdown("---")

# --- 1. UPLOAD DO ARQUIVO ---
col_upload, col_info = st.columns([1, 2])

with col_upload:
    st.subheader("1. Upload de Dados")
    uploaded_file = st.file_uploader("Suba o arquivo 'Clientes.txt'", type=["txt", "csv"])

with col_info:
    if not uploaded_file:
        st.info("👋 **Bem-vindo!** Comece fazendo o upload do arquivo Clientes.txt, gerado anteriormente no sistema Domínio")
    else:
        st.success("✅ Arquivo carregado! Configure os padrões na barra lateral e confira a tabela abaixo.")

# --- 2. CONFIGURAÇÃO DOS VALORES PADRÃO (SIDEBAR) ---
st.sidebar.header("⚙️ Configurações Padrão")
st.sidebar.markdown("Defina os valores que serão aplicados em massa:")

# Campos de configuração
padrao_escritorio = st.sidebar.text_input("Código Escritório", "1")
padrao_descricao = st.sidebar.text_input("Descrição do Contrato", "HONORARIOS")
padrao_tipo = st.sidebar.text_input("Tipo do Contrato", "1")
padrao_evento = st.sidebar.text_input("Evento Honorários", "1")
padrao_emissao = st.sidebar.date_input("Data Emissão", date(2026, 1, 1))
padrao_inicio = st.sidebar.date_input("Data Início Contrato", date(2026, 1, 1))
padrao_vencimento = st.sidebar.number_input("Dia Vencimento", min_value=1, max_value=31, value=10)
padrao_inicio_fat = st.sidebar.date_input("Início Faturamento", date(2026, 1, 1))
padrao_valor = st.sidebar.number_input("Valor (R$)", min_value=0.0, value=1.00, step=1.0, format="%.2f")

st.sidebar.markdown("---")
# Este botão será estilizado em VERDE pelo CSS
aplicar_padroes = st.sidebar.button("⚡ Preencher Tabela")

# --- 3. PROCESSAMENTO E EDIÇÃO ---
if uploaded_file:
    try:
        # Lê arquivo ignorando cabeçalho, separador TAB, codificação latin1
        df_raw = pd.read_csv(uploaded_file, sep='\t', header=None, encoding='latin1', dtype=str)
        
        # Filtra colunas: Código (índice 1) e Nome (índice 2)
        if df_raw.shape[1] >= 3:
            df = df_raw[[1, 2]].copy()
            df.columns = ["CodigoCliente", "NomeCliente"]
        else:
            st.error("❌ O arquivo não tem colunas suficientes.")
            st.stop()

        # Dicionário com os novos dados
        cols_novas = {
            "CodEscritorio": padrao_escritorio,
            "Descricao": padrao_descricao,
            "Tipo": padrao_tipo,
            "Evento": padrao_evento,
            "DataEmissao": padrao_emissao,
            "DataInicio": padrao_inicio,
            "DiaVencimento": padrao_vencimento,
            "InicioFat": padrao_inicio_fat,
            "Valor": padrao_valor
        }

        # Lógica de Estado (Session State)
        if aplicar_padroes:
            for col, val in cols_novas.items():
                df[col] = val
            st.session_state['df_dados'] = df
            st.toast("Valores padrão aplicados!", icon="✅")
        
        elif 'df_dados' not in st.session_state:
            for col, val in cols_novas.items():
                df[col] = val
            st.session_state['df_dados'] = df
        
        df_editavel = st.session_state['df_dados']

        st.subheader("2. Conferência e Edição")
        st.markdown("O **NomeCliente** aparece apenas para referência.")
        
        # Tabela editável
        df_final = st.data_editor(
            df_editavel, 
            num_rows="dynamic",
            use_container_width=True,
            column_config={
                "Valor": st.column_config.NumberColumn(format="%.2f"),
                "DataEmissao": st.column_config.DateColumn(format="DD/MM/YYYY"),
                "DataInicio": st.column_config.DateColumn(format="DD/MM/YYYY"),
                "InicioFat": st.column_config.DateColumn(format="DD/MM/YYYY"),
                "NomeCliente": st.column_config.TextColumn(disabled=True)
            }
        )
        
        st.session_state['df_dados'] = df_final

        # --- 4. GERAÇÃO DOS ARQUIVOS ---
        
        def fmt_data(d):
            if pd.isna(d) or str(d).strip() == "": return ""
            try: return d.strftime("%d/%m/%Y")
            except: return str(d)
        
        def fmt_valor(v):
            try: return "{:.2f}".format(float(v))
            except: return str(v)

        def gerar_txt_contrato(dataframe):
            buffer = io.StringIO()
            for index, row in dataframe.iterrows():
                v_formatado = fmt_valor(row['Valor'])
                linha = (
                    f"{row['CodEscritorio']};{row['CodigoCliente']};{row['Descricao']};"
                    f"{row['CodigoCliente']};{row['Tipo']};{row['Evento']};"
                    f"{fmt_data(row['DataEmissao'])};{fmt_data(row['DataInicio'])};"
                    f"{row['DiaVencimento']};{fmt_data(row['InicioFat'])};"
                    f"A;N;NULO;{v_formatado};{v_formatado}"
                )
                buffer.write(linha + "\n")
            return buffer.getvalue()

        def gerar_txt_faturamento(dataframe):
            buffer = io.StringIO()
            for index, row in dataframe.iterrows():
                linha = (
                    f"{row['CodEscritorio']};{row['CodigoCliente']};"
                    f"{fmt_data(row['InicioFat'])};A;GERENTE"
                )
                buffer.write(linha + "\n")
            return buffer.getvalue()

        # --- 5. EXPORTAÇÃO (ZIP) ---
        st.divider()
        st.subheader("3. Baixar Arquivos")
        
        col_btn, col_blank = st.columns([1, 2])
        
        with col_btn:
            # Este botão será estilizado em AZUL pelo CSS
            if st.button("📥 Gerar e Baixar Arquivos"):
                txt_contrato = gerar_txt_contrato(df_final)
                txt_faturamento = gerar_txt_faturamento(df_final)

                zip_buffer = io.BytesIO()
                with zipfile.ZipFile(zip_buffer, "a", zipfile.ZIP_DEFLATED, False) as zip_file:
                    zip_file.writestr("contratos.txt", txt_contrato)
                    zip_file.writestr("faturamentos.txt", txt_faturamento)
                
                st.download_button(
                    label="⬇️ Clique aqui para salvar o ZIP",
                    data=zip_buffer.getvalue(),
                    file_name="importacao_arquivos.zip",
                    mime="application/zip"
                )
                st.success("Arquivos gerados!")

    except Exception as e:
        st.error(f"Erro no processamento: {e}")