import pandas as pd
from pathlib import Path

# caminhos relativos à pasta deste script, para funcionar rodando de qualquer pasta
pasta_db = Path(__file__).resolve().parent
pasta_raw = pasta_db / "raw_data"
pasta_clean = pasta_db / "clean_data"

arquivo_cargos = pasta_raw / "CARREIRA_082026.txt"
arquivo_aposentados = pasta_raw / "APOSENTADOS_052026_FULL.csv"

# tipos
tipos_cargos = {
    "Nome": "Texto", "CPF": "Texto", "Código da carreira": "Texto", "Descrição do cargo emprego": "Texto", 
    "UF da UPAG de vinculação": "Texto", "Denominação do órgão de atuação": "Texto", "Mês de referência": "Texto", 
    "Valor da remuneração": "Double"
}

tipos_aposentados = {
    "Nome": "Texto", "CPF": "Texto", "Matricula": "Texto", "Orgao": "Texto", "Sigla Orgao": "Texto",
    "Orgao vinculacao": "Texto", "Cargo emprego": "Texto", "Classe": "Texto", "Padrao": "Texto", "Referencia": "Texto",
    "Nivel": "Texto", "Tipo aposentadoria": "Texto", "Fund legal aposentadoria": "Texto", "Portaria aposentadoria": "Texto",
    "Dt ocorrencia inatividade": "Data", "Nome ocorrencia": "Texto", "Dt ingresso servico publico": "Data",
    "Valor aposentadoria": "Double"
}

# mapeamento para o banco
mapeamento_cargos = {
    "Nome": "nome",
    "CPF": "cpf",
    "Código da carreira": "codigo_carreira",
    "Descrição do cargo emprego": "descricao_cargo_emprego",
    "UF da UPAG de vinculação": "uf_upag",
    "Denominação do órgão de atuação": "orgao_atuacao",
    "Mês de referência": "mes_referencia",
    "Valor da remuneração": "valor_remuneracao",
}

mapeamento_aposentados = {
    "Nome": "nome",
    "CPF": "cpf",
    "Matricula": "matricula_servidor",
    "Orgao": "nome_orgao",
    "Sigla Orgao": "sigla_orgao",
    "Orgao vinculacao": "codigo_orgao_vinculacao",
    "Cargo emprego": "cargo",
    "Classe": "classe",
    "Padrao": "padrao",
    "Referencia": "referencia",
    "Nivel": "nivel",
    "Tipo aposentadoria": "tipo_aposentadoria",
    "Fund legal aposentadoria": "fundamentacao_aposentadoria",
    "Portaria aposentadoria": "portaria_aposentadoria",
    "Dt ocorrencia inatividade": "data_inatividade",
    "Nome ocorrencia": "ocorrencia_ingresso_servico_publico",
    "Dt ingresso servico publico": "data_ingresso_servico_publico",
    "Valor aposentadoria": "valor_aposentadoria",
}


def limpar_textos(df):
    df = df.copy()
    for coluna in df.select_dtypes(include=["object", "string"]).columns:
        df[coluna] = df[coluna].str.strip()

    df = df.replace(["", "NULL", "null", "N/A", "N/D"], pd.NA)
    return df

def ler_arquivo(caminho, skiprows=0, sem_cabecalho=False, colunas=None, corrigir_linha=None):

    opcoes = dict(
        sep=";", encoding="cp1252", skiprows=skiprows, dtype="string", header=None if sem_cabecalho else "infer",
        names=colunas if sem_cabecalho else None, skipinitialspace=True
    )

    if corrigir_linha:
        # só o engine "python" aceita uma função para consertar linhas com campos a mais
        opcoes.update(engine="python", on_bad_lines=corrigir_linha)
    else:
        opcoes.update(low_memory=False)

    df = pd.read_csv(caminho, **opcoes)

    df.columns = df.columns.str.strip()
    df = limpar_textos(df)

    colunas_validas = []
    for coluna in df.columns:
        if coluna and not coluna.startswith("Unnamed:"):
            colunas_validas.append(coluna)

    df = df[colunas_validas]
    df = df.dropna(axis=1, how="all")
    return df

def converter_real(serie):
    serie = serie.str.strip()
    serie = serie.str.replace(".", "", regex=False)
    serie = serie.str.replace(",", ".", regex=False)

    return pd.to_numeric(serie.str.replace(".", "", regex=False), errors="coerce")


