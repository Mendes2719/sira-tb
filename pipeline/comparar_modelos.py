"""
Validacao e comparacao de modelos.

Entrada: dados/processados/TuberculoseDadosModelo.csv
Saidas:  resultados/comparacao_modelos/  tabelas .csv, figuras .png e resultados.json

  1. Divisao dos dados: a atual (treino e teste) contra a divisao tripla
     70/15/15 aleatoria, 70/15/15 temporal e tripla por ano
  2. Pre-processamento: texto para numero (one-hot) e padronizacao, e o
     efeito de cada um no XGBoost e no SVM
  3. Overfitting: treino x validacao e curvas de complexidade
  4. Ajuste de hiperparametros na validacao (2022): grid search e random search
  5. Comparacao final: cada modelo, com a configuracao escolhida na
     validacao, e retreinado com 2015-2022 e avaliado uma vez no teste (2023),
     com matriz de confusao e intervalos de confianca. Os dois XGBoost sao o
     modelo anterior e o atual da API.

Divisao adotada: treino 2015-2021, validacao 2022, teste 2023. A validacao
escolhe hiperparametros e modelo; o teste so e usado no fim.
O modelo da API (modelo/) e treinado por treinar_modelo.py, nao por este script.
"""

import json
import os
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
from scipy.stats import loguniform, randint, uniform
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.impute import SimpleImputer
from sklearn.kernel_approximation import Nystroem
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, brier_score_loss, roc_auc_score, roc_curve)
from sklearn.model_selection import ParameterGrid, ParameterSampler, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler
from sklearn.svm import SVC, LinearSVC
from sklearn.tree import DecisionTreeClassifier

from base_modelo import NUMERICAS, PARAMS, carregar, criar_modelo, municipio
from figuras_comparacao import desenhar

RAIZ = Path(__file__).resolve().parent.parent
ENTRADA = RAIZ / "dados" / "processados" / "TuberculoseDadosModelo.csv"
RAPIDO = os.environ.get("RAPIDO") == "1"   # teste do script em minutos: buscas reduzidas
SAIDA = RAIZ / "resultados" / "comparacao_modelos" / ("teste_rapido" if RAPIDO else "")
CAPACIDADE = 0.30          # perto da cobertura de TDO no pais (33,3% em 2024): o sistema prioriza 30%
N_SVM_RBF = 2_000 if RAPIDO else 20_000   # SVM com kernel nao escala: treina com uma amostra (ver secao 4)
BOOTSTRAP = 20 if RAPIDO else 1000
SEMENTE = 0

SAIDA.mkdir(parents=True, exist_ok=True)
R = {}                     # tudo que vai para resultados.json


def log(msg):
    print(msg, flush=True)


# ---------------------------------------------------------------- metricas
def metricas(y, prob, corte, probabilidade=True):
    """Metricas de ranking (AUC, KS, AUC-PR), Brier (so para probabilidades) e
    da matriz de confusao no corte dado."""
    fpr, tpr, _ = roc_curve(y, prob)
    pred = prob >= corte
    vp, fp = int((pred & (y == 1)).sum()), int((pred & (y == 0)).sum())
    fn, vn = int((~pred & (y == 1)).sum()), int((~pred & (y == 0)).sum())
    precisao = vp / (vp + fp) if vp + fp else 0.0
    recall = vp / (vp + fn)
    return {"auc": roc_auc_score(y, prob), "ks": float((tpr - fpr).max()),
            "auc_pr": average_precision_score(y, prob),
            "brier": brier_score_loss(y, prob) if probabilidade else None,
            "corte": float(corte), "sinalizados": float(pred.mean()),
            "acuracia": (vp + vn) / len(y), "precisao": precisao, "recall": recall,
            "especificidade": vn / (vn + fp), "taxa_falso_positivo": fp / (fp + vn),
            "taxa_falso_negativo": fn / (fn + vp), "valor_preditivo_negativo": vn / (vn + fn) if vn + fn else 0.0,
            "f1": 2 * precisao * recall / (precisao + recall) if precisao + recall else 0.0,
            "vp": vp, "fp": fp, "fn": fn, "vn": vn}


