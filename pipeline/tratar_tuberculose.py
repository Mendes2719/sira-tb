"""
Tratamento da base de Tuberculose do SINAN/DATASUS.

Entrada: dados/brutos/TuberculoseDadosBrutos.csv  (saida de baixar_tuberculose.py)
Saida:   dados/processados/TuberculoseDadosTratados.csv
"""

from pathlib import Path

import pandas as pd

DADOS = Path(__file__).resolve().parent.parent / "dados"
ENTRADA = DADOS / "brutos" / "TuberculoseDadosBrutos.csv"
SAIDA = DADOS / "processados" / "TuberculoseDadosTratados.csv"

# 2014 tem preenchimento muito ruim nos campos de vulnerabilidade
# (POP_RUA, AGRAVDROGA e BENEF_GOV com 50% a 85% de nulo) porque
# esses campos ainda estavam sendo implantados. A partir de 2015 normaliza.
ANO_MIN, ANO_MAX = 2015, 2023

df = pd.read_csv(ENTRADA, sep=";", dtype=str, low_memory=False)
print(f"Entrada: {len(df):,} registros | {len(df.columns)} colunas")

# ---------------------------------------------------------------
# 1. Filtrar janela temporal
#    Registros fora do intervalo sao erro de preenchimento do campo
# ---------------------------------------------------------------
ano = pd.to_numeric(df["NU_ANO"], errors="coerce")
df = df[ano.between(ANO_MIN, ANO_MAX)].copy()
print(f"Apos filtro de ano: {len(df):,}")

# ---------------------------------------------------------------
# 2. Manter so quem tem desfecho utilizavel: cura (1) ou abandono (2)
#    Obito, transferencia, mudanca de diagnostico e falencia saem:
#    nao representam nem cura nem abandono.
# ---------------------------------------------------------------
enc = df["SITUA_ENCE"].astype(str).str.strip()
df = df[enc.isin(["1", "2"])].copy()
df["ABANDONO"] = (enc[enc.isin(["1", "2"])] == "2").astype(int)
print(f"Apos filtro de desfecho: {len(df):,}")

# ---------------------------------------------------------------
# 3. Decodificar idade
#    NU_IDADE_N: 1o digito = unidade (1 hora, 2 dia, 3 mes, 4 ano)
#    Ex.: 4048 = 48 anos | 3011 = 11 meses -> 0 anos
# ---------------------------------------------------------------
idade = df["NU_IDADE_N"].astype(str).str.strip().str.zfill(4)
unidade = idade.str[0]
valor = pd.to_numeric(idade.str[1:], errors="coerce")

df["IDADE"] = valor.where(unidade == "4", 0)          # menor de 1 ano vira 0
df.loc[~unidade.isin(["1", "2", "3", "4"]), "IDADE"] = pd.NA
df.loc[df["IDADE"] > 120, "IDADE"] = pd.NA            # valor implausivel

# ---------------------------------------------------------------
# 4. Datas: converter e anular sentinelas
#    18991230 e 19000101 sao "sem data" no DATASUS.
#    O arquivo de 2016 veio do DBF e traz data em formato ISO
#    (2016-08-01) em vez de 20160801 -- por isso o fallback.
# ---------------------------------------------------------------
SENTINELAS = {"18991230", "19000101", "00000000", "1899-12-30", "1900-01-01"}
COLS_DATA = [c for c in df.columns if c.startswith("DT_")]

for c in COLS_DATA:
    s = df[c].astype(str).str.strip()
    s = s.where(~s.isin(SENTINELAS) & s.ne("nan") & s.ne(""))

    d = pd.to_datetime(s, format="%Y%m%d", errors="coerce")
    faltou = d.isna() & s.notna()
    if faltou.any():
        d[faltou] = pd.to_datetime(s[faltou], format="%Y-%m-%d", errors="coerce")
    df[c] = d

# Datas com ano implausivel sao erro de digitacao e nao sentinela
# conhecida, entao escapam do filtro acima. Foram encontrados
# registros de 1922, 2002, 2025 e 2026 em DT_INIC_TR.
for c in COLS_DATA:
    df.loc[df[c].notna() & ~df[c].dt.year.between(2014, 2024), c] = pd.NaT