def converter_data(serie):
    serie = serie.str.strip()
    resultado = pd.to_datetime(serie,format="%d/%m/%Y",errors="coerce")

    faltantes = resultado.isna() & serie.notna()
    resultado.loc[faltantes] = pd.to_datetime(serie.loc[faltantes],format="%d%m%Y",errors="coerce")
    return resultado


def converter_tipos(df, tipos):
    df = df.copy()

    for coluna, tipo in tipos.items():

        if coluna not in df.columns:
            print(f"Coluna não encontrada no arquivo: {coluna}")
            continue

        if tipo == "Texto":
            df[coluna] = df[coluna].astype("string")

        elif tipo == "Numérico":
            df[coluna] = pd.to_numeric(df[coluna], errors="coerce").astype("Int64")

        elif tipo == "Double":
            df[coluna] = converter_real(df[coluna])

        elif tipo == "Data":
            df[coluna] = converter_data(df[coluna])

    return df


def remover_totais(df):
    if "Nome" not in df.columns:
        return df

    linhas_servidores = []

    for nome in df["Nome"]:
        if pd.isna(nome):
            linhas_servidores.append(False)

        elif not nome.startswith("TOTAL"):
            linhas_servidores.append(True)

        else:
            linhas_servidores.append(False)

    df = df[linhas_servidores]
    return df


def juntar_portaria(campos):
    # Algumas portarias têm ";" no próprio texto (ex.: "PORT 874 DE 18/04/07; DOU 76 DE 20/04/07"),
    # o que deixa a linha com campos a mais. Os campos antes da portaria e os 4 depois dela
    # ficam sempre no lugar certo, então o excesso é juntado de volta na portaria.
    colunas = list(tipos_aposentados)
    inicio = colunas.index("Portaria aposentadoria")
    excesso = len(campos) - len(colunas)
    fim = inicio + 1 + excesso
    return campos[:inicio] + [";".join(campos[inicio:fim])] + campos[fim:]


def corrigir_simbolos(df):
    # No arquivo de aposentados, "º" e "§" quase sempre vêm gravados com bytes errados e
    # aparecem como "Ì" e "Ý" (ex.: "CF 40 Ý1Ì" em vez de "CF 40 §1º"). Esses dois casos são
    # mais de 99% dos caracteres especiais do arquivo, e só aparecem nos textos legais
    # (fundamentação, portaria e ocorrência). O restante mistura codificações diferentes
    # e fica como está; nome, cargo e órgão não têm caracteres especiais.
    df = df.copy()
    for coluna in df.select_dtypes(include=["string"]).columns:
        df[coluna] = df[coluna].str.replace("Ì", "º", regex=False).str.replace("Ý", "§", regex=False)
    return df


# log dos resultados
def log_dataframe(nome, df):
    with open(pasta_clean / "log.txt", "a", encoding="utf-8") as f:
        f.write(f"\n{'=' * 50}\n")
        f.write(f"{nome}\n")
        f.write(f"{'=' * 50}\n")

        f.write(f"Quantidade de registros: {len(df)}\n")
        f.write(f"Quantidade de colunas: {len(df.columns)}\n")

        f.write("\nTipos das colunas:\n")
        f.write(f"\n{df.dtypes.to_string()}\n")

        f.write("\nValores ausentes:\n")
        f.write(f"\n{df.isna().sum().to_string()}\n")

# processamento
# cargos: só é refeito se o arquivo bruto estiver em raw_data; senão, o cargos_limpos.csv atual é mantido
if arquivo_cargos.is_file():
    cargos = ler_arquivo(arquivo_cargos, skiprows=1)
    cargos = remover_totais(cargos)
    cargos = converter_tipos(cargos, tipos_cargos)
    log_dataframe(f"CARGOS ({arquivo_cargos.name})", cargos)

    cargos = cargos.rename(columns=mapeamento_cargos)
    cargos.to_csv(pasta_clean / "cargos_limpos.csv", index=False, encoding="utf-8")
else:
    print(f"{arquivo_cargos.name} não encontrado em raw_data: mantendo o cargos_limpos.csv existente.")

aposentados = ler_arquivo(arquivo_aposentados, corrigir_linha=juntar_portaria)
aposentados = remover_totais(aposentados)
aposentados = converter_tipos(aposentados, tipos_aposentados)
aposentados = corrigir_simbolos(aposentados)
log_dataframe(f"APOSENTADOS ({arquivo_aposentados.name})", aposentados)

aposentados = aposentados.rename(columns=mapeamento_aposentados)
aposentados.to_csv(pasta_clean / "aposentados_limpos.csv", index=False, encoding="utf-8")

print(f"Arquivos salvos em {pasta_clean}")