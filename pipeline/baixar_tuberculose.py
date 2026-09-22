"""
Download dos microdados de Tuberculose do SINAN/DATASUS, 2014 a 2023.

Entrada: dados/brutos/TUBEBR16.dbc  (2016, baixado manualmente do DATASUS)
Saida:   dados/brutos/TuberculoseDadosBrutos.csv
"""

from pathlib import Path

import pysus, pandas as pd
from pyreaddbc import dbc2dbf
from dbfread import DBF

BRUTOS = Path(__file__).resolve().parent.parent / "dados" / "brutos"

anos = range(2014, 2024)
dfs = [pysus.sinan("TUBE", a, as_dataframe=True) for a in anos]

# 2016 nao vem pelo PySUS; baixado manualmente do site do DATASUS
# (o pyreaddbc so aceita caminho como texto)
dbc2dbf(str(BRUTOS / "TUBEBR16.dbc"), str(BRUTOS / "TUBEBR16.dbf"))
dfs.append(pd.DataFrame(iter(DBF(str(BRUTOS / "TUBEBR16.dbf"), encoding="latin-1"))))

# tudo como texto para o concat e o drop_duplicates funcionarem
df = pd.concat([d.astype(str) for d in dfs], ignore_index=True, sort=False)
df = df.replace({"nan": pd.NA, "None": pd.NA, "": pd.NA}).drop_duplicates()

df.to_csv(BRUTOS / "TuberculoseDadosBrutos.csv", index=False, sep=";")
print(f"{len(df):,} registros")

print(df.shape)
print(df["NU_ANO"].value_counts().sort_index().head())