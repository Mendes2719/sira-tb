"""
Sorteio ou divisao por ano? E a variavel ANO: ajuda ou atrapalha?

Entrada: dados/processados/TuberculoseDadosModelo.csv e modelo/ (modelo da API)
Saidas:  resultados/divisao_e_ano/  resultados.json, tabelas .csv e figuras .png

O sistema sempre preve pacientes de anos posteriores aos do treino. Por isso
cada teste treina com um periodo e mede no ano (ou anos) seguinte.

  1. O modelo projeta aumento do abandono a cada ano? O modelo da API preve
     os pacientes de 2023 trocando so o ANO, de 2015 a 2030, e as regras do
     ANO dentro das arvores sao listadas, com o peso do ANO em cada ano.
  2. Origem movel: para cada ano de corte T (2015 a 2022), treina com
     2015..T, com e sem ANO, e mede em T+1 e T+2. Mede tambem a versao sem
     ANO recalibrada no ultimo ano do treino.
  3. Qual divisao estima melhor o ano seguinte? So com os dados ate T:
       sorteio  treina com 85% sorteados de 2015..T e mede nos outros 15%
       por ano  treina com 2015..T-1 e mede em T
     e as duas estimativas sao comparadas com o que o modelo treinado com
     2015..T consegue de fato em T+1.
  4. Processo todo sorteado e sem ANO: sorteio 70/15/15 de 2015-2022, busca
     de hiperparametros com as mesmas 37 configuracoes da comparacao de
     modelos e faixas definidas no sorteio. O modelo escolhido e comparado
     com o atual em 2023, ano que nenhum dos dois processos viu.

Nos testes 2 e 3 os hiperparametros sao os do modelo da API em todos os
cenarios, para que a unica diferenca seja a divisao ou a variavel ANO.
"""

import json
import os
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xgboost as xgb
from scipy.optimize import brentq
from scipy.special import expit, logit
from scipy.stats import loguniform, randint, spearmanr, uniform
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import ParameterGrid, ParameterSampler, train_test_split

from base_modelo import PARAMS_FINAIS, carregar, municipio
from figuras_comparacao import salvar

RAIZ = Path(__file__).resolve().parent.parent
ENTRADA = RAIZ / "dados" / "processados" / "TuberculoseDadosModelo.csv"
RAPIDO = os.environ.get("RAPIDO") == "1"   # teste do script em minutos
SAIDA = RAIZ / "resultados" / "divisao_e_ano" / ("teste_rapido" if RAPIDO else "")
META = json.loads((RAIZ / "modelo" / "metadados.json").read_text(encoding="utf-8"))
ARVORES = 60 if RAPIDO else META["params"]["n_estimators"]     # 1.156, as do modelo da API
CORTES = list(range(2015, 2023))
CAPACIDADE = 0.30          # perto da cobertura de TDO no pais (33,3% em 2024): o sistema prioriza 30%
SEMENTE = 0
CORES = {"com ANO": "#4C78A8", "sem ANO": "#E45756", "sem ANO recalibrado": "#F58518"}

SAIDA.mkdir(parents=True, exist_ok=True)
R = {}


def log(msg):
    print(msg, flush=True)


def medir(y, p):
    """Ranking (AUC; recall e precisao priorizando 30%) e calibracao: nivel
    (media prevista menos a real) e inclinacao (1 = ideal)."""
    k = int(round(CAPACIDADE * len(y)))
    vp = int(y[np.argsort(-p, kind="stable")[:k]].sum())
    inclinacao = LogisticRegression(C=1e9).fit(logit(p).reshape(-1, 1), y).coef_[0, 0]
    return {"pacientes": int(len(y)), "auc": roc_auc_score(y, p), "recall": vp / int(y.sum()),
            "precisao": vp / k, "brier": brier_score_loss(y, p), "abandono_real": float(y.mean()),
            "prob_media": float(p.mean()), "erro_nivel": float(p.mean() - y.mean()),
            "inclinacao": float(inclinacao)}


def mascara(indices):
    m = np.zeros(N, dtype=bool)
    m[indices] = True
    return m


def treinar(Xd, linhas, colunas, n=ARVORES, params=PARAMS_FINAIS):
    return xgb.XGBClassifier(n_estimators=n, **params).fit(Xd.loc[linhas, colunas], y[linhas])


