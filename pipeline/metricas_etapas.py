"""
Metricas do modelo em cada etapa: treino, validacao e teste.

Entrada: dados/processados/TuberculoseDadosModelo.csv e modelo/ (o modelo da API)
Saidas:  resultados/metricas_etapas/  metricas.json, metricas.csv,
         matrizes_confusao.png, curvas_roc.png e metricas_etapas.png

As etapas sao as de treinar_modelo.py:
  treino      modelo de selecao, treinado com 2015-2021, medido em 2015-2021
  validacao   o mesmo modelo, medido em 2022 (onde as escolhas foram feitas)
  teste       modelo final da API, treinado com 2015-2022, medido em 2023

A matriz de confusao precisa de um corte. O sistema prioriza as faixas Alto
e Muito alto, cujo corte e o percentil 70 do risco previsto na validacao
(30% dos pacientes, perto da cobertura do TDO). No teste, o corte e o salvo no
metadados.json; no treino e na validacao, o equivalente do modelo de
selecao. As metricas com o corte de 0,5 vao junto, como referencia.
"""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.metrics import roc_auc_score, roc_curve

from base_modelo import PARAMS_FINAIS, carregar, municipio
from figuras_comparacao import br, salvar

RAIZ = Path(__file__).resolve().parent.parent
ENTRADA = RAIZ / "dados" / "processados" / "TuberculoseDadosModelo.csv"
SAIDA = RAIZ / "resultados" / "metricas_etapas"
META = json.loads((RAIZ / "modelo" / "metadados.json").read_text(encoding="utf-8"))
ETAPAS = {"treino": "Treino (2015 a 2021)", "validacao": "Validação (2022)", "teste": "Teste (2023)"}
CORES = {"treino": "#4C78A8", "validacao": "#F58518", "teste": "#54A24B"}
VIRGULA = FuncFormatter(lambda v, _: f"{v:.1f}".replace(".", ","))

SAIDA.mkdir(parents=True, exist_ok=True)


def metricas(y, p, corte):
    pred = p >= corte
    vp, fp = int((pred & (y == 1)).sum()), int((pred & (y == 0)).sum())
    fn, vn = int((~pred & (y == 1)).sum()), int((~pred & (y == 0)).sum())
    precisao = vp / (vp + fp) if vp + fp else 0.0
    recall = vp / (vp + fn)
    return {"pacientes": int(len(y)), "abandono_real": float(y.mean()), "corte": float(corte),
            "priorizados": float(pred.mean()), "acuracia": (vp + vn) / len(y), "precisao": precisao,
            "recall": recall, "f1": 2 * precisao * recall / (precisao + recall) if precisao + recall else 0.0,
            "especificidade": vn / (vn + fp), "auc": roc_auc_score(y, p),
            "vp": vp, "fp": fp, "fn": fn, "vn": vn}


X0, y, ano, _ = carregar(ENTRADA)
treino, val, teste, final = ano <= 2021, ano == 2022, ano == 2023, ano <= 2022
COLS = META["variaveis"]

# modelo de selecao: o de treinar_modelo.py. Treinar direto com o numero de
# arvores que a parada antecipada escolheu da as mesmas arvores.
Xs, _ = municipio(X0, y, treino)
selecao = xgb.XGBClassifier(n_estimators=META["params"]["n_estimators"], **PARAMS_FINAIS)
selecao.fit(Xs.loc[treino, COLS], y[treino])
p_treino = selecao.predict_proba(Xs.loc[treino, COLS])[:, 1]
p_val = selecao.predict_proba(Xs.loc[val, COLS])[:, 1]
auc_val = roc_auc_score(y[val], p_val)
assert abs(auc_val - META["verificacao_overfitting"]["auc_validacao"]) < 1e-3, "modelo de selecao diferente do treino"
corte_selecao = float(np.quantile(p_val, 0.70))

# modelo final: o que a API usa
Xf, _ = municipio(X0, y, final)
api = xgb.Booster()
api.load_model(RAIZ / "modelo" / "modelo.json")
p_teste = api.predict(xgb.DMatrix(Xf.loc[teste, COLS], enable_categorical=True))
corte_api = META["faixas"][1][1]

previsoes = {"treino": (y[treino], p_treino, corte_selecao), "validacao": (y[val], p_val, corte_selecao),
             "teste": (y[teste], p_teste, corte_api)}
R = {"cortes": {"selecao": corte_selecao, "api": corte_api}, "etapas": {}, "corte_05": {}}
for etapa, (yy, pp, corte) in previsoes.items():
    R["etapas"][etapa] = metricas(yy, pp, corte)
    R["corte_05"][etapa] = metricas(yy, pp, 0.5)
    m = R["etapas"][etapa]
    print(f"{etapa:<10} AUC {m['auc']:.4f} | acuracia {m['acuracia']:.1%} | precisao {m['precisao']:.1%} | "
          f"recall {m['recall']:.1%} | F1 {m['f1']:.1%} | priorizados {m['priorizados']:.1%}")

