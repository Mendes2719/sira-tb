"""
Remove da base as variaveis sem contribuicao mensuravel para o modelo.

Entrada: dados/processados/TuberculoseDadosTratados.csv
Saida:   dados/processados/TuberculoseDadosModelo.csv

Criterio duplo, os dois precisam valer:
  1. queda de AUC por permutacao abaixo de 0,0005 (ruido do teste)
     -- ver importancia_variaveis.py
  2. retirar o grupo inteiro e retreinar nao muda a AUC
     (0,7870 -> 0,7868, dentro do ruido)

O ganho nao e de desempenho, e de produto: cada variavel do modelo
e um campo que o profissional de saude preenche no formulario.
Cinco campos a menos, mesma capacidade de prever. IMIGRANTE sai do
modelo mas continua no formulario, porque entra na contagem de
vulnerabilidades; VULNERAB_NAO_INFORMADAS nunca foi campo, e calculada.
"""

from pathlib import Path

import pandas as pd
from sklearn.metrics import roc_auc_score
from base_modelo import preparar, criar_modelo

PROCESSADOS = Path(__file__).resolve().parent.parent / "dados" / "processados"
ENTRADA = PROCESSADOS / "TuberculoseDadosTratados.csv"
SAIDA = PROCESSADOS / "TuberculoseDadosModelo.csv"

REMOVER = {
    "HISTOPATOLOGIA":          "queda 0,0001 | 83,6% nulo",
    "RECEBE_BENEFICIO_SOCIAL": "queda 0,0002 | 40,5% nulo",
    "GESTANTE":                "queda 0,0004 | 70% 'Nao se aplica'",
    "TEM_DIABETES":            "queda 0,0003",
    "PROFISSIONAL_SAUDE":      "queda 0,0004",
    "IMIGRANTE":               "queda 0,0000 | ja contada em QTD_VULNERABILIDADES",
    "VULNERAB_NAO_INFORMADAS": "queda 0,0001 | o XGBoost ja enxerga o nulo de cada campo",
}

# Testadas e MANTIDAS:
#   TEM_DOENCA_MENTAL, TABAGISTA, MES_NOTIFICACAO, TESTE_MOLECULAR,
#   BACILOSCOPIA_ESCARRO: cada uma parece ruido sozinha, mas retirar
#   as cinco juntas custa 0,0011 de AUC -- dividem sinal entre si.
#   ANO: a permutacao nao mede (e constante no teste); retirar custa 0,0025.
#   RACA_COR: retirar custa 0,0004. Decisao etica do grupo, nao tecnica.

df = pd.read_csv(ENTRADA, sep=";", dtype=str)
df.columns = df.columns.str.replace("\ufeff", "").str.strip()
df = df.drop(columns=list(REMOVER))
# sem drop_duplicates: linhas que ficaram iguais sao pacientes distintos
df.to_csv(SAIDA, sep=";", index=False, encoding="utf-8-sig")

print("Removidas:")
for c, motivo in REMOVER.items():
    print(f"  {c:<26} {motivo}")
print(f"\nSalvo {SAIDA}: {len(df):,} registros | {len(df.columns)} colunas\n")


def avaliar(caminho):
    X, y, treino, teste = preparar(caminho)
    m = criar_modelo()
    m.fit(X[treino], y[treino])
    return X.shape[1], roc_auc_score(y[teste], m.predict_proba(X[teste])[:, 1])


print("Validacao (treino 2015-2022, teste 2023):")
for nome, caminho in [("antes ", ENTRADA), ("depois", SAIDA)]:
    n, auc = avaliar(caminho)
    print(f"  {nome}  {n} variaveis no modelo  AUC {auc:.4f}")