def prever(m, Xd, linhas, colunas):
    return m.predict_proba(Xd.loc[linhas, colunas])[:, 1]


def deslocamento(p, y_real):
    """Quanto somar ao logito para a media prevista igualar a taxa real."""
    return brentq(lambda d: expit(logit(p) + d).mean() - y_real.mean(), -5, 5)


log("carregando a base")
X0, y, ano, _ = carregar(ENTRADA)
N = len(y)
R["abandono_por_ano"] = {int(a): float(y[ano == a].mean()) for a in np.unique(ano)}
R["arvores"] = ARVORES


# ================================================================ 1. o ANO e projetado?
log("\n1. modelo da API com o ANO trocado (pacientes de 2023)")
Xf, _ = municipio(X0, y, ano <= 2022)            # igual ao treino do modelo da API
COM = META["variaveis"]
SEM = [c for c in COM if c != "ANO"]
api = xgb.Booster()
api.load_model(RAIZ / "modelo" / "modelo.json")
X23 = Xf.loc[ano == 2023, COM]
y23 = y[ano == 2023]
corte_alto = META["faixas"][1][1]
projecao = []
for a in range(2015, 2031):
    p = api.predict(xgb.DMatrix(X23.assign(ANO=a), enable_categorical=True))
    projecao.append({"ano": a, "prob_media": float(p.mean()), "priorizados": float((p >= corte_alto).mean())})
    log(f"  ANO={a}  probabilidade media {p.mean():.2%}  nas faixas Alto e Muito alto {(p >= corte_alto).mean():.1%}")
p_api = api.predict(xgb.DMatrix(X23, enable_categorical=True))
R["projecao_ano"] = projecao

# por que para em 2022: todas as regras do ANO nas arvores sao "ANO < corte",
# e o maior corte e o ultimo ano do treino
regras = api.trees_to_dataframe()
regras = regras[regras.Feature == "ANO"]
R["regras_ano"] = {"arvores": int(api.num_boosted_rounds()), "arvores_com_ano": int(regras.Tree.nunique()),
                   "regras": int(len(regras)),
                   "cortes": {str(int(k)): int(v) for k, v in regras.Split.value_counts().sort_index().items()}}
log(f"  regras com ANO: {len(regras)} em {regras.Tree.nunique()} arvores; cortes {R['regras_ano']['cortes']}")

# o peso do ANO (SHAP, em log-odds) nao cresce depois de 2022
i_ano = COM.index("ANO")
R["peso_ano"] = {}
for a in (2015, 2019, 2022, 2023, 2026, 2030):
    c = api.predict(xgb.DMatrix(X23.assign(ANO=a), enable_categorical=True), pred_contribs=True)[:, i_ano]
    R["peso_ano"][str(a)] = float(c.mean())
log(f"  peso medio do ANO: {R['peso_ano']}")

# mesmo efeito de ano, perfis diferentes: pacientes de 2022 (do treino) e de 2023
p22 = api.predict(xgb.DMatrix(Xf.loc[ano == 2022, COM], enable_categorical=True))
R["media_prevista_2022"] = {"prob_media": float(p22.mean()), "abandono_real": float(y[ano == 2022].mean())}
R["modelo_api_2023"] = medir(y23, p_api)
log(f"  conferencia: AUC do modelo da API em 2023 {R['modelo_api_2023']['auc']:.4f}")


# ================================================================ 2. origem movel
log("\n2. origem movel: treina com 2015..T, mede em T+1 e T+2")
origem = []
modelos_final = {}
for T in CORTES:
    treino = ano <= T
    Xd, _ = municipio(X0, y, treino)
    for nome, colunas in (("com ANO", COM), ("sem ANO", SEM)):
        t = time.time()
        m = treinar(Xd, treino, colunas)
        variantes = {nome: 0.0}
        if nome == "sem ANO":
            # recalibrado: o nivel passa a ser o do ultimo ano do treino
            ultimo = ano == T
            variantes["sem ANO recalibrado"] = deslocamento(prever(m, Xd, ultimo, colunas), y[ultimo])
        for h in (1, 2):
            alvo = ano == T + h
            if not alvo.any():
                continue
            p = prever(m, Xd, alvo, colunas)
            for v, d in variantes.items():
                origem.append({"corte": T, "variante": v, "horizonte": h, "ano_teste": T + h,
                               **medir(y[alvo], expit(logit(p) + d) if d else p)})
        if T == 2022:
            modelos_final[nome] = (m, Xd)
        r1 = [o for o in origem if o["corte"] == T and o["variante"] == nome and o["horizonte"] == 1][0]
        log(f"  treino 2015-{T} {nome}: {T + 1} AUC {r1['auc']:.4f} nivel {r1['erro_nivel'] * 100:+.1f} p.p."
            f"  ({time.time() - t:.0f} s)")