def auc(y, s):
    return roc_auc_score(y, s)


# ---------------------------------------------------------------- dados
log("carregando a base")
X0, y, ano, data = carregar(ENTRADA)
N = len(y)
TREINO, VAL, TESTE = ano <= 2021, ano == 2022, ano == 2023

X, tabela = municipio(X0, y, TREINO)     # municipio calculado so com 2015-2021
NUM = [c for c in X.columns if c in NUMERICAS]
CAT = [c for c in X.columns if c not in NUMERICAS]
yt, yv, yte = y[TREINO], y[VAL], y[TESTE]
log(f"{N:,} pacientes | treino {TREINO.sum():,} | validacao {VAL.sum():,} | teste {TESTE.sum():,}")


def parte(mask):
    return {"pacientes": int(mask.sum()), "fracao": float(mask.mean()), "abandono": float(y[mask].mean())}


# ================================================================ 1. divisao dos dados
log("\n1. divisao dos dados (XGBoost com os parametros de referencia)")


def avaliar_divisao(nome, treino, val, teste, descricao):
    Xd, _ = municipio(X0, y, treino)
    m = criar_modelo().fit(Xd[treino], y[treino])
    linha = {"divisao": nome, "descricao": descricao, "treino": parte(treino), "teste": parte(teste),
             "auc_treino": auc(y[treino], m.predict_proba(Xd[treino])[:, 1]),
             "auc_teste": auc(y[teste], m.predict_proba(Xd[teste])[:, 1])}
    if val is not None:
        linha["validacao"] = parte(val)
        linha["auc_validacao"] = auc(y[val], m.predict_proba(Xd[val])[:, 1])
    log(f"  {nome:<28} treino {linha['auc_treino']:.4f}  "
        f"val {linha.get('auc_validacao', float('nan')):.4f}  teste {linha['auc_teste']:.4f}")
    return linha, m, Xd


divisoes = []
linha, _, _ = avaliar_divisao("Atual (2 partes)", ano <= 2022, None, TESTE, "treino 2015-2022, teste 2023")
divisoes.append(linha)

# 70/15/15 aleatoria e estratificada, como sugerido
idx = np.arange(N)
i_tr, i_resto = train_test_split(idx, train_size=0.70, stratify=y, random_state=SEMENTE)
i_va, i_te = train_test_split(i_resto, test_size=0.50, stratify=y[i_resto], random_state=SEMENTE)
mascara = lambda i: np.isin(idx, i)
linha, _, _ = avaliar_divisao("70/15/15 aleatória", mascara(i_tr), mascara(i_va), mascara(i_te),
                              "sorteio estratificado, todos os anos misturados")
divisoes.append(linha)

# 70/15/15 temporal: os 70% mais antigos, os 15% seguintes e os 15% mais recentes
ordem = np.argsort(data, kind="stable")
pos = np.empty(N, dtype=int)
pos[ordem] = np.arange(N)
tr_d, va_d, te_d = pos < 0.70 * N, (pos >= 0.70 * N) & (pos < 0.85 * N), pos >= 0.85 * N
fmt = lambda m: f"{pd.Timestamp(data[m].min()):%m/%Y} a {pd.Timestamp(data[m].max()):%m/%Y}"
linha, _, _ = avaliar_divisao("70/15/15 temporal", tr_d, va_d, te_d,
                              f"treino {fmt(tr_d)}, validação {fmt(va_d)}, teste {fmt(te_d)}")
divisoes.append(linha)

linha, _, _ = avaliar_divisao("Tripla por ano (adotada)", TREINO, VAL, TESTE,
                              "treino 2015-2021, validação 2022, teste 2023")
divisoes.append(linha)

# a divisao aleatoria superestima o desempenho no futuro? treina com 70% de
# 2015-2022 sorteados e mede em 15% sorteados do mesmo periodo e em 2023
ate22 = np.where(ano <= 2022)[0]
a_tr, a_resto = train_test_split(ate22, train_size=0.70, stratify=y[ate22], random_state=SEMENTE)
a_hold, _ = train_test_split(a_resto, test_size=0.50, stratify=y[a_resto], random_state=SEMENTE)
Xa, _ = municipio(X0, y, mascara(a_tr))
ma = criar_modelo().fit(Xa.iloc[a_tr], y[a_tr])
R["otimismo_aleatoria"] = {"auc_sorteio_mesmo_periodo": auc(y[a_hold], ma.predict_proba(Xa.iloc[a_hold])[:, 1]),
                           "auc_2023": auc(yte, ma.predict_proba(Xa[TESTE])[:, 1])}
