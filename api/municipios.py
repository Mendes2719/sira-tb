"""
Busca de municipio pelo nome (RF10).

A lista vem de api/municipios.json (gerado por baixar_municipios.py, com
dados do IBGE) e fica na memoria: sao 5.571 linhas, cerca de 300 KB, e a
busca e uma varredura simples. Nao vale a pena ir ao banco para isso.

A comparacao ignora acento e maiuscula: quem digita "sao joao" acha
"Sao Joao del-Rei".
"""

import json
import unicodedata
from pathlib import Path

ARQUIVO = Path(__file__).resolve().parent / "municipios.json"


def _normalizar(texto: str) -> str:
    # "Sao Joao" e "São João" viram ambos "sao joao"
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sem_acento.lower().strip()


MUNICIPIOS = json.loads(ARQUIVO.read_text(encoding="utf-8"))
POR_CODIGO = {m["codigo"]: m for m in MUNICIPIOS}
_NOMES = [(_normalizar(m["nome"]), m) for m in MUNICIPIOS]


def buscar(texto: str, limite: int = 10) -> list[dict]:
    termo = _normalizar(texto)
    if not termo:
        return []
    if termo.isdigit():  # tambem aceita o codigo IBGE digitado
        return [m for m in MUNICIPIOS if m["codigo"].startswith(termo)][:limite]
    # Ordem: nome igual ao digitado, depois os que comecam com ele, depois
    # os que so o contem. Sem o primeiro degrau, "campinas" trazia
    # "Campinas do Piaui" antes de Campinas, pela ordem do codigo IBGE.
    achados = [(nome != termo, not nome.startswith(termo), nome, m)
               for nome, m in _NOMES if termo in nome]
    achados.sort(key=lambda a: a[:3])
    return [m for *_, m in achados[:limite]]
