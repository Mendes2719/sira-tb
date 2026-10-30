"""
Preparacao da base tratada para o modelo. Usado por
importancia_variaveis.py, remover_variaveis.py, treinar_modelo.py,
matriz_correlacao.py e comparar_modelos.py.

preparar() faz tres coisas (carregar() e municipio() fazem as partes
separadas, para quem precisa de outra divisao dos dados):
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

NUMERICAS = ["ANO", "IDADE", "ESCOLARIDADE", "QTD_CONTATOS", "QTD_VULNERABILIDADES",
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

# Configuracao de referencia das analises (importancia, selecao de
# variaveis e comparacao de modelos). Foi a configuracao da API ate a
# versao 1 do modelo.
# Sem scale_pos_weight: com ele a AUC era 0,7859 e a probabilidade media
# prevista era 47%, contra 22% de abandono real. Sem ele, AUC 0,7873 e
# media prevista de 21,4% -- a probabilidade passa a significar algo.
PARAMS = dict(n_estimators=200, max_depth=6, learning_rate=0.1,
              enable_categorical=True, tree_method="hist", n_jobs=-1, random_state=1)

# Configuracao do modelo da API (versao 2), escolhida por random search na
# validacao de 2022 (comparar_modelos.py): AUC de validacao 0,7837, contra
# 0,7812 de PARAMS. O numero de arvores sai da parada antecipada em
# treinar_modelo.py.
PARAMS_FINAIS = dict(max_depth=6, learning_rate=0.0253, min_child_weight=5.4511, subsample=0.6561,
                     colsample_bytree=0.9628, reg_lambda=15.9383, gamma=0.1421,
                     enable_categorical=True, tree_method="hist", n_jobs=-1, random_state=1)


def criar_modelo():
    return xgb.XGBClassifier(**PARAMS)


def tabela_taxa(chave, y, media):
    t = pd.DataFrame({"k": chave, "y": y}).groupby("k")["y"].agg(["sum", "count"])
    return (t["sum"] + SUAVIZACAO * media) / (t["count"] + SUAVIZACAO)


def carregar(caminho=PROCESSADOS / "TuberculoseDadosTratados.csv"):
    """Le a base e devolve X (ainda com o codigo do municipio), alvo, ano e data de notificacao."""
    # tudo como texto: codigos como UF (35) nao podem virar 35.0
    df = pd.read_csv(caminho, sep=";", dtype=str)
    df.columns = df.columns.str.replace("\ufeff", "").str.strip()

    y = df["ABANDONO"].astype(int).values
    ano = pd.to_numeric(df["ANO"], errors="coerce").values
    data = pd.to_datetime(df["DATA_NOTIFICACAO"], errors="coerce").values

    fora = ["ABANDONO"] + [c for c in df.columns if c.startswith("DATA_")] + IGNORAR
    X = df.drop(columns=[c for c in fora if c in df.columns])
    for c in X.columns:
        if c in NUMERICAS:
            X[c] = pd.to_numeric(X[c], errors="coerce")
        elif c != MUNICIPIO:
            X[c] = X[c].astype("category")
    return X, y, ano, data


def preparar(caminho=PROCESSADOS / "TuberculoseDadosTratados.csv", ano_teste=2023, com_tabela=False):
    X, y, ano, _ = carregar(caminho)
    treino, teste = ano < ano_teste, ano == ano_teste
    X, tabela = municipio(X, y, treino)
    if com_tabela:
        return X, y, treino, teste, tabela
    return X, y, treino, teste


def municipio(X, y, treino):
    """Troca o codigo do municipio por volume e taxa de abandono, calculados SO
    com as linhas de treino. Devolve tambem a tabela que a predicao precisa."""
    X = X.copy()
    vazio = X[MUNICIPIO].isna().values
    chave = X[MUNICIPIO].fillna("").values
    idx = np.where(treino)[0]
    media = y[treino].mean()

    volume = pd.Series(chave[treino]).value_counts()
    taxa = tabela_taxa(chave[treino], y[treino], media)
    X["VOL_MUN_RES"] = pd.Series(chave).map(volume).fillna(0).values

    # fora do treino: taxa do treino inteiro; treino: cada paciente calculado
    # sem ele mesmo (5 dobras), para o modelo nao ver o proprio alvo
    tx = pd.Series(chave).map(taxa).fillna(media).values
    for a, b in KFold(5, shuffle=True, random_state=0).split(idx):
        t = tabela_taxa(chave[idx[a]], y[idx[a]], media)
        tx[idx[b]] = pd.Series(chave[idx[b]]).map(t).fillna(media).values
    X["TX_MUN_RES"] = tx

    X.loc[vazio, ["VOL_MUN_RES", "TX_MUN_RES"]] = np.nan
    X = X.drop(columns=MUNICIPIO)

    # o que a predicao precisa para repetir este calculo. A taxa vai sem
    # arredondar: arredondada, ela as vezes cai do outro lado de um ponto de
    # corte das arvores e a API devolve uma probabilidade diferente da do treino
    tabela = {"volume": volume.drop("", errors="ignore").astype(int).to_dict(),
              "taxa": taxa.drop("", errors="ignore").to_dict(),
              "media": float(media)}
    return X, tabela