log(f"  sorteio 2015-2022 -> mesmo periodo {R['otimismo_aleatoria']['auc_sorteio_mesmo_periodo']:.4f} | "
    f"2023 {R['otimismo_aleatoria']['auc_2023']:.4f}")
R["divisoes"] = divisoes
R["abandono_por_ano"] = {int(a): float(y[ano == a].mean()) for a in np.unique(ano)}
R["pacientes_por_ano"] = {int(a): int((ano == a).sum()) for a in np.unique(ano)}


# ================================================================ 2. pre-processamento
log("\n2. pre-processamento")


def para_sklearn(Xd):
    """Categorias de texto viram object, com 'Ignorado' no lugar do vazio."""
    Xs = Xd.copy()
    for c in CAT:
        Xs[c] = Xs[c].astype(object).where(Xs[c].notna(), "Ignorado")
    return Xs


def preprocessador(padronizar=True):
    """Numericas: mediana no vazio + indicador de vazio + log do volume + padronizacao.
    Categoricas: one-hot (cada categoria vira uma coluna 0/1; raras < 0,1% agrupadas)."""
    log_vol = ColumnTransformer([("log", FunctionTransformer(np.log1p), ["VOL_MUN_RES"])],
                                remainder="passthrough", verbose_feature_names_out=False)
    passos = [log_vol, SimpleImputer(strategy="median", add_indicator=True)]
    if padronizar:
        passos.append(StandardScaler())
    return ColumnTransformer([
        ("num", make_pipeline(*passos), NUM),
        ("cat", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=0.001,
                              sparse_output=False, dtype=np.float32), CAT)])


XS = para_sklearn(X)
prep = preprocessador().fit(XS[TREINO])
M = prep.transform(XS).astype(np.float32)
Mt, Mv, Mte = M[TREINO], M[VAL], M[TESTE]
prep_sem = preprocessador(padronizar=False).fit(XS[TREINO])
M_sem = prep_sem.transform(XS).astype(np.float32)

qualidade = pd.DataFrame({
    "tipo": ["numérica" if c in NUM else "categórica (texto)" for c in X.columns],
    "vazio_%": (X.isna().mean() * 100).round(1).values,
    "categorias": [X[c].cat.categories.size if c in CAT else None for c in X.columns],
}, index=X.columns)
qualidade.index.name = "variavel"
qualidade.to_csv(SAIDA / "qualidade_base.csv", sep=";", encoding="utf-8-sig")
R["preprocessamento"] = {"variaveis": int(X.shape[1]), "numericas": len(NUM), "categoricas": len(CAT),
                         "colunas_apos_one_hot": int(M.shape[1]),
                         "pacientes_com_algum_vazio": float(X.isna().any(axis=1).mean())}
log(f"  {len(NUM)} numericas + {len(CAT)} categoricas -> {M.shape[1]} colunas numericas")

# XGBoost: categorias nativas x one-hot x padronizado
pp = {}
m = criar_modelo().fit(X[TREINO], yt)
pp["XGBoost, categorias nativas"] = auc(yv, m.predict_proba(X[VAL])[:, 1])
Xpad = X.copy()
for c in NUM:
    Xpad[c] = (Xpad[c] - Xpad[c][TREINO].mean()) / Xpad[c][TREINO].std()
m = criar_modelo().fit(Xpad[TREINO], yt)
pp["XGBoost, numéricas padronizadas"] = auc(yv, m.predict_proba(Xpad[VAL])[:, 1])
m = xgb.XGBClassifier(**{k: v for k, v in PARAMS.items() if k != "enable_categorical"}).fit(Mt, yt)
pp["XGBoost, one-hot + padronizado"] = auc(yv, m.predict_proba(Mv)[:, 1])

