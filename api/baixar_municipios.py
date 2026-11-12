"""
Gera api/municipios.json: codigo IBGE, nome e UF de todos os municipios.

O formulario busca o municipio pelo NOME (RF10), mas o modelo recebe o
CODIGO IBGE de 6 digitos, que e o que o SINAN usa. O metadados.json so
tem os codigos (com volume e taxa de abandono), sem os nomes. Esta lista
faz a ponte.

Fonte: API de localidades do IBGE (dados publicos).
O IBGE usa 7 digitos; o ultimo e um digito verificador que o SINAN nao
guarda, por isso fica de fora.

Roda uma vez (o .json gerado vai para o repositorio):
    python api/baixar_municipios.py
"""

import gzip
import json
import urllib.request
from pathlib import Path

URL = "https://servicodados.ibge.gov.br/api/v1/localidades/municipios"
SAIDA = Path(__file__).resolve().parent / "municipios.json"


def _uf(m):
    # alguns municipios novos vem sem microrregiao; a regiao imediata sempre tem a UF
    if m.get("microrregiao"):
        return m["microrregiao"]["mesorregiao"]["UF"]["sigla"]
    return m["regiao-imediata"]["regiao-intermediaria"]["UF"]["sigla"]


with urllib.request.urlopen(URL, timeout=60) as resposta:
    corpo = resposta.read()
# o servidor do IBGE manda a resposta compactada (gzip) mesmo sem o pedido pedir
if corpo[:2] == b"\x1f\x8b":
    corpo = gzip.decompress(corpo)
dados = json.loads(corpo)

municipios = sorted(
    ({"codigo": str(m["id"])[:6], "nome": m["nome"], "uf": _uf(m)} for m in dados),
    key=lambda m: m["codigo"],
)
SAIDA.write_text(json.dumps(municipios, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(f"{len(municipios)} municipios gravados em {SAIDA}")
