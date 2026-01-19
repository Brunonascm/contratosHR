import streamlit as st
import pandas as pd
import io
import zipfile
from datetime import date

# Configuração da Página
st.set_page_config(page_title="Gerador de Importação", layout="wide")
st.title("📝 Gerador de Importação - Contratos e Faturamento")

# --- 1. UPLOAD DO ARQUIVO ---
st.info("Suba o arquivo 'Clientes.txt' gerado anteriormente no sistema Domínio")
uploaded_file = st.file_uploader("Upload Clientes.txt", type=["txt", "csv"])

# --- 2. CONFIGURAÇÃO DOS VALORES PADRÃO (SIDEBAR) ---
st.sidebar.header("1. Valores Padrões")
st.sidebar.markdown("Estes valores serão aplicados a todos os clientes ao clicar em 'Preencher'.")

# Campos de configuração baseados no seu pedido
padrao_escritorio = st.sidebar.text_input("Código Escritório", "1")
padrao_descricao = st.sidebar.text_input("Descrição do Contrato", "HONORARIOS")
padrao_tipo = st.sidebar.text_input("Tipo do Contrato", "1")
padrao_evento = st.sidebar.text_input("Evento Honorários", "1")
padrao_emissao = st.sidebar.date_input("Data Emissão", date(2026, 1, 1))
padrao_inicio = st.sidebar.date_input("Data Início Contrato", date(2026, 1, 1))
padrao_vencimento = st.sidebar.number_input("Dia Vencimento", min_value=1, max_value=31, value=10)
padrao_inicio_fat = st.sidebar.date_input("Início Faturamento", date(2026, 1, 1))
padrao_valor = st.sidebar.number_input("Valor (R$)", min_value=0.0, value=1.00, step=1.0, format="%.2f")

aplicar_padroes = st.sidebar.button("Preencher Tabela com Padrões")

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
            st.error("O arquivo não tem colunas suficientes.")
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

        # Lógica de Estado (Session State) para manter edições manuais
        if aplicar_padroes:
            for col, val in cols_novas.items():
                df[col] = val
            st.session_state['df_dados'] = df
            st.success("Valores padrão aplicados!")
        
        elif 'df_dados' not in st.session_state:
            for col, val in cols_novas.items():
                df[col] = val
            st.session_state['df_dados'] = df
        
        df_editavel = st.session_state['df_dados']

        st.divider()
        st.subheader("2. Conferência e Edição")
        st.markdown("O campo **NomeCliente** aparece aqui apenas para facilitar sua conferência, ele **não** sairá nos arquivos finais.")
        
        # Tabela editável
        df_final = st.data_editor(
            df_editavel, 
            num_rows="dynamic",
            column_config={
                "Valor": st.column_config.NumberColumn(format="%.2f"), # Visualização com 2 casas
                "DataEmissao": st.column_config.DateColumn(format="DD/MM/YYYY"),
                "DataInicio": st.column_config.DateColumn(format="DD/MM/YYYY"),
                "InicioFat": st.column_config.DateColumn(format="DD/MM/YYYY"),
                "NomeCliente": st.column_config.TextColumn(disabled=True) # Bloqueia edição do nome para evitar confusão
            }
        )
        
        # Atualiza sessão com o que o usuário editou na grid
        st.session_state['df_dados'] = df_final

        # --- 4. GERAÇÃO DOS ARQUIVOS ---

        # Função para formatar data DD/MM/AAAA
        def fmt_data(d):
            if pd.isna(d) or str(d).strip() == "":
                return ""
            try:
                return d.strftime("%d/%m/%Y")
            except:
                return str(d)
        
        # Função para formatar valor com PONTO (1000.00)
        def fmt_valor(v):
            try:
                return "{:.2f}".format(float(v))
            except:
                return str(v)

        def gerar_txt_contrato(dataframe):
            buffer = io.StringIO()
            # Estrutura baseada no seu arquivo contratos.txt:
            # 1;10;HONORARIOS;10;1;1;01/01/2026;01/01/2026;10;01/01/2026;A;N;NULO;1.00;1.00
            for index, row in dataframe.iterrows():
                v_formatado = fmt_valor(row['Valor'])
                linha = (
                    f"{row['CodEscritorio']};"
                    f"{row['CodigoCliente']};"
                    f"{row['Descricao']};"
                    f"{row['CodigoCliente']};" # Repete CodCliente na col 4
                    f"{row['Tipo']};"
                    f"{row['Evento']};"
                    f"{fmt_data(row['DataEmissao'])};"
                    f"{fmt_data(row['DataInicio'])};"
                    f"{row['DiaVencimento']};"
                    f"{fmt_data(row['InicioFat'])};"
                    f"A;N;NULO;" # Constantes fixas do layout
                    f"{v_formatado};"
                    f"{v_formatado}" # Repete Valor na última col
                )
                buffer.write(linha + "\n")
            return buffer.getvalue()

        def gerar_txt_faturamento(dataframe):
            buffer = io.StringIO()
            # Estrutura baseada no seu arquivo faturamentos.txt:
            # 1;10;01/01/2026;A;GERENTE
            for index, row in dataframe.iterrows():
                linha = (
                    f"{row['CodEscritorio']};"
                    f"{row['CodigoCliente']};"
                    f"{fmt_data(row['InicioFat'])};"
                    f"A;GERENTE" # Constantes fixas
                )
                buffer.write(linha + "\n")
            return buffer.getvalue()

        # --- 5. EXPORTAÇÃO (ZIP) ---
        st.divider()
        st.subheader("3. Baixar Arquivos")

        if st.button("Gerar Arquivos"):
            # Gera o conteúdo dos textos
            txt_contrato = gerar_txt_contrato(df_final)
            txt_faturamento = gerar_txt_faturamento(df_final)

            # Cria o arquivo ZIP em memória
            zip_buffer = io.BytesIO()
            with zipfile.ZipFile(zip_buffer, "a", zipfile.ZIP_DEFLATED, False) as zip_file:
                zip_file.writestr("contratos.txt", txt_contrato)
                zip_file.writestr("faturamentos.txt", txt_faturamento)
            
            # Botão de Download Único
            st.download_button(
                label="⬇️ Baixar Pacote Completo (.zip)",
                data=zip_buffer.getvalue(),
                file_name="importacao_arquivos.zip",
                mime="application/zip"
            )

    except Exception as e:
        st.error(f"Erro no processamento: {e}")