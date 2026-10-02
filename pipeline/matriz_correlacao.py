"""
Matriz de associacao entre as variaveis do modelo e o abandono.

Entrada: dados/processados/TuberculoseDadosModelo.csv (lida por base_modelo.py)
Saidas:  resultados/matriz_correlacao.csv e resultados/matriz_correlacao.png

A maioria das variaveis e categorica, e a correlacao de Pearson nao se
aplica a elas. Cada par usa a medida adequada aos dois tipos:
  numerica x numerica      Spearman, em modulo
  categorica x categorica  V de Cramer
  numerica x categorica    razao de correlacao (eta)
As tres vao de 0 a 1: medem a forca da associacao, nao a direcao.
ABANDONO entra como categorica. Com alvo binario, o V de Cramer e o eta
das categoricas dao o mesmo numero.

Cada par usa as linhas em que as duas variaveis estao preenchidas.
A matriz olha uma variavel de cada vez, e o modelo usa relacoes nao
lineares e combinacoes: ela complementa a importancia
(importancia_variaveis.py), mas nao a substitui.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from base_modelo import preparar, NUMERICAS

RAIZ = Path(__file__).resolve().parent.parent
ENTRADA = RAIZ / "dados" / "processados" / "TuberculoseDadosModelo.csv"
RESULTADOS = RAIZ / "resultados"
ROTULO_MIN = 0.05   # abaixo disso a celula fica sem numero no grafico


def spearman(a, b):
    ok = a.notna() & b.notna()
    return abs(a[ok].rank().corr(b[ok].rank()))


def cramer(a, b):
    t = pd.crosstab(a, b).to_numpy(dtype=float)
    t = t[t.sum(1) > 0][:, t.sum(0) > 0]   # categorias sem nenhum caso
    n = t.sum()
    esperado = t.sum(1, keepdims=True) * t.sum(0, keepdims=True) / n
    qui2 = ((t - esperado) ** 2 / esperado).sum()
    return np.sqrt(qui2 / (n * (min(t.shape) - 1)))


def eta(num, cat):
    ok = num.notna() & cat.notna()
    x, g = num[ok], cat[ok]
    grupos = x.groupby(g, observed=True).agg(["mean", "size"])
    entre = (grupos["size"] * (grupos["mean"] - x.mean()) ** 2).sum()
    return np.sqrt(entre / ((x - x.mean()) ** 2).sum())


def associacao(a, b):
    na, nb = a.name in NUMERICAS, b.name in NUMERICAS
    if na and nb:
        return spearman(a, b)
    if na or nb:
        return eta(a, b) if na else eta(b, a)
    return cramer(a, b)


X, y, _, _ = preparar(ENTRADA)
D = X.copy()
D.insert(0, "ABANDONO", pd.Categorical(y))
cols = list(D.columns)
print(f"{len(cols) - 1} variaveis do modelo + ABANDONO | {len(D):,} pacientes")

M = pd.DataFrame(np.eye(len(cols)), index=cols, columns=cols)
for i, a in enumerate(cols):
    for b in cols[:i]:
        M.loc[a, b] = M.loc[b, a] = associacao(D[a], D[b])

ordem = ["ABANDONO"] + list(M["ABANDONO"].drop("ABANDONO").sort_values(ascending=False).index)
M = M.loc[ordem, ordem]
M.index.name = "variavel"
M.round(4).to_csv(RESULTADOS / "matriz_correlacao.csv", sep=";", encoding="utf-8-sig")

print("\nAssociacao com ABANDONO:")
print(M["ABANDONO"].drop("ABANDONO").round(3).to_string())
pares = M.where(np.tril(np.ones(M.shape, dtype=bool), k=-1)).stack(future_stack=True).dropna()
print("\nPares acima de 0,5:")
print(pares[pares > 0.5].sort_values(ascending=False).round(2).to_string())

# grafico: triangulo inferior, mesma ordem da tabela
n, v = len(ordem), M.to_numpy()
fig, ax = plt.subplots(figsize=(15, 13))
im = ax.imshow(np.ma.masked_array(v, np.triu(np.ones_like(v, dtype=bool), k=1)),
               cmap="Blues", vmin=0, vmax=1)
for i in range(n):
    for j in range(i):
        if v[i, j] >= ROTULO_MIN:
            ax.text(j, i, f"{v[i, j]:.2f}".lstrip("0"), ha="center", va="center",
                    fontsize=7, color="white" if v[i, j] > 0.6 else "black")
ax.set_xticks(range(n), ordem, rotation=90)
ax.set_yticks(range(n), ordem)
for borda in ax.spines.values():
    borda.set_visible(False)
fig.colorbar(im, shrink=0.6)
ax.set_title("Associacao entre variaveis (Spearman, V de Cramer e eta, escala 0 a 1)\n"
             "ordenadas pela associacao com ABANDONO")
fig.tight_layout()
fig.savefig(RESULTADOS / "matriz_correlacao.png", dpi=150)
print(f"\nSalvo em {RESULTADOS}: matriz_correlacao.csv, matriz_correlacao.png")
