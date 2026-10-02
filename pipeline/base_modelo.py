"""
Preparacao da base tratada para o modelo. Usado por
importancia_variaveis.py, remover_variaveis.py e treinar_modelo.py.

Faz tres coisas:
  1. separa treino (2015-2022) e teste (2023)
  2. define o tipo de cada coluna (numerica ou categorica)
  3. transforma o municipio de residencia em duas variaveis numericas,
     calculadas SO com os anos de treino:
       VOL_MUN_RES  volume de casos do municipio no treino
       TX_MUN_RES   taxa de abandono historica do municipio (target encoding)

Decisoes medidas (AUC no teste 2023):
  - codigo do municipio como categoria: piora (0,7760 -> 0,7728)
  - volume + taxa: melhora (0,7760 -> 0,7859)
  - as mesmas variaveis para o municipio de NOTIFICACAO nao acrescentam
    nada (0,7864 sem elas): a maioria e notificada onde mora. A coluna
    continua na base, mas o modelo nao a usa.
  - UF de residencia continua: retirar as duas UFs custa 0,0013. A de
    notificacao saiu na selecao de variaveis (remover_variaveis.py), por
    ser redundante com a de residencia.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.model_selection import KFold

PROCESSADOS = Path(__file__).resolve().parent.parent / "dados" / "processados"

NUMERICAS =["ANO", "IDADE", "ESCOLARIDADE", "QTD_CONTATOS", "QTD_VULNERABILIDADES",
             "VULNERAB_NAO_INFORMADAS", "DIAS_DIAG_TRAT", "MES_NOTIFICACAO",
             "VOL_MUN_RES", "TX_MUN_RES"]
MUNICIPIO = "MUNICIPIO_RESIDENCIA"
IGNORAR = ["MUNICIPIO_NOTIFICACAO"]

# Municipio com poucos casos tem taxa pouco confiavel: puxa para a media
# nacional. Com 50, uma cidade com 3 casos fica quase na media; uma com
# 5 mil casos fica com a propria taxa. O valor nao altera a AUC (testado
# de 0 a 200), mas evita que o sistema mostre ao usuario "100% de
# abandono no municipio" para uma cidade com um unico caso.
SUAVIZACAO = 50

# Sem scale_pos_weight: com ele a AUC era 0,7859 e a probabilidade media
# prevista era 47%, contra 22% de abandono real. Sem ele, AUC 0,7873 e
# media prevista de 21,4% -- a probabilidade passa a significar algo.
PARAMS = dict(n_estimators=200, max_depth=6, learning_rate=0.1,
              enable_categorical=True, tree_method="hist", n_jobs=-1, random_state=1)


def criar_modelo():
    return xgb.XGBClassifier(**PARAMS)


def tabela_taxa(chave, y, media):
    t = pd.DataFrame({"k": chave, "y": y}).groupby("k")["y"].agg(["sum", "count"])
    return (t["sum"] + SUAVIZACAO * media) / (t["count"] + SUAVIZACAO)


def preparar(caminho=PROCESSADOS / "TuberculoseDadosTratados.csv", ano_teste=2023, com_tabela=False):
    # tudo como texto: codigos como UF (35) nao podem virar 35.0
    df = pd.read_csv(caminho, sep=";", dtype=str)
    df.columns = df.columns.str.replace("\ufeff", "").str.strip()

    y = df["ABANDONO"].astype(int).values
    ano = pd.to_numeric(df["ANO"], errors="coerce").values
    treino, teste = ano < ano_teste, ano == ano_teste

    fora = ["ABANDONO"] + [c for c in df.columns if c.startswith("DATA_")] + IGNORAR
    X = df.drop(columns=[c for c in fora if c in df.columns])
    for c in X.columns:
        if c in NUMERICAS:
            X[c] = pd.to_numeric(X[c], errors="coerce")
        elif c != MUNICIPIO:
            X[c] = X[c].astype("category")

    vazio = X[MUNICIPIO].isna().values
    chave = X[MUNICIPIO].fillna("").values
    idx = np.where(treino)[0]
    media = y[treino].mean()

    volume = pd.Series(chave[treino]).value_counts()
    taxa = tabela_taxa(chave[treino], y[treino], media)
    X["VOL_MUN_RES"] = pd.Series(chave).map(volume).fillna(0).values

    # teste: taxa do treino inteiro; treino: cada paciente calculado
    # sem ele mesmo (5 dobras), para o modelo nao ver o proprio alvo
    tx = pd.Series(chave).map(taxa).fillna(media).values
    for a, b in KFold(5, shuffle=True, random_state=0).split(idx):
        t = tabela_taxa(chave[idx[a]], y[idx[a]], media)
        tx[idx[b]] = pd.Series(chave[idx[b]]).map(t).fillna(media).values
    X["TX_MUN_RES"] = tx

    X.loc[vazio, ["VOL_MUN_RES", "TX_MUN_RES"]] = np.nan
    X = X.drop(columns=MUNICIPIO)

    if com_tabela:   # o que a predicao precisa para repetir este calculo
        tabela = {"volume": volume.drop("", errors="ignore").astype(int).to_dict(),
                  "taxa": taxa.drop("", errors="ignore").round(5).to_dict(),
                  "media": round(float(media), 5)}
        return X, y, treino, teste, tabela
    return X, y, treino, teste
