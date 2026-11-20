"""
Treina o modelo de risco de abandono e salva o que a API precisa.

Entrada: dados/processados/TuberculoseDadosModelo.csv  (saida de remover_variaveis.py)
Saida:   modelo/modelo.json          arvores do XGBoost
         modelo/metadados.json       tudo que a predicao precisa para
                                     repetir o preparo dos dados, mais
                                     as metricas da avaliacao

Divisao tripla por ano:
  treino     2015-2021  ajusta o modelo
  validacao  2022       define o numero de arvores (parada antecipada) e
                        os cortes das faixas de risco
  teste      2023       usado uma unica vez, no fim, para a avaliacao
O modelo salvo e retreinado com treino + validacao (2015-2022), com o
numero de arvores escolhido na validacao, e e o mesmo avaliado no teste.
Os hiperparametros (PARAMS_FINAIS) vem do random search de comparar_modelos.py.
"""

import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.metrics import roc_auc_score, roc_curve, brier_score_loss

from base_modelo import carregar, municipio, NUMERICAS, PARAMS_FINAIS, SUAVIZACAO

RAIZ = Path(__file__).resolve().parent.parent
ENTRADA = RAIZ / "dados" / "processados" / "TuberculoseDadosModelo.csv"
PASTA = RAIZ / "modelo"

# Faixas por percentil do risco previsto na validacao (2022). Alto + Muito
# alto somam 30% dos pacientes, perto da cobertura de TDO no pais: 30,4% dos
# casos novos de TB pulmonar em 2021 e 33,3% em 2024 (boletins
# epidemiologicos de tuberculose do Ministerio da Saude, mar. 2023 e mar.
# 2026). Ou seja, a faixa responde "se so da para acompanhar 30%, quais 30%?"
FAIXAS = [("Moderado", 0.40), ("Alto", 0.70), ("Muito alto", 0.90)]

# queda maxima aceitavel entre a AUC da validacao e a do teste; acima disso
# o treino avisa que o modelo pode nao generalizar para o ano seguinte
TOLERANCIA = 0.01

X0, y, ano, _ = carregar(ENTRADA)
treino, val, teste, final = ano <= 2021, ano == 2022, ano == 2023, ano <= 2022

# 1. treino 2015-2021 com parada antecipada na validacao: o numero de
#    arvores e o ponto em que a AUC de 2022 para de melhorar
Xs, _ = municipio(X0, y, treino)
selecao = xgb.XGBClassifier(n_estimators=3000, early_stopping_rounds=50, eval_metric="auc", **PARAMS_FINAIS)
selecao.fit(Xs[treino], y[treino], eval_set=[(Xs[val], y[val])], verbose=False)
arvores = selecao.best_iteration + 1
auc_val = roc_auc_score(y[val], selecao.predict_proba(Xs[val])[:, 1])

# 2. modelo final: treino + validacao (2015-2022), com o mesmo numero de arvores
X, tabela = municipio(X0, y, final)
modelo = xgb.XGBClassifier(n_estimators=arvores, **PARAMS_FINAIS).fit(X[final], y[final])
auc_treino = roc_auc_score(y[final], modelo.predict_proba(X[final])[:, 1])

# 3. faixas e percentis: distribuicao do risco do modelo final em 2022.
#    Dependem so das probabilidades, nao do desfecho, e nao olham o teste.
p_val = modelo.predict_proba(X[val])[:, 1]
cortes = [(nome, float(np.quantile(p_val, q))) for nome, q in FAIXAS]
percentis = [float(v) for v in np.quantile(p_val, np.linspace(0, 1, 101))]

# 4. teste 2023, usado uma unica vez
yt = y[teste]
p = modelo.predict_proba(X[teste])[:, 1]
fpr, tpr, _ = roc_curve(yt, p)
prior = p >= cortes[1][1]                       # faixas Alto e Muito alto
vp, fp = int((prior & (yt == 1)).sum()), int((prior & (yt == 0)).sum())
fn, vn = int((~prior & (yt == 1)).sum()), int((~prior & (yt == 0)).sum())
metricas = {"auc": roc_auc_score(yt, p), "ks": float((tpr - fpr).max()),
            "brier": brier_score_loss(yt, p),
            "abandono_real": float(yt.mean()), "prob_media_prevista": float(p.mean()),
            # priorizando as faixas Alto e Muito alto
            "priorizados": float(prior.mean()), "recall": vp / (vp + fn), "precisao": vp / (vp + fp),
            "especificidade": vn / (vn + fp), "acuracia": (vp + vn) / len(yt)}