# ---------------------------------------------------------------
# 5. Remover colunas que nao podem entrar no modelo
# ---------------------------------------------------------------
# (a) VAZAMENTO - so existem durante ou depois do tratamento.
#     Na hora da predicao real (na notificacao) estariam vazias.
#     Mante-las daria um modelo excelente na validacao e inutil na pratica.
VAZAMENTO = [
    "SITUA_ENCE", "DT_ENCERRA", "SITUA_9_M", "SITUA_12_M",
    "BACILOSC_1", "BACILOSC_2", "BACILOSC_3", "BACILOSC_4",
    "BACILOSC_5", "BACILOSC_6", "BAC_APOS_6", "ANT_RETRO",
    "TRANSF", "UF_TRANSF", "MUN_TRANSF", "DT_MUDANCA", "NU_COMU_EX",
    "SG_UF_2", "ID_MUNIC_2", "SG_UF_AT", "ID_MUNIC_A", "DT_NOTI_AT",
    "TRAT_SUPER", "TRATSUP_AT", "DOENCA_TRA", "TEST_SENSI",
]
# (b) ADMINISTRATIVAS - controle interno do sistema, sem valor clinico
ADMIN = [
    "TP_NOT", "ID_AGRAVO", "NDUPLIC_N", "IN_VINCULA", "MIGRADO_W",
    "CS_FLXRET", "FLXRECEBI", "TPUNINOT", "ID_PAIS", "ANO_NASC",
    "NU_IDADE_N", "ID_REGIONA", "ID_RG_RESI", "DT_DIGITA",
] + [c for c in df.columns if c.startswith("DT_TRANS")]
# (c) DESCONTINUADAS - a ficha do SINAN mudou em 2018 e estes campos
#     deixaram de ser coletados. Sao 100% vazios de 2019 em diante,
#     entao nao servem para prever casos novos.
DESCONTINUADAS = [
    "INSTITUCIO", "TESTE_TUBE", "EXTRAPU2_N", "BACILOS_E2", "CULTURA_OU",
    "RIFAMPICIN", "ISONIAZIDA", "ETAMBUTOL", "ESTREPTOMI", "PIRAZINAMI",
    "ETIONAMIDA", "OUTRAS", "OUTRAS_DES", "ID_OCUPA_N", "AGRAVOUTDE",
    "EXTRAPUL_O", "BACILOSC_O", "AGRAVOUTRA",
]
# (d) INSTAVEIS - preenchimento oscila demais entre os anos
#     EXTRAPU1_N: ~85% de ausencia em todos os anos, exceto 2019 (3%)
INSTAVEIS = ["EXTRAPU1_N"]

df = df.drop(columns=[c for c in VAZAMENTO + ADMIN + DESCONTINUADAS + INSTAVEIS
                      if c in df.columns])

# ---------------------------------------------------------------
# 6. Codigos de ausencia viram nulo
#    9 = Ignorado | 0 = em branco
#    Isso tambem alinha as duas versoes da ficha: a antiga escrevia
#    "0" para campo vazio e a nova deixa vazio de verdade.
#
#    CS_ESCOL_N fica FORA desta lista: nela o codigo 0 significa
#    ANALFABETO, uma categoria legitima, e nao campo vazio.
# ---------------------------------------------------------------
CATEGORICAS = [
    "CS_SEXO", "CS_RACA", "CS_GESTANT", "FORMA", "TRATAMENTO",
    "RAIOX_TORA", "BACILOSC_E", "CULTURA_ES", "HISTOPATOL", "TEST_MOLEC", "HIV",
    "AGRAVAIDS", "AGRAVALCOO", "AGRAVDIABE", "AGRAVDOENC", "AGRAVDROGA",
    "AGRAVTABAC", "POP_LIBER", "POP_RUA", "POP_SAUDE", "POP_IMIG", "BENEF_GOV",
]
for c in CATEGORICAS:
    if c in df.columns:
        df[c] = df[c].replace({"9": pd.NA, "0": pd.NA})

# ---------------------------------------------------------------
# 7. Padronizar codigos geograficos
#    O arquivo de 2016 veio do DBF com codigo de municipio de 6
#    digitos (sem o digito verificador); o resto da base usa 7.
#    Sem padronizar, a mesma cidade vira duas categorias.
# ---------------------------------------------------------------
for c in ["ID_MUNICIP", "ID_MN_RESI"]:
    df[c] = df[c].astype(str).str.strip().str[:6]
    df.loc[~df[c].str.fullmatch(r"\d{6}"), c] = pd.NA

