"""
Prepara os testes da API: banco temporario, cliente HTTP e um usuario logado.

Rodar a partir da raiz do projeto:
    python -m pytest testes
"""

import json
import os
import sys
import tempfile
import warnings
from pathlib import Path

import pytest

# o TestClient avisa que vai trocar de biblioteca HTTP numa versao futura; nao afeta os testes
warnings.filterwarnings("ignore", message=".*httpx2.*")

RAIZ = Path(__file__).resolve().parent.parent

# O banco de teste e um SQLite novo numa pasta temporaria. Precisa ser
# definido ANTES de importar a API, porque banco.py le a variavel ao carregar.
os.environ["DATABASE_URL"] = f"sqlite:///{Path(tempfile.mkdtemp()) / 'teste.db'}"
sys.path.insert(0, str(RAIZ / "api"))

from fastapi.testclient import TestClient  # noqa: E402

from api import app  # noqa: E402
from autenticacao import gerar_hash  # noqa: E402
from banco import SessaoBanco, Usuario  # noqa: E402

EMAIL, SENHA = "teste@sira.tb", "senha-de-teste"


@pytest.fixture(scope="session")
def cliente():
    with SessaoBanco() as db:
        db.add(Usuario(nome="Usuario de Teste", email=EMAIL, senha_hash=gerar_hash(SENHA)))
        db.commit()
    return TestClient(app)


def entrar(cliente) -> dict:
    """Faz login e devolve o cabecalho com o token."""
    r = cliente.post("/auth/login", data={"username": EMAIL, "password": SENHA})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def cabecalho(cliente):
    return entrar(cliente)


@pytest.fixture
def paciente():
    """O paciente de exemplo do projeto (61,1%, Muito alto)."""
    return json.loads((RAIZ / "exemplos" / "paciente_exemplo.json").read_text(encoding="utf-8"))