# SVM linear: com e sem padronizacao
with warnings.catch_warnings(record=True) as avisos:
    warnings.simplefilter("always", ConvergenceWarning)
    t = time.time()
    s = LinearSVC(C=0.1, dual=False, max_iter=2000).fit(Mt, yt)
    pp["SVM linear, padronizado"] = auc(yv, s.decision_function(Mv))
    tempo_pad = time.time() - t
    n_av_pad = sum(issubclass(a.category, ConvergenceWarning) for a in avisos)
with warnings.catch_warnings(record=True) as avisos:
    warnings.simplefilter("always", ConvergenceWarning)
    t = time.time()
    s = LinearSVC(C=0.1, dual=False, max_iter=2000).fit(M_sem[TREINO], yt)
    pp["SVM linear, sem padronizar"] = auc(yv, s.decision_function(M_sem[VAL]))
    tempo_sem = time.time() - t
    n_av_sem = sum(issubclass(a.category, ConvergenceWarning) for a in avisos)
R["efeito_preprocessamento"] = {"auc_validacao": pp, "svm_tempo_padronizado_s": tempo_pad,
                                "svm_tempo_sem_padronizar_s": tempo_sem,
                                "svm_avisos_convergencia_padronizado": n_av_pad,
                                "svm_avisos_convergencia_sem_padronizar": n_av_sem}
for k, v in pp.items():
    log(f"  {k:<40} AUC val {v:.4f}")


# ================================================================ 3. overfitting
log("\n3. curvas de overfitting")
cur = xgb.XGBClassifier(**{**PARAMS, "n_estimators": 100 if RAPIDO else 1000}, eval_metric="auc")
cur.fit(X[TREINO], yt, eval_set=[(X[TREINO], yt), (X[VAL], yv)], verbose=False)
hist = cur.evals_result()
R["curva_xgboost"] = {"treino": hist["validation_0"]["auc"], "validacao": hist["validation_1"]["auc"]}
curva_arvore = []
for prof in list(range(2, 21, 2)) + [25, 30, None]:
    a = DecisionTreeClassifier(max_depth=prof, random_state=SEMENTE).fit(Mt, yt)
    curva_arvore.append({"profundidade": prof if prof else "sem limite",
                         "auc_treino": auc(yt, a.predict_proba(Mt)[:, 1]),
                         "auc_validacao": auc(yv, a.predict_proba(Mv)[:, 1])})
R["curva_arvore"] = curva_arvore
log("  feito")


# ================================================================ 4. ajuste de hiperparametros
log("\n4. ajuste de hiperparametros na validacao (2022)")
busca = []           # cada configuracao testada, de cada modelo


def registrar(modelo, metodo, params, auc_tr, auc_va, segundos, extra=None):
    busca.append({"modelo": modelo, "busca": metodo, "params": json.dumps(params, default=str),
                  "auc_treino": auc_tr, "auc_validacao": auc_va, "diferenca": auc_tr - auc_va,
                  "segundos": segundos, **(extra or {})})


def xgb_config(p):
    return xgb.XGBClassifier(n_estimators=300 if RAPIDO else 3000, early_stopping_rounds=50, eval_metric="auc",
                             enable_categorical=True, tree_method="hist", n_jobs=-1,
                             random_state=1, **p)


def testar_xgb(p, metodo):
    t = time.time()
    m = xgb_config(p).fit(X[TREINO], yt, eval_set=[(X[VAL], yv)], verbose=False)
    registrar("XGBoost", metodo, p, auc(yt, m.predict_proba(X[TREINO])[:, 1]),
              auc(yv, m.predict_proba(X[VAL])[:, 1]), time.time() - t, {"arvores": m.best_iteration + 1})


grade_xgb = {"max_depth": [4, 6, 8], "learning_rate": [0.05, 0.1], "min_child_weight": [1, 20]}
if RAPIDO:
    grade_xgb = {"max_depth": [4], "learning_rate": [0.1], "min_child_weight": [1, 20]}
for p in ParameterGrid(grade_xgb):
    testar_xgb(p, "grid search")