for c in ["SG_UF_NOT", "SG_UF"]:
    df[c] = df[c].astype(str).str.strip().str.zfill(2)
    df.loc[~df[c].str.fullmatch(r"[1-5]\d"), c] = pd.NA

# ---------------------------------------------------------------
# 8. Variaveis derivadas
# ---------------------------------------------------------------
# 8.1 Intervalo entre diagnostico e inicio do tratamento
df["DIAS_DIAG_TRAT"] = (df["DT_INIC_TR"] - df["DT_DIAG"]).dt.days
df.loc[~df["DIAS_DIAG_TRAT"].between(-30, 365), "DIAS_DIAG_TRAT"] = pd.NA

# 8.2 Mes da notificacao, para captar sazonalidade
df["MES_NOTIFICACAO"] = df["DT_NOTIFIC"].dt.month

# 8.3 Numero de contatos identificados
df["NU_CONTATO"] = pd.to_numeric(df["NU_CONTATO"], errors="coerce")
df.loc[~df["NU_CONTATO"].between(0, 50), "NU_CONTATO"] = pd.NA

# 8.4 Ano como variavel numerica
#     A taxa de abandono subiu de 14,8% (2015) para 21,7% (2023).
#     Sem esta variavel o modelo mistura epocas com niveis de risco diferentes.
df["NU_ANO"] = pd.to_numeric(df["NU_ANO"], errors="coerce")

# A contagem de vulnerabilidades e calculada mais adiante, na secao 9.5,
# porque depende dos nulos produzidos pela traducao dos codigos.

# ---------------------------------------------------------------
# 9. Traduzir codigos para texto legivel
#    Nao atrapalha o XGBoost (categoricas viram dummies ou dtype
#    category no treino) e deixa os graficos do SHAP legiveis.
# ---------------------------------------------------------------
SIM_NAO = {"1": "Sim", "2": "Nao"}

MAPAS = {
    "CS_SEXO":    {"M": "Masculino", "F": "Feminino", "I": pd.NA},
    "CS_RACA":    {"1": "Branca", "2": "Preta", "3": "Amarela",
                   "4": "Parda", "5": "Indigena"},
    "CS_GESTANT": {"1": "1o trimestre", "2": "2o trimestre", "3": "3o trimestre",
                   "4": "Idade gestacional ignorada", "5": "Nao",
                   "6": "Nao se aplica"},
    "FORMA":      {"1": "Pulmonar", "2": "Extrapulmonar",
                   "3": "Pulmonar + Extrapulmonar"},
    "TRATAMENTO": {"1": "Caso novo", "2": "Recidiva",
                   "3": "Reingresso apos abandono", "4": "Nao sabe",
                   "5": "Transferencia", "6": "Pos-obito"},
    "RAIOX_TORA": {"1": "Suspeito", "2": "Normal",
                   "3": "Outra patologia", "4": "Nao realizado"},
    "BACILOSC_E": {"1": "Positiva", "2": "Negativa",
                   "3": "Nao realizada", "4": "Nao se aplica"},
    "CULTURA_ES": {"1": "Positiva", "2": "Negativa",
                   "3": "Em andamento", "4": "Nao realizada"},
    "HISTOPATOL": {"1": "BAAR positivo", "2": "Sugestivo de TB",
                   "3": "Nao sugestivo de TB", "4": "Nao realizado"},
    "TEST_MOLEC": {"1": "Detectavel sensivel a rifampicina",
                   "2": "Detectavel resistente a rifampicina",
                   "3": "Nao detectavel", "4": "Inconclusivo",
                   "5": "Nao realizado"},
    "HIV":        {"1": "Positivo", "2": "Negativo",
                   "3": "Em andamento", "4": "Nao realizado"},
    "AGRAVAIDS": SIM_NAO, "AGRAVALCOO": SIM_NAO, "AGRAVDIABE": SIM_NAO,
    "AGRAVDOENC": SIM_NAO, "AGRAVDROGA": SIM_NAO, "AGRAVTABAC": SIM_NAO,
    "POP_LIBER": SIM_NAO, "POP_RUA": SIM_NAO, "POP_SAUDE": SIM_NAO,
    "POP_IMIG": SIM_NAO, "BENEF_GOV": SIM_NAO,
}
for c, m in MAPAS.items():
    if c in df.columns:
        df[c] = df[c].map(m)