(SAIDA / "metricas.json").write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
pd.DataFrame([{"etapa": e, "corte": c, **m} for c, d in (("faixa Alto", R["etapas"]), ("0,5", R["corte_05"]))
              for e, m in d.items()]).to_csv(SAIDA / "metricas.csv", sep=";", index=False, encoding="utf-8-sig")

plt.rcParams.update({"font.size": 9})

# 1. matrizes de confusao, com o corte das faixas Alto e Muito alto
fig, axs = plt.subplots(1, 3, figsize=(9, 3.4))
for ax, (etapa, m) in zip(axs, R["etapas"].items()):
    mat = np.array([[m["vn"], m["fp"]], [m["fn"], m["vp"]]])
    ax.imshow(mat / mat.sum(axis=1, keepdims=True), cmap="Blues", vmin=0, vmax=1)
    for (i, j), v in np.ndenumerate(mat):
        taxa = v / mat[i].sum()
        ax.text(j, i, f"{v:,}".replace(",", ".") + f"\n({br(taxa * 100, 1)}%)", ha="center", va="center",
                fontsize=11, color="white" if taxa > 0.6 else "black")
    ax.set_xticks([0, 1], ["não priorizado", "priorizado\n(Alto e Muito alto)"], fontsize=9)
    ax.set_yticks([0, 1], ["curou", "abandonou"], fontsize=9)
    ax.set_xlabel("Previsto pelo modelo", fontsize=9)
    if etapa == "treino":
        ax.set_ylabel("Desfecho real", fontsize=9)
    ax.set_title(ETAPAS[etapa], fontsize=11)
fig.suptitle("Matriz de confusão em cada etapa (porcentagem de cada linha entre parênteses)", fontsize=11)
fig.tight_layout(rect=(0, 0.02, 1, 1))
salvar(fig, SAIDA, "matrizes_confusao.png")

# 2. curvas ROC, com o ponto de operacao (corte da faixa Alto)
fig, ax = plt.subplots(figsize=(5.6, 5.2))
for etapa, (yy, pp, corte) in previsoes.items():
    fpr, tpr, _ = roc_curve(yy, pp)
    m = R["etapas"][etapa]
    ax.plot(fpr, tpr, color=CORES[etapa], lw=1.6, label=f"{ETAPAS[etapa]}: AUC {br(m['auc'])}")
    ax.plot([1 - m["especificidade"]], [m["recall"]], "o", color=CORES[etapa], ms=6)
ax.plot([0, 1], [0, 1], color="gray", ls=":", lw=1, label="escolha sem critério (AUC 0,5)")
ax.plot([], [], "o", color="gray", label="corte das faixas Alto e Muito alto")
ax.set_xlabel("Taxa de falsos positivos (1 menos especificidade)")
ax.set_ylabel("Recall (taxa de verdadeiros positivos)")
ax.set_title("Curva ROC em cada etapa")
ax.xaxis.set_major_formatter(VIRGULA)
ax.yaxis.set_major_formatter(VIRGULA)
ax.legend(fontsize=8, loc="lower right")
ax.grid(alpha=0.3)
fig.tight_layout()
salvar(fig, SAIDA, "curvas_roc.png")

# 3. as metricas lado a lado
nomes = [("acuracia", "Acurácia"), ("precisao", "Precisão"), ("recall", "Recall"), ("f1", "F1-Score"),
         ("auc", "AUC-ROC")]
fig, ax = plt.subplots(figsize=(8, 3.4))
largura = 0.26
for k, etapa in enumerate(ETAPAS):
    valores = [R["etapas"][etapa][c] for c, _ in nomes]
    barras = ax.bar(np.arange(len(nomes)) + (k - 1) * largura, valores, largura, color=CORES[etapa],
                    label=ETAPAS[etapa])
    for b, v in zip(barras, valores):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.01, br(v, 2), ha="center", fontsize=8.5)
ax.set_xticks(np.arange(len(nomes)), [n for _, n in nomes], fontsize=10)
# espaco livre acima das barras para a legenda nao cobrir os valores
ax.set_ylim(0, 1.18)
ax.set_yticks(np.linspace(0, 1, 6))
ax.yaxis.set_major_formatter(VIRGULA)
ax.set_title("Métricas em cada etapa (corte das faixas Alto e Muito alto)")
ax.legend(fontsize=8, loc="upper center", ncol=3, frameon=False)
ax.grid(axis="y", alpha=0.3)
fig.tight_layout()
salvar(fig, SAIDA, "metricas_etapas.png")
print(f"\nsalvo em {SAIDA}")