espaco_xgb = {"max_depth": randint(3, 11), "learning_rate": loguniform(0.02, 0.3),
              "min_child_weight": loguniform(1, 100), "subsample": uniform(0.6, 0.4),
              "colsample_bytree": uniform(0.5, 0.5), "reg_lambda": loguniform(0.1, 20),
              "gamma": uniform(0, 2)}
for p in ParameterSampler(espaco_xgb, n_iter=2 if RAPIDO else 25, random_state=SEMENTE):
    testar_xgb({k: (round(float(v), 4) if isinstance(v, float) else int(v)) for k, v in p.items()},
               "random search")
log(f"  XGBoost: {sum(b['modelo'] == 'XGBoost' for b in busca)} configuracoes")


def testar_sk(nome, modelo, metodo, params, Mtr=Mt, ytr=yt, Mva=Mv, yva=yv, score="proba"):
    t = time.time()
    m = modelo.set_params(**params).fit(Mtr, ytr)
    f = (lambda A: m.predict_proba(A)[:, 1]) if score == "proba" else m.decision_function
    registrar(nome, metodo, params, auc(ytr, f(Mtr)), auc(yva, f(Mva)), time.time() - t)
    return m


grade_arvore = {"max_depth": [4, 6, 8, 10, 12, 14], "min_samples_leaf": [1, 50, 200, 1000]}
if RAPIDO:
    grade_arvore = {"max_depth": [6, 10], "min_samples_leaf": [50]}
for p in ParameterGrid(grade_arvore):
    testar_sk("Árvore de decisão", DecisionTreeClassifier(random_state=SEMENTE), "grid search", p)
for p in ParameterSampler({"max_depth": [12, 16, 20, 25, None], "min_samples_leaf": [5, 20, 50, 100],
                           "max_features": ["sqrt", 0.3]}, n_iter=1 if RAPIDO else 6, random_state=SEMENTE):
    testar_sk("Random forest", RandomForestClassifier(n_estimators=20 if RAPIDO else 150, n_jobs=-1, random_state=SEMENTE),
              "random search", p)
for p in ParameterGrid({"C": [0.01, 0.1, 1, 10]}):
    testar_sk("Regressão logística", LogisticRegression(max_iter=1000), "grid search", p)
with warnings.catch_warnings():
    warnings.simplefilter("ignore", ConvergenceWarning)
    for p in ParameterGrid({"C": [0.001, 0.01, 0.1, 1]}):
        testar_sk("SVM linear", LinearSVC(dual=False, max_iter=2000), "grid search", p, score="dec")
# SVM com kernel RBF exato: o custo cresce com o quadrado dos dados (20 mil
# pacientes: 21 s de treino e 79 s para prever a validacao). Treina com uma
# amostra e, na busca, mede numa amostra de 20 mil pacientes da validacao.
rng = np.random.default_rng(SEMENTE)
amostra = rng.choice(len(yt), N_SVM_RBF, replace=False)    # posicoes dentro do treino
amostra_val = rng.choice(len(yv), 2_000 if RAPIDO else 20_000, replace=False)
for p in ParameterGrid({"C": [0.3, 1, 3], "gamma": ["scale", 0.003]}):
    testar_sk("SVM RBF", SVC(kernel="rbf", cache_size=2000), "grid search", p,
              Mtr=Mt[amostra], ytr=yt[amostra], Mva=Mv[amostra_val], yva=yv[amostra_val], score="dec")
# SVM RBF aproximado (Nystrom): aproxima o kernel com 1.000 componentes e
# treina um SVM linear sobre elas, o que permite usar todos os pacientes
ny = Nystroem(kernel="rbf", n_components=100 if RAPIDO else 1000, random_state=SEMENTE).fit(Mt[amostra])
Nt, Nv, Nte = (ny.transform(A).astype(np.float32) for A in (Mt, Mv, Mte))
with warnings.catch_warnings():
    warnings.simplefilter("ignore", ConvergenceWarning)
    for p in ParameterGrid({"C": [0.01, 0.1, 1]}):
        testar_sk("SVM RBF aproximado (Nyström)", LinearSVC(dual=False, max_iter=2000), "grid search", p,
                  Mtr=Nt, Mva=Nv, score="dec")