# Escolaridade fica NUMERICA de proposito: e uma escala ordinal
# (0 = analfabeto ... 8 = superior completo). Como numero, o XGBoost
# aprende a ordem sozinho; como texto, perderia essa informacao.
# 9 = Ignorado e 10 = Nao se aplica viram nulo.
df["CS_ESCOL_N"] = pd.to_numeric(df["CS_ESCOL_N"], errors="coerce")
df.loc[~df["CS_ESCOL_N"].between(0, 8), "CS_ESCOL_N"] = pd.NA

# Incoerencia: 5 pacientes do sexo masculino marcados como gestantes.
# Volume irrelevante, mas e erro de digitacao evidente.
GESTACAO = ["1o trimestre", "2o trimestre", "3o trimestre",
            "Idade gestacional ignorada"]
df.loc[(df["CS_SEXO"] == "Masculino") & df["CS_GESTANT"].isin(GESTACAO),
       "CS_GESTANT"] = pd.NA

# ---------------------------------------------------------------
# 10. Renomear colunas
# ---------------------------------------------------------------
df = df.rename(columns={
    "DT_NOTIFIC": "DATA_NOTIFICACAO",   "NU_ANO": "ANO",
    "SG_UF_NOT": "UF_NOTIFICACAO",      "ID_MUNICIP": "MUNICIPIO_NOTIFICACAO",
    "DT_DIAG": "DATA_DIAGNOSTICO",      "CS_SEXO": "SEXO",
    "CS_GESTANT": "GESTANTE",           "CS_RACA": "RACA_COR",
    "CS_ESCOL_N": "ESCOLARIDADE",       "SG_UF": "UF_RESIDENCIA",
    "ID_MN_RESI": "MUNICIPIO_RESIDENCIA",
    "TRATAMENTO": "TIPO_ENTRADA",       "RAIOX_TORA": "RAIO_X_TORAX",
    "FORMA": "FORMA_CLINICA",
    "AGRAVAIDS": "TEM_AIDS",            "AGRAVALCOO": "USA_ALCOOL",
    "AGRAVDIABE": "TEM_DIABETES",       "AGRAVDOENC": "TEM_DOENCA_MENTAL",
    "AGRAVDROGA": "USA_DROGAS",         "AGRAVTABAC": "TABAGISTA",
    "BACILOSC_E": "BACILOSCOPIA_ESCARRO",
    "CULTURA_ES": "CULTURA_ESCARRO",    "HISTOPATOL": "HISTOPATOLOGIA",
    "TEST_MOLEC": "TESTE_MOLECULAR",    "HIV": "SOROLOGIA_HIV",
    "DT_INIC_TR": "DATA_INICIO_TRATAMENTO",
    "NU_CONTATO": "QTD_CONTATOS",       "POP_LIBER": "PRIVADO_LIBERDADE",
    "POP_RUA": "SITUACAO_DE_RUA",       "POP_SAUDE": "PROFISSIONAL_SAUDE",
    "POP_IMIG": "IMIGRANTE",            "BENEF_GOV": "RECEBE_BENEFICIO_SOCIAL",
})

# ---------------------------------------------------------------
# 10.5 Contagem de vulnerabilidades acumuladas
#      Captura o efeito cumulativo: a taxa de abandono cresce de forma
#      quase monotonica conforme o paciente acumula fatores.
#
#      Precisa vir DEPOIS da traducao (secao 9): o .map() converte em
#      nulo qualquer codigo fora do dicionario, e a contagem tem que
#      refletir os nulos finais. Calculada antes, POP_IMIG gerava 6.282
#      registros com a contagem de nao informadas subestimada em 1.
#
#      ATENCAO: nulo NAO e o mesmo que "Nao". Por isso a contagem de
#      campos nao informados entra como variavel propria, e a contagem
#      de vulnerabilidades e anulada quando nenhum dos sete campos foi
#      preenchido.
#
#      PROFISSIONAL_SAUDE nao entra: e populacao especial de vigilancia
#      epidemiologica, nao fator de vulnerabilidade social.
# ---------------------------------------------------------------
VULNERAB = ["USA_ALCOOL", "USA_DROGAS", "TABAGISTA", "TEM_DOENCA_MENTAL",
            "SITUACAO_DE_RUA", "PRIVADO_LIBERDADE", "IMIGRANTE"]