matriz = {"verdadeiros_positivos": vp, "falsos_positivos": fp,
          "falsos_negativos": fn, "verdadeiros_negativos": vn}

faixa = pd.cut(p, [-np.inf] + [c for _, c in cortes] + [np.inf],
               labels=["Baixo"] + [n for n, _ in cortes], right=False)
t = pd.DataFrame({"faixa": faixa, "y": yt, "p": p}).groupby("faixa", observed=True).agg(
    pacientes=("y", "size"), abandono_real=("y", "mean"), prob_prevista=("p", "mean"),
    abandonos=("y", "sum"))
t["dos_abandonos"] = t["abandonos"] / t["abandonos"].sum()
t = t.iloc[::-1]

verificacao = {"auc_treino": auc_treino, "auc_validacao": auc_val, "auc_teste": metricas["auc"],
               "queda_validacao_teste": auc_val - metricas["auc"]}

print(f"Arvores (parada antecipada na validacao 2022): {arvores}")
print(f"AUC treino 2015-2022 {auc_treino:.4f} | validacao 2022 {auc_val:.4f} | "
      f"teste 2023 {metricas['auc']:.4f}")
if verificacao["queda_validacao_teste"] > TOLERANCIA:
    print(f"ATENCAO: a AUC caiu {verificacao['queda_validacao_teste']:.4f} da validacao para o teste")
print(f"\nTeste 2023: {len(yt):,} pacientes | abandono real {yt.mean():.1%}")
print(f"AUC {metricas['auc']:.4f} | KS {metricas['ks']:.4f} | Brier {metricas['brier']:.4f}")
print(f"Probabilidade media prevista {p.mean():.1%} (real {yt.mean():.1%})\n")
print(f"{'faixa':<11} {'pacientes':>9} {'prevista':>9} {'real':>7} {'dos abandonos':>14}")
for nome, r in t.iterrows():
    print(f"{nome:<11} {r.pacientes/len(yt):>9.0%} {r.prob_prevista:>9.1%} "
          f"{r.abandono_real:>7.1%} {r.dos_abandonos:>14.1%}")
print(f"\nPriorizando Alto e Muito alto ({metricas['priorizados']:.1%} dos pacientes): recall "
      f"{metricas['recall']:.1%} | precisao {metricas['precisao']:.1%} | especificidade "
      f"{metricas['especificidade']:.1%} | acuracia {metricas['acuracia']:.1%}")
print(f"Matriz de confusao: VP {vp:,} | FP {fp:,} | FN {fn:,} | VN {vn:,}")

PASTA.mkdir(exist_ok=True)
modelo.save_model(PASTA / "modelo.json")
meta = {
    "versao": "2.0",
    "treinado_em": date.today().isoformat(),
    "anos_treino": "2015-2022", "ano_validacao": 2022, "ano_teste": 2023,
    "protocolo": "hiperparametros e numero de arvores escolhidos com treino 2015-2021 e validacao "
                 "2022; modelo final retreinado com 2015-2022; teste 2023 usado so na avaliacao",
    "variaveis": list(X.columns),
    "numericas": [c for c in X.columns if c in NUMERICAS],
    "categorias": {c: list(X[c].cat.categories) for c in X.columns if c not in NUMERICAS},
    # quanto cada variavel ficou vazia no historico: a predicao exige os
    # campos que quase nunca ficaram (ver prever.py)
    "vazio_no_treino": X[final].isna().mean().round(4).to_dict(),
    "municipio": tabela,
    "suavizacao": SUAVIZACAO,
    "faixas": cortes,
    "percentis": percentis,
    "metricas": {k: round(v, 4) for k, v in metricas.items()},
    "matriz_confusao_teste": matriz,
    "verificacao_overfitting": {k: round(v, 4) for k, v in verificacao.items()},
    "faixas_teste": {n: {k: round(float(v), 4) for k, v in r.items()} for n, r in t.iterrows()},
    "params": {**{k: v for k, v in PARAMS_FINAIS.items() if k != "n_jobs"}, "n_estimators": arvores},
}
(PASTA / "metadados.json").write_text(
    json.dumps(meta, ensure_ascii=False, indent=1, default=lambda o: o.item()), encoding="utf-8")
print(f"\nSalvo em {PASTA}: modelo.json, metadados.json")
