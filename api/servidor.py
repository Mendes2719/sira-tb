"""
O SIRA-TB inteiro num endereco so: a API em /api e as telas no resto.

E o que o iniciar.py sobe. As telas sao a versao de producao do front
(web/dist, gerada por "npm run build"); a API e a mesma de api.py, so
que atendendo em /api, que e o caminho que o front ja usa.

Por que um endereco so, e nao a API e o Vite separados como no
desenvolvimento: quem so quer usar o sistema precisa de um link, um
processo para parar e nenhuma configuracao de CORS. O Vite continua sendo
o jeito de DESENVOLVER o front (npm run dev), porque recarrega a tela a
cada alteracao; aqui as telas ficam prontas e paradas.

Rodar (a partir da raiz do projeto, depois de gerar o web/dist):
    python -m uvicorn servidor:app --app-dir api --port 8000
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from api import app as api

DIST = Path(__file__).resolve().parent.parent / "web" / "dist"


class Telas(StaticFiles):
    """Os arquivos do front, com um detalhe: endereco que nao e arquivo devolve o index.html.

    As telas tem enderecos proprios (/novo, /casos/12, /modelo), mas quem
    entende esses enderecos e o React Router, no navegador; no servidor
    nao existe arquivo /casos/12. Sem este desvio, abrir um link desses ou
    apertar F5 numa tela que nao e a inicial daria "Not Found".
    """

    async def get_response(self, caminho, scope):
        try:
            return await super().get_response(caminho, scope)
        except HTTPException as erro:
            if erro.status_code != 404:
                raise
            return await super().get_response("index.html", scope)


# A documentacao interativa fica na API (/api/docs); aqui nao ha o que documentar
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/api", api)
app.mount("/", Telas(directory=DIST, html=True), name="telas")