R["origem_movel"] = origem


# ================================================================ 3. estimativas
log("\n3. o que cada divisao estima para o ano seguinte")
estimativas = []
for T in CORTES[1:]:
    linhas = np.where(ano <= T)[0]
    i_tr, i_te = train_test_split(linhas, test_size=0.15, stratify=y[linhas], random_state=SEMENTE)
    tr, te = mascara(i_tr), mascara(i_te)
    Xd, _ = municipio(X0, y, tr)
    for nome, colunas in (("com ANO", COM), ("sem ANO", SEM)):
        m = treinar(Xd, tr, colunas)
        real = [o for o in origem if o["corte"] == T and o["variante"] == nome and o["horizonte"] == 1][0]
        por_ano = [o for o in origem if o["corte"] == T - 1 and o["variante"] == nome and o["horizonte"] == 1][0]
        estimativas.append({"ano_seguinte": T + 1, "variante": nome,
                            "sorteio": medir(y[te], prever(m, Xd, te, colunas)),
                            "sorteio_mesmo_modelo_no_ano_seguinte": medir(y[ano == T + 1],
                                                                          prever(m, Xd, ano == T + 1, colunas)),
                            "por_ano": por_ano, "real": real})
        e = estimativas[-1]
        log(f"  dados ate {T}, {nome}: sorteio {e['sorteio']['auc']:.4f} | por ano {por_ano['auc']:.4f} | "
            f"real em {T + 1} {real['auc']:.4f}")
R["estimativas"] = estimativas


# ================================================================ 4. processo todo sorteado
log("\n4. processo todo sorteado e sem ANO (sorteio 70/15/15 de 2015-2022)")
linhas = np.where(ano <= 2022)[0]
i_tr, i_resto = train_test_split(linhas, train_size=0.70, stratify=y[linhas], random_state=SEMENTE)
i_va, i_te = train_test_split(i_resto, test_size=0.50, stratify=y[i_resto], random_state=SEMENTE)
tr, va, te = mascara(i_tr), mascara(i_va), mascara(i_te)
Xs, _ = municipio(X0, y, tr)

# as mesmas configuracoes da busca em comparar_modelos.py (mesma grade e mesma semente)
grade = {"max_depth": [4, 6, 8], "learning_rate": [0.05, 0.1], "min_child_weight": [1, 20]}
espaco = {"max_depth": randint(3, 11), "learning_rate": loguniform(0.02, 0.3),
          "min_child_weight": loguniform(1, 100), "subsample": uniform(0.6, 0.4),
          "colsample_bytree": uniform(0.5, 0.5), "reg_lambda": loguniform(0.1, 20), "gamma": uniform(0, 2)}
configs = [("grid search", p) for p in ParameterGrid(grade)]
configs += [("random search", {k: (round(float(v), 4) if isinstance(v, float) else int(v)) for k, v in p.items()})
            for p in ParameterSampler(espaco, n_iter=25, random_state=SEMENTE)]
if RAPIDO:
    configs = configs[:2]
base = dict(enable_categorical=True, tree_method="hist", n_jobs=-1, random_state=1)
busca = []
for metodo, p in configs:
    t = time.time()
    m = xgb.XGBClassifier(n_estimators=300 if RAPIDO else 3000, early_stopping_rounds=50, eval_metric="auc",
                          **base, **p).fit(Xs.loc[tr, SEM], y[tr], eval_set=[(Xs.loc[va, SEM], y[va])], verbose=False)
    busca.append({"busca": metodo, "params": json.dumps(p), "arvores": m.best_iteration + 1,
                  "auc_validacao_sorteio": roc_auc_score(y[va], prever(m, Xs, va, SEM)), "segundos": time.time() - t})
    log(f"  {metodo} {p}: validacao sorteada {busca[-1]['auc_validacao_sorteio']:.4f} "
        f"({busca[-1]['arvores']} arvores, {busca[-1]['segundos']:.0f} s)")
