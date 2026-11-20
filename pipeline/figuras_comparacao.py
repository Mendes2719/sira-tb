"""
Figuras da comparacao de modelos, a partir do que comparar_modelos.py salvou.

Entrada: resultados/comparacao_modelos/resultados.json e predicoes_teste.npz
Saidas:  resultados/comparacao_modelos/*.png e recall_por_capacidade.csv

Roda sozinho (python pipeline/figuras_comparacao.py) para redesenhar as
figuras sem retreinar os modelos.
"""

import json
import sys
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, roc_curve

PASTA = Path(__file__).resolve().parent.parent / "resultados" / "comparacao_modelos"
CORES = {"treino": "#4C78A8", "validacao": "#F58518", "teste": "#54A24B"}


def br(x, casas=3):
    return f"{x:.{casas}f}".replace(".", ",")


def salvar(fig, pasta, nome):
    """Grava a figura; no Windows o arquivo recem-criado pode ficar travado por instantes."""
    for tentativa in range(5):
        try:
            fig.savefig(pasta / nome, dpi=150)
            break
        except OSError:
            if tentativa == 4:
                raise
            time.sleep(2)
    plt.close(fig)


def desenhar(pasta=PASTA):
    R = json.loads((pasta / "resultados.json").read_text(encoding="utf-8"))
    pred = np.load(pasta / "predicoes_teste.npz", allow_pickle=False)
    yte, nomes, probs = pred["y_teste"], list(pred["nomes"]), pred["escores"]
    comparacao = R["comparacao"]
    plt.rcParams.update({"font.size": 9})

    # 1. abandono por ano e divisao adotada
    fig, ax = plt.subplots(figsize=(8, 3.6))
    anos = sorted(R["abandono_por_ano"], key=int)
    cor = [CORES["treino"] if int(a) <= 2021 else CORES["validacao"] if int(a) == 2022 else CORES["teste"]
           for a in anos]
    ax.bar(anos, [R["abandono_por_ano"][a] * 100 for a in anos], color=cor)
    for i, a in enumerate(anos):
        ax.text(i, R["abandono_por_ano"][a] * 100 + 0.3, br(R["abandono_por_ano"][a] * 100, 1) + "%",
                ha="center", fontsize=8)
    ax.set_ylabel("Abandono (%)")
    ax.set_title("Taxa de abandono por ano e divisão adotada")
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for c in CORES.values()],
              labels=["Treino 2015-2021", "Validação 2022", "Teste 2023"], loc="upper left", fontsize=8)
    ax.set_ylim(0, 26)
    fig.tight_layout()
    salvar(fig, pasta, "divisao_dados.png")

    # 2. overfitting: XGBoost por numero de arvores e arvore de decisao por profundidade
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.8))
    tr, va = R["curva_xgboost"]["treino"], R["curva_xgboost"]["validacao"]
    a1.plot(range(1, len(tr) + 1), tr, label="treino", color=CORES["treino"])
    a1.plot(range(1, len(va) + 1), va, label="validação", color=CORES["validacao"])
    melhor = int(np.argmax(va)) + 1
    a1.axvline(200, color="gray", ls="--", lw=1)
    a1.text(210, min(va) + 0.003, "200 árvores\n(modelo anterior)", fontsize=7, color="gray")
    a1.plot([melhor], [max(va)], "o", color=CORES["validacao"])
    a1.set_xlabel("Número de árvores")
    a1.set_ylabel("AUC")
    a1.set_title("XGBoost: o treino sobe sempre, a validação estabiliza")
    a1.legend(loc="lower right")
    rot = ["sem\nlimite" if c["profundidade"] == "sem limite" else str(c["profundidade"]) for c in R["curva_arvore"]]
    a2.plot(rot, [c["auc_treino"] for c in R["curva_arvore"]], "o-", label="treino", color=CORES["treino"])
    a2.plot(rot, [c["auc_validacao"] for c in R["curva_arvore"]], "o-", label="validação", color=CORES["validacao"])
    a2.set_xlabel("Profundidade máxima da árvore")
    a2.set_title("Árvore de decisão: overfitting com a profundidade")
    a2.tick_params(axis="x", labelsize=7)
    a2.legend()
    fig.tight_layout()
    salvar(fig, pasta, "overfitting.png")

    # 3. curvas ROC no teste
    fig, ax = plt.subplots(figsize=(5.4, 5.2))
    for nome, p in zip(nomes, probs):
        fpr, tpr, _ = roc_curve(yte, p)
        ax.plot(fpr, tpr, lw=1.3, label=f"{nome} ({br(roc_auc_score(yte, p))})")
    ax.plot([0, 1], [0, 1], color="gray", ls=":", lw=1)
    ax.set_xlabel("Taxa de falsos positivos")
    ax.set_ylabel("Recall (taxa de verdadeiros positivos)")
    ax.set_title("Curvas ROC no teste (2023)")
    ax.legend(fontsize=7, loc="lower right")
    fig.tight_layout()
    salvar(fig, pasta, "roc_teste.png")

    # 4. matrizes de confusao com a mesma capacidade (30% do teste)
    cols = (len(comparacao) + 1) // 2
    fig, axs = plt.subplots(2, cols, figsize=(3.1 * cols, 6.2))
    for ax, c in zip(axs.flat, comparacao):
        mat = np.array([[c["vn"], c["fp"]], [c["fn"], c["vp"]]])
        ax.imshow(mat / mat.sum(axis=1, keepdims=True), cmap="Blues", vmin=0, vmax=1)
        for (i, j), v in np.ndenumerate(mat):
            taxa = v / mat[i].sum()
            ax.text(j, i, f"{v:,}".replace(",", ".") + f"\n({taxa:.0%})", ha="center", va="center",
                    fontsize=8, color="white" if taxa > 0.6 else "black")
        ax.set_xticks([0, 1], ["previsto\nnão abandona", "previsto\nabandona"], fontsize=7)
        ax.set_yticks([0, 1], ["curou", "abandonou"], fontsize=7)
        ax.set_title(c["modelo"], fontsize=8)
    for ax in list(axs.flat)[len(comparacao):]:
        ax.axis("off")
    fig.suptitle("Matriz de confusão no teste (2023), priorizando 30% dos pacientes", fontsize=10)
    fig.tight_layout()
    salvar(fig, pasta, "matrizes_confusao.png")

    # 5. AUC e recall com intervalo de confianca de 95% (bootstrap)
    ordem = sorted(comparacao, key=lambda c: c["auc"])
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    for ax, chave, ic, titulo in [(a1, "auc", "auc_ic95", "AUC no teste (2023)"),
                                  (a2, "recall", "recall_ic95",
                                   "Recall priorizando 30% dos pacientes")]:
        for i, c in enumerate(ordem):
            destaque = c["modelo"].startswith("XGBoost")
            ax.errorbar(c[chave], i, xerr=[[c[chave] - c[ic][0]], [c[ic][1] - c[chave]]], fmt="o",
                        color=CORES["treino"] if destaque else "#7F7F7F", capsize=3, ms=5)
            ax.text(c[ic][1] + 0.002, i, br(c[chave]), va="center", fontsize=7)
        ax.set_title(titulo)
        ax.grid(axis="x", alpha=0.3)
    a1.set_yticks(range(len(ordem)), [c["modelo"] for c in ordem], fontsize=8)
    lim = lambda ch, ic: (min(c[ic][0] for c in ordem) - 0.01, max(c[ic][1] for c in ordem) + 0.02)
    a1.set_xlim(*lim("auc", "auc_ic95"))
    a2.set_xlim(*lim("recall", "recall_ic95"))
    fig.text(0.5, 0.015, "Barras: intervalo de confiança de 95% (1.000 reamostras do teste)",
             ha="center", fontsize=8)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    salvar(fig, pasta, "comparacao_metricas.png")

    # 6. recall conforme a capacidade de acompanhamento (fracao priorizada do teste)
    fracoes = np.linspace(0.01, 1, 100)
    linhas = []
    fig, ax = plt.subplots(figsize=(6.4, 4.4))
    for nome, p in zip(nomes, probs):
        ordem_p = np.argsort(-p)
        acum = np.cumsum(yte[ordem_p]) / yte.sum()
        rec = [acum[int(f * len(p)) - 1] for f in fracoes]
        destaque = nome == "XGBoost ajustado"
        ax.plot(fracoes * 100, np.array(rec) * 100, lw=2 if destaque else 1, alpha=1 if destaque else 0.7,
                label=nome)
        for cap in (0.10, 0.20, 0.30, 0.40, 0.50):
            k = int(cap * len(p))
            vp = yte[ordem_p[:k]].sum()
            linhas.append({"modelo": nome, "capacidade": cap, "recall": vp / yte.sum(), "precisao": vp / k})
    ax.plot([0, 100], [0, 100], color="gray", ls=":", lw=1, label="escolha sem critério")
    ax.axvline(30, color="gray", ls="--", lw=1)
    ax.text(31, 8, "capacidade padrão\ndo sistema (30%)", fontsize=7, color="gray")
    ax.set_xlabel("Pacientes priorizados (%)")
    ax.set_ylabel("Abandonos alcançados (recall, %)")
    ax.set_title("Recall conforme a capacidade de acompanhamento (teste 2023)")
    ax.legend(fontsize=7, loc="lower right")
    fig.tight_layout()
    salvar(fig, pasta, "recall_por_capacidade.png")
    pd.DataFrame(linhas).to_csv(pasta / "recall_por_capacidade.csv", sep=";", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    desenhar(Path(sys.argv[1]) if len(sys.argv) > 1 else PASTA)
    print(f"figuras salvas em {PASTA if len(sys.argv) < 2 else sys.argv[1]}")
