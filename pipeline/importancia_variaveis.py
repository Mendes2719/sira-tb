"""
Importancia das variaveis do modelo de abandono (XGBoost).

Entrada: dados/processados/TuberculoseDadosTratados.csv (lida por base_modelo.py)
Saidas:  resultados/importancia_variaveis.csv e resultados/importancia_variaveis.png

Tres medidas, porque cada uma engana de um jeito diferente:
  GANHO      quanto cada variavel reduziu o erro nas divisoes das arvores.
             Medido no treino; favorece variaveis com muitas categorias.
  SHAP       contribuicao media, em modulo, de cada variavel para a
             predicao de cada paciente do teste.
  PERMUTACAO quanto a AUC do teste cai quando a coluna e embaralhada.
             E a mais honesta: mede o que o modelo perde de fato.
             Subestima variaveis correlacionadas entre si, porque a
             outra compensa -- por isso a remocao so se decide com
             retreino (ver remover_variaveis.py).
"""

from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.metrics import roc_auc_score
from base_modelo import preparar, criar_modelo

RESULTADOS = Path(__file__).resolve().parent.parent / "resultados"
REPETICOES = 3

X, y, treino, teste = preparar()
Xt, yt = X[teste], y[teste]

modelo = criar_modelo()
modelo.fit(X[treino], y[treino])

auc_base = roc_auc_score(yt, modelo.predict_proba(Xt)[:, 1])
print(f"{X.shape[1]} variaveis | AUC teste 2023: {auc_base:.4f}\n")

# 1. ganho (normalizado para somar 100%)
ganho = pd.Series(modelo.feature_importances_ * 100, index=X.columns)

# 2. SHAP nativo do XGBoost (nao precisa da biblioteca shap)
contrib = modelo.get_booster().predict(
    xgb.DMatrix(Xt, enable_categorical=True), pred_contribs=True)
shap = pd.Series(np.abs(contrib[:, :-1]).mean(axis=0), index=X.columns)

# 3. permutacao no teste
perm = {}
for c in X.columns:
    quedas = []
    for r in range(REPETICOES):
        Xp = Xt.copy()
        Xp[c] = Xt[c].sample(frac=1, random_state=r).values
        quedas.append(auc_base - roc_auc_score(yt, modelo.predict_proba(Xp)[:, 1]))
    perm[c] = np.mean(quedas)
perm = pd.Series(perm)

# ANO e constante no teste (tudo 2023): embaralhar nao muda nada,
# entao a permutacao nao mede nada para ela.
perm["ANO"] = np.nan

tab = pd.DataFrame({"ganho_%": ganho.round(2),
                    "shap_medio": shap.round(4),
                    "queda_auc": perm.round(4)}).sort_values("queda_auc", ascending=False)
tab.index.name = "variavel"
tab.to_csv(RESULTADOS / "importancia_variaveis.csv", sep=";", encoding="utf-8-sig")

pd.set_option("display.width", 120)
print(tab.to_string())
print("\nqueda_auc: quanto a AUC cai sem a variavel. Valores perto de zero")
print("(|queda| < 0,0005) estao dentro do ruido do teste.")

# grafico
g = tab["queda_auc"].dropna().sort_values()
plt.figure(figsize=(8, 9))
plt.barh(g.index, g.values, color=["#b0b0b0" if v < 0.0005 else "#2a6f97" for v in g.values])
plt.axvline(0.0005, color="#c0392b", ls="--", lw=1, label="limite do ruido (0,0005)")
plt.xlabel("Queda de AUC ao embaralhar a variavel (teste 2023)")
plt.title("Importancia por permutacao")
plt.legend(loc="lower right")
plt.tight_layout()
plt.savefig(RESULTADOS / "importancia_variaveis.png", dpi=150)
print(f"\nSalvo em {RESULTADOS}: importancia_variaveis.csv, importancia_variaveis.png")