busca = pd.DataFrame(busca)

# a mesma busca, validada em 2022 com ANO (comparar_modelos.py): as duas
# validacoes escolheriam as mesmas configuracoes?
anterior = pd.read_csv(RAIZ / "resultados" / "comparacao_modelos" / "busca_hiperparametros.csv", sep=";")
anterior = anterior[anterior.modelo == "XGBoost"][["params", "auc_validacao"]]
anterior["params"] = anterior["params"].map(lambda s: json.dumps(json.loads(s)))
busca = busca.merge(anterior.rename(columns={"auc_validacao": "auc_validacao_2022"}), on="params", how="left")
busca.to_csv(SAIDA / "busca_sorteio.csv", sep=";", index=False, encoding="utf-8-sig")

if not RAPIDO:
    assert busca.auc_validacao_2022.notna().all(), "configuracoes diferentes das de comparar_modelos.py"
melhor = busca.loc[busca.auc_validacao_sorteio.idxmax()]
params = {**base, **json.loads(melhor.params)}
m_sel = treinar(Xs, tr, SEM, n=int(melhor.arvores), params=params)
estimativa = medir(y[te], prever(m_sel, Xs, te, SEM))

# modelo final do processo sorteado: todos os pacientes de 2015-2022, como o da API
Xt, _ = municipio(X0, y, ano <= 2022)
m_fin = treinar(Xt, ano <= 2022, SEM, n=int(melhor.arvores), params=params)
p_va = prever(m_fin, Xt, va, SEM)
corte = float(np.quantile(p_va, 1 - CAPACIDADE))   # faixas Alto + Muito alto = 30% do sorteio
p_fin = prever(m_fin, Xt, ano == 2023, SEM)
prior = p_fin >= corte
ordem = [b for b in busca.sort_values("auc_validacao_sorteio", ascending=False).params]
ordem22 = [b for b in busca.sort_values("auc_validacao_2022", ascending=False).params]
R["processo_sorteado"] = {
    "melhor_config": json.loads(melhor.params), "busca": melhor.busca, "arvores": int(melhor.arvores),
    "auc_validacao_sorteio": float(melhor.auc_validacao_sorteio),
    "estimativa_no_teste_sorteado": estimativa,
    "real_2023": medir(y23, p_fin),
    "faixas": {"corte_alto": corte, "priorizados_2023": float(prior.mean()),
               "recall_2023": float(y23[prior].sum() / y23.sum()), "precisao_2023": float(y23[prior].mean())},
    # posicao de cada escolha no ranking da outra validacao (1 = melhor das 37)
    "posicao_da_escolhida_na_validacao_2022": ordem22.index(melhor.params) + 1,
    "posicao_da_escolhida_em_2022_no_sorteio": ordem.index(ordem22[0]) + 1,
    "correlacao_entre_validacoes": float(spearmanr(busca.auc_validacao_sorteio, busca.auc_validacao_2022,
                                                    nan_policy="omit").statistic),
}
R["processo_por_ano"] = {"auc_validacao_2022": META["verificacao_overfitting"]["auc_validacao"],
                         "real_2023": R["modelo_api_2023"],
                         "faixas": {"corte_alto": corte_alto, "priorizados_2023": META["metricas"]["priorizados"],
                                    "recall_2023": META["metricas"]["recall"],
                                    "precisao_2023": META["metricas"]["precisao"]}}
ps = R["processo_sorteado"]
log(f"  escolhida: {ps['melhor_config']} ({ps['arvores']} arvores)")
log(f"  sorteio estima AUC {estimativa['auc']:.4f}; em 2023 consegue {ps['real_2023']['auc']:.4f} "
    f"(modelo atual {R['modelo_api_2023']['auc']:.4f})")
log(f"  faixas do sorteio pegam {ps['faixas']['priorizados_2023']:.1%} dos pacientes de 2023 "
    f"(atual {META['metricas']['priorizados']:.1%})")


