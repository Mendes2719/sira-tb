"""
Treina o modelo de risco de abandono e salva o que a API precisa.

Entrada: dados/processados/TuberculoseDadosModelo.csv  (saida de remover_variaveis.py)
Saida:   modelo/modelo.json          arvores do XGBoost
         modelo/metadados.json       tudo que a predicao precisa para
                                     repetir o preparo dos dados, mais
                                     as metricas da avaliacao

O modelo salvo e exatamente o modelo avaliado (treino 2015-2022,
teste 2023). Retreinar incluindo 2023 fica para a etapa de manutencao.
"""

import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, roc_curve, brier_score_loss

from base_modelo import preparar, criar_modelo, NUMERICAS, PARAMS, SUAVIZACAO

RAIZ = Path(__file__).resolve().parent.parent
ENTRADA = RAIZ / "dados" / "processados" / "TuberculoseDadosModelo.csv"
PASTA = RAIZ / "modelo"

# Faixas por percentil do risco previsto no teste. Alto + Muito alto
# somam 30% dos pacientes: a cobertura atual de TDO no pais (30,2% em 2021).
# Ou seja, a faixa responde "se so da para acompanhar 30%, quais 30%?"
FAIXAS = [("Moderado", 0.40), ("Alto", 0.70), ("Muito alto", 0.90)]

X, y, treino, teste, tabela = preparar(ENTRADA, com_tabela=True)
modelo = criar_modelo()
modelo.fit(X[treino], y[treino])

yt = y[teste]
p = modelo.predict_proba(X[teste])[:, 1]
fpr, tpr, _ = roc_curve(yt, p)
metricas = {"auc": roc_auc_score(yt, p), "ks": float((tpr - fpr).max()),
            "brier": brier_score_loss(yt, p),
            "abandono_real": float(yt.mean()), "prob_media_prevista": float(p.mean())}

cortes = [(nome, float(np.quantile(p, q))) for nome, q in FAIXAS]
faixa = pd.cut(p, [-np.inf] + [c for _, c in cortes] + [np.inf],
               labels=["Baixo"] + [n for n, _ in cortes], right=False)
t = pd.DataFrame({"faixa": faixa, "y": yt, "p": p}).groupby("faixa", observed=True).agg(
    pacientes=("y", "size"), abandono_real=("y", "mean"), prob_prevista=("p", "mean"),
    abandonos=("y", "sum"))
t["dos_abandonos"] = t["abandonos"] / t["abandonos"].sum()
t = t.iloc[::-1]
top = t.loc[["Muito alto", "Alto"]]

print(f"Teste 2023: {len(yt):,} pacientes | abandono real {yt.mean():.1%}")
print(f"AUC {metricas['auc']:.4f} | KS {metricas['ks']:.4f} | Brier {metricas['brier']:.4f}")
print(f"Probabilidade media prevista {p.mean():.1%} (real {yt.mean():.1%})\n")
print(f"{'faixa':<11} {'pacientes':>9} {'prevista':>9} {'real':>7} {'dos abandonos':>14}")
for nome, r in t.iterrows():
    print(f"{nome:<11} {r.pacientes/len(yt):>9.0%} {r.prob_prevista:>9.1%} "
          f"{r.abandono_real:>7.1%} {r.dos_abandonos:>14.1%}")
print(f"\nTDO para os 30% de maior risco alcanca {top.abandonos.sum()/t.abandonos.sum():.0%} "
      f"de quem abandonou. Nesse grupo, {top.abandonos.sum()/top.pacientes.sum():.0%} "
      f"abandonam, contra {yt.mean():.0%} na media.")

PASTA.mkdir(exist_ok=True)
modelo.save_model(PASTA / "modelo.json")
meta = {
    "versao": "1.0",
    "treinado_em": date.today().isoformat(),
    "anos_treino": "2015-2022", "ano_teste": 2023,
    "variaveis": list(X.columns),
    "numericas": [c for c in X.columns if c in NUMERICAS],
    "categorias": {c: list(X[c].cat.categories) for c in X.columns if c not in NUMERICAS},
    # quanto cada variavel ficou vazia no historico: a predicao exige os
    # campos que quase nunca ficaram (ver prever.py)
    "vazio_no_treino": X[treino].isna().mean().round(4).to_dict(),
    "municipio": tabela,
    "suavizacao": SUAVIZACAO,
    "faixas": cortes,
    "percentis": [float(v) for v in np.quantile(p, np.linspace(0, 1, 101))],
    "metricas": {k: round(v, 4) for k, v in metricas.items()},
    "faixas_teste": {n: {k: round(float(v), 4) for k, v in r.items()} for n, r in t.iterrows()},
    "params": {k: v for k, v in PARAMS.items() if k != "n_jobs"},
}
(PASTA / "metadados.json").write_text(
    json.dumps(meta, ensure_ascii=False, indent=1, default=lambda o: o.item()), encoding="utf-8")
print(f"\nSalvo em {PASTA}: modelo.json, metadados.json")
