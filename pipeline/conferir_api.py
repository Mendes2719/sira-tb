"""
Confere o RNF05: a API reproduz a probabilidade do pipeline de treino?

Entrada: dados/processados/ (base tratada e base do modelo) e modelo/
Saida:   resumo no terminal

Cada paciente de 2023 vai para a API como o formulario mandaria (datas,
codigo do municipio, idade, categorias), e a API reconstroi as 25
variaveis com as regras dela. O resultado e comparado com a probabilidade
que o pipeline calcula com as variaveis da base do modelo, como em
metricas_etapas.py. Pacientes sem algum campo obrigatorio ficam de fora,
porque a API recusa o cadastro.

Criterio do RNF05: probabilidade igual (diferenca ate 0,001) em pelo menos
99% dos casos. Leva cerca de dois minutos.
"""

import json
import sys
from pathlib import Path

import pandas as pd
import xgboost as xgb

from base_modelo import carregar, municipio

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "api"))
from prever import Preditor  # noqa: E402

META = json.loads((RAIZ / "modelo" / "metadados.json").read_text(encoding="utf-8"))
COLS = META["variaveis"]
TOLERANCIA = 0.001

# probabilidade do pipeline, com o modelo da API
X0, y, ano, _ = carregar(RAIZ / "dados" / "processados" / "TuberculoseDadosModelo.csv")
teste = ano == 2023
Xf, _ = municipio(X0, y, ano <= 2022)
booster = xgb.Booster()
booster.load_model(RAIZ / "modelo" / "modelo.json")
p_pipeline = pd.Series(booster.predict(xgb.DMatrix(Xf.loc[teste, COLS], enable_categorical=True)),
                       index=Xf.index[teste]).round(4)

# os mesmos pacientes, como fichas do formulario
base = pd.read_csv(RAIZ / "dados" / "processados" / "TuberculoseDadosTratados.csv", sep=";", encoding="utf-8-sig",
                   dtype={"MUNICIPIO_RESIDENCIA": str}, low_memory=False)
assert len(base) == len(X0), "a base tratada e a do modelo deveriam ter as mesmas linhas"
preditor = Preditor()
campos = list(preditor.campos)
obrigatorios = [c for c, info in preditor.campos.items() if info["obrigatorio"]]
fichas = base.loc[p_pipeline.index].rename(columns=str.lower)[campos].astype(object)
fichas = fichas.where(fichas.notna(), None)
fichas["municipio_residencia"] = fichas["municipio_residencia"].map(lambda v: None if v is None else v[:6])
completas = fichas[obrigatorios].notna().all(axis=1)

lista = fichas[completas].to_dict("records")
p_api = []
for k in range(0, len(lista), 2000):
    p_api += [r["probabilidade"] for r in preditor.prever_lote(lista[k:k + 2000], n_fatores=1)]
p_api = pd.Series(p_api, index=fichas.index[completas])
dif = (p_api - p_pipeline[completas]).abs()
iguais = (dif <= TOLERANCIA).mean()

# as diferencas que sobram: UF de residencia que nao bate com o codigo do municipio
fora = dif.index[dif > TOLERANCIA]
uf_errada = (base.loc[fora, "MUNICIPIO_RESIDENCIA"].str[:2] != base.loc[fora, "UF_RESIDENCIA"].astype(str)).sum()

print(f"pacientes de 2023: {len(fichas):,}".replace(",", "."))
print(f"  recusados pela API por falta de campo obrigatorio: {(~completas).sum()}")
print(f"  comparados: {completas.sum():,}".replace(",", "."))
print(f"probabilidade da API igual a do pipeline (diferenca ate {TOLERANCIA}): {iguais:.2%}".replace(".", ","))
print(f"  diferentes: {len(fora)}, dos quais {uf_errada} com a UF de residencia diferente da UF do municipio")
print("RNF05 atendido" if iguais >= 0.99 else "RNF05 NAO atendido")
sys.exit(0 if iguais >= 0.99 else 1)