# ================================================================ tabelas e figuras
pd.DataFrame(origem).to_csv(SAIDA / "origem_movel.csv", sep=";", index=False, encoding="utf-8-sig")
pd.DataFrame([{"ano_seguinte": e["ano_seguinte"], "variante": e["variante"],
               **{f"{fonte}_{k}": e[fonte][k] for fonte in ("sorteio", "por_ano", "real")
                  for k in ("auc", "recall", "prob_media", "abandono_real", "erro_nivel")}}
              for e in estimativas]).to_csv(SAIDA / "estimativas.csv", sep=";", index=False, encoding="utf-8-sig")
(SAIDA / "resultados.json").write_text(json.dumps(R, ensure_ascii=False, indent=1, default=float), encoding="utf-8")

plt.rcParams.update({"font.size": 9})
ab = R["abandono_por_ano"]

# 1. o que o modelo da API preve para os mesmos pacientes, trocando so o ANO
fig, ax = plt.subplots(figsize=(8, 3.8))
anos_p = [r["ano"] for r in projecao]
ax.plot(anos_p, [r["prob_media"] * 100 for r in projecao], "o-", color=CORES["com ANO"], ms=4,
        label="Prevista pelo modelo para os pacientes de 2023, com o ANO trocado")
ax.plot(list(ab), [v * 100 for v in ab.values()], "s", color="#7F7F7F", ms=5, label="Abandono real de cada ano")
ax.axvline(2022.5, color="gray", ls="--", lw=1)
ax.text(2022.7, 14.5, "depois do último\nano do treino", fontsize=7, color="gray")
ax.set_ylabel("Abandono (%)")
ax.set_ylim(12, 25)
ax.set_xticks(anos_p, [str(a) for a in anos_p], fontsize=7)
ax.set_title("O modelo não projeta aumento: depois de 2022 a previsão fica parada")
ax.legend(fontsize=7, loc="upper left")
fig.tight_layout()
salvar(fig, SAIDA, "projecao_ano.png")

# 2. origem movel: AUC e erro de nivel no ano seguinte ao treino
o = pd.DataFrame(origem)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.8))
for v in ("com ANO", "sem ANO"):
    d = o[(o.variante == v) & (o.horizonte == 1)]
    a1.plot(d.ano_teste, d.auc, "o-", color=CORES[v], label=v, ms=4)
for v in ("com ANO", "sem ANO", "sem ANO recalibrado"):
    d = o[(o.variante == v) & (o.horizonte == 1)]
    a2.plot(d.ano_teste, d.erro_nivel * 100, "o-", color=CORES[v], label=v, ms=4)
a2.axhline(0, color="gray", lw=1)
a1.set_title("AUC no ano seguinte ao treino")
a2.set_title("Média prevista menos abandono real (p.p.)")
for a in (a1, a2):
    a.set_xlabel("Ano medido (treino de 2015 até o ano anterior)")
    a.legend(fontsize=7)
    a.grid(alpha=0.3)
fig.tight_layout()
salvar(fig, SAIDA, "origem_movel.png")

# 3. o que cada divisao estima contra o que acontece no ano seguinte (com ANO)
e = [x for x in estimativas if x["variante"] == "com ANO"]
anos_e = [x["ano_seguinte"] for x in e]
fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.8))
for chave, a, escala in (("auc", a1, 1), ("erro_nivel", a2, 100)):
    a.plot(anos_e, [x["sorteio"][chave] * escala for x in e], "o--", color="#E45756", label="estimativa do sorteio")
    a.plot(anos_e, [x["por_ano"][chave] * escala for x in e], "o--", color="#4C78A8", label="estimativa por ano")
    a.plot(anos_e, [x["real"][chave] * escala for x in e], "s-", color="black", label="o que aconteceu")
    a.set_xlabel("Ano seguinte aos dados usados")
    a.grid(alpha=0.3)
    a.legend(fontsize=7)
a1.set_title("AUC")
a2.set_title("Média prevista menos abandono real (p.p.)")
a2.axhline(0, color="gray", lw=1)
fig.tight_layout()
salvar(fig, SAIDA, "estimativas.png")
log(f"\nsalvo em {SAIDA}")