busca = pd.DataFrame(busca)
busca.to_csv(SAIDA / "busca_hiperparametros.csv", sep=";", index=False, encoding="utf-8-sig")
melhores = busca.loc[busca.groupby("modelo")["auc_validacao"].idxmax()].set_index("modelo")
R["melhores_configuracoes"] = melhores.reset_index().to_dict(orient="records")
for nome, r in melhores.iterrows():
    log(f"  {nome:<22} melhor AUC val {r.auc_validacao:.4f} (treino {r.auc_treino:.4f}) {r.params}")


# ================================================================ 5. comparacao no teste
# Cada modelo, com a melhor configuracao da validacao, e retreinado com treino
# + validacao (2015-2022), como o modelo final da API, e avaliado uma unica vez
# no teste (2023). Assim cada modelo tem uma so AUC de teste, e os dois XGBoost
# sao exatamente o modelo anterior e o atual da API.
log("\n5. comparacao final: modelos retreinados com 2015-2022 e avaliados em 2023")
FINAL = ano <= 2022
yf = y[FINAL]
X22, _ = municipio(X0, y, FINAL)
XS22 = para_sklearn(X22)
prep22 = preprocessador().fit(XS22[FINAL])
Mf, Mte2 = (prep22.transform(XS22[m]).astype(np.float32) for m in (FINAL, TESTE))
del M, M_sem, Mt, Mv, Mte, Nt, Nv, Nte      # libera memoria para o SVM aproximado
amostra_f = np.random.default_rng(SEMENTE).choice(len(yf), N_SVM_RBF, replace=False)
final = {}           # nome -> (escores no teste, se sao probabilidades, segundos de treino)


def p_(nome):
    return json.loads(melhores.loc[nome, "params"])


def guardar(nome, escores, probabilidade, inicio):
    final[nome] = (escores, probabilidade, time.time() - inicio)
    log(f"  {nome:<30} {time.time() - inicio:5.0f}s")


def nystroem_float32(ny, A, bloco=50_000):
    """Transforma em blocos, direto em float32, para nao alocar a matriz inteira em float64."""
    saida = np.empty((len(A), ny.components_.shape[0]), dtype=np.float32)
    for i in range(0, len(A), bloco):
        saida[i:i + bloco] = ny.transform(A[i:i + bloco])
    return saida


t = time.time()
m = criar_modelo().fit(X22[FINAL], yf)
guardar("XGBoost anterior", m.predict_proba(X22[TESTE])[:, 1], True, t)
t = time.time()
ARVORES_XGB = int(melhores.loc["XGBoost", "arvores"])
m = xgb.XGBClassifier(n_estimators=ARVORES_XGB, enable_categorical=True, tree_method="hist", n_jobs=-1,
                      random_state=1, **p_("XGBoost")).fit(X22[FINAL], yf)
guardar("XGBoost ajustado", m.predict_proba(X22[TESTE])[:, 1], True, t)
for nome, modelo in [("Regressão logística", LogisticRegression(max_iter=1000)),
                     ("Árvore de decisão", DecisionTreeClassifier(random_state=SEMENTE)),
                     ("Random forest", RandomForestClassifier(n_estimators=30 if RAPIDO else 300, n_jobs=-1,
                                                              random_state=SEMENTE))]:
    t = time.time()
    m = modelo.set_params(**p_(nome)).fit(Mf, yf)
    guardar(nome, m.predict_proba(Mte2)[:, 1], True, t)
with warnings.catch_warnings():
    warnings.simplefilter("ignore", ConvergenceWarning)
    t = time.time()
    m = LinearSVC(dual=False, max_iter=2000, **p_("SVM linear")).fit(Mf, yf)
    guardar("SVM linear", m.decision_function(Mte2), False, t)
    t = time.time()
    ny = Nystroem(kernel="rbf", n_components=100 if RAPIDO else 1000, random_state=SEMENTE).fit(Mf[amostra_f])
    Nf = nystroem_float32(ny, Mf)
    m = LinearSVC(dual=False, max_iter=2000, **p_("SVM RBF aproximado (Nyström)")).fit(Nf, yf)
    guardar("SVM RBF aproximado (Nyström)", m.decision_function(nystroem_float32(ny, Mte2)), False, t)
    del Nf