df["QTD_VULNERABILIDADES"] = sum((df[c] == "Sim").astype(int) for c in VULNERAB)
df["VULNERAB_NAO_INFORMADAS"] = sum(df[c].isna().astype(int) for c in VULNERAB)
df.loc[df["VULNERAB_NAO_INFORMADAS"] == len(VULNERAB),
       "QTD_VULNERABILIDADES"] = pd.NA

# ---------------------------------------------------------------
# 11. Remover colunas redundantes
#     A informacao ja esta em outra coluna.
#
#     MUNICIPIO_NOTIFICACAO e MUNICIPIO_RESIDENCIA sao MANTIDOS, mas
#     nao entram no modelo como estao. Com 5.174 e 5.322 categorias,
#     usados diretamente pioram o modelo (AUC 0,7760 -> 0,7728).
#     Servem de chave para duas variaveis criadas no TREINO:
#       - volume de casos do municipio
#       - taxa de abandono historica do municipio (target encoding)
#     Juntas, elevam a AUC de 0,7760 para 0,7859. Ganho confirmado
#     em tres cortes temporais (teste 2021, 2022 e 2023).
#
#     As duas variaveis NAO sao calculadas aqui de proposito: a taxa
#     de abandono usa o alvo, e calcula-la sobre a base inteira faria
#     o modelo ver o resultado do teste. Elas precisam ser calculadas
#     so com os anos de treino.
# ---------------------------------------------------------------
REMOVER = [
    "REINGRESSO_APOS_ABANDONO",   # derivada de TIPO_ENTRADA
    "TEM_AIDS",                   # subconjunto de SOROLOGIA_HIV positivo
]
df = df.drop(columns=[c for c in REMOVER if c in df.columns])

# ---------------------------------------------------------------
# 12. Salvar
# ---------------------------------------------------------------
df = df.drop_duplicates()
df.to_csv(SAIDA, index=False, sep=";", encoding="utf-8-sig")

print(f"\nSaida: {len(df):,} registros | {len(df.columns)} colunas "
      f"| abandono {df['ABANDONO'].mean()*100:.1f}%")

print("\nano     casos   abandono   trat. sem data")
for a, g in df.groupby("ANO"):
    print(f"{a}  {len(g):>7,}   {g['ABANDONO'].mean()*100:5.1f}%   "
          f"{g['DATA_INICIO_TRATAMENTO'].isna().mean()*100:5.1f}%")

print("\nabandono por perfil:")
for c in ["TIPO_ENTRADA", "SITUACAO_DE_RUA", "QTD_VULNERABILIDADES"]:
    g = df.groupby(c, dropna=False)["ABANDONO"].agg(["size", "mean"])
    g["mean"] = (g["mean"] * 100).round(1)
    print(f"\n{c}\n{g.to_string()}")

print("\n% de nulos por coluna:")
print((df.isna().mean() * 100).round(1).sort_values(ascending=False).to_string())

# ---------------------------------------------------------------
# 13. Diagnostico de coerencia cronologica
#     Nao corrige nada: apenas mede. Tratamento empirico antes da
#     confirmacao laboratorial e notificacao antes do diagnostico
#     definitivo sao situacoes clinicas reais, nao erro de dado.
# ---------------------------------------------------------------
n = df["DATA_NOTIFICACAO"]
dg = df["DATA_DIAGNOSTICO"]
t = df["DATA_INICIO_TRATAMENTO"]

print("\ncoerencia cronologica (nao corrigida, apenas medida):")
print(f"  diagnostico depois da notificacao : {(dg > n).sum():>6,}  "
      f"({(dg > n).mean()*100:.2f}%)")
print(f"  tratamento antes do diagnostico   : {(t < dg).sum():>6,}  "
      f"({(t < dg).mean()*100:.2f}%)")
print(f"  tratamento >365d apos diagnostico : {((t - dg).dt.days > 365).sum():>6,}  "
      f"({((t - dg).dt.days > 365).mean()*100:.2f}%)")