t = time.time()
m = SVC(kernel="rbf", cache_size=2000, **p_("SVM RBF")).fit(Mf[amostra_f], yf[amostra_f])
guardar(f"SVM RBF ({N_SVM_RBF // 1000} mil pacientes)", m.decision_function(Mte2), False, t)
R["svm_rbf_vetores_suporte"] = int(m.n_support_.sum())
R["arvores_xgb_ajustado"] = ARVORES_XGB

# AUC de treino e de validacao da etapa de escolha (treino 2015-2021, validacao 2022)
escolha = {nome: (melhores.loc[nome, "auc_treino"], melhores.loc[nome, "auc_validacao"]) for nome in melhores.index}
i = min(PARAMS["n_estimators"], len(R["curva_xgboost"]["treino"])) - 1      # 200 arvores
escolha["XGBoost anterior"] = (R["curva_xgboost"]["treino"][i], R["curva_xgboost"]["validacao"][i])
escolha["XGBoost ajustado"] = escolha.pop("XGBoost")
escolha[f"SVM RBF ({N_SVM_RBF // 1000} mil pacientes)"] = escolha.pop("SVM RBF")

comparacao = []
for nome, (esc, prob, seg) in final.items():
    # mesma capacidade para todos: exatamente 30% dos pacientes do teste
    linha = {"modelo": nome, "segundos": seg, "auc_treino_escolha": float(escolha[nome][0]),
             "auc_validacao_escolha": float(escolha[nome][1])}
    linha.update(metricas(yte, esc, float(np.quantile(esc, 1 - CAPACIDADE)), probabilidade=prob))
    if prob:   # corte padrao de 0,5 so faz sentido para quem da probabilidade
        linha.update({f"{k}_50": v for k, v in metricas(yte, esc, 0.5).items()
                      if k not in ("auc", "ks", "auc_pr", "brier")})
    comparacao.append(linha)
    log(f"  {nome:<30} AUC {linha['auc']:.4f} | recall {linha['recall']:.3f} | precisao {linha['precisao']:.3f} "
        f"| acuracia {linha['acuracia']:.3f}")

# intervalos de confianca por bootstrap (mesmas reamostras para todos: diferencas pareadas)
rng = np.random.default_rng(SEMENTE)
reamostras = [rng.integers(0, len(yte), len(yte)) for _ in range(BOOTSTRAP)]
ref = final["XGBoost ajustado"][0]
for linha in comparacao:
    esc = final[linha["modelo"]][0]
    aucs, recalls, difs = [], [], []
    for r in reamostras:
        yy = yte[r]
        a = roc_auc_score(yy, esc[r])
        aucs.append(a)
        difs.append(roc_auc_score(yy, ref[r]) - a)
        recalls.append(((esc[r] >= linha["corte"]) & (yy == 1)).sum() / (yy == 1).sum())
    linha["auc_ic95"] = [float(np.percentile(aucs, 2.5)), float(np.percentile(aucs, 97.5))]
    linha["recall_ic95"] = [float(np.percentile(recalls, 2.5)), float(np.percentile(recalls, 97.5))]
    linha["dif_auc_vs_xgb_ajustado_ic95"] = [float(np.percentile(difs, 2.5)), float(np.percentile(difs, 97.5))]
comp = pd.DataFrame(comparacao)
comp.drop(columns=[c for c in comp.columns if c.endswith("ic95")]).to_csv(
    SAIDA / "comparacao_modelos.csv", sep=";", index=False, encoding="utf-8-sig")
R["comparacao"] = comparacao
R["abandonos_teste"] = int(yte.sum())

(SAIDA / "resultados.json").write_text(json.dumps(R, ensure_ascii=False, indent=1, default=float),
                                       encoding="utf-8")


# ================================================================ figuras
np.savez_compressed(SAIDA / "predicoes_teste.npz", y_teste=yte, nomes=np.array(list(final)),
                    escores=np.array([final[n][0] for n in final]))
desenhar(SAIDA)
log(f"Salvo em {SAIDA}")
