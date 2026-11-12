"""
Autenticacao: senha com bcrypt e sessao com token JWT (RF09 e RNF01).

O caminho de um pedido:

  1. POST /auth/login com e-mail e senha. A API confere a senha contra o
     hash guardado e, se bater, devolve um token JWT assinado.
  2. O front guarda o token e o manda em todo pedido, no cabecalho
     Authorization: Bearer <token>
  3. Toda rota protegida pede Depends(usuario_atual). Essa funcao confere
     a assinatura e a validade do token e devolve o usuario; se algo
     falhar, a rota nem roda e a resposta e 401.
  4. POST /auth/logout sobe o numero de sessao do usuario. O token antigo
     carrega o numero velho e passa a ser recusado: o logout bloqueia o
     acesso de verdade, e nao so apaga o token do navegador.

Por que JWT: o token carrega quem e o usuario e vem assinado, entao a API
nao precisa guardar uma tabela de sessoes abertas. A unica consulta ao
banco por pedido e a do proprio usuario.
"""

import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from banco import Usuario, abrir_sessao

# A chave que assina os tokens. Quem tem a chave consegue fabricar um token
# valido, por isso em producao ela vem do ambiente e nunca do codigo.
# ("or" e nao o padrao do getenv: uma linha "SIRA_SEGREDO=" vazia no .env
# daria uma chave vazia, e qualquer um assinaria tokens.)
SEGREDO = os.getenv("SIRA_SEGREDO") or "sira-tb-chave-de-desenvolvimento-troque-em-producao"
ALGORITMO = "HS256"
VALIDADE = timedelta(hours=8)  # um turno de trabalho; depois disso, novo login

# Diz ao FastAPI onde se pega o token. E isso que faz aparecer o botao
# "Authorize" na documentacao interativa (/docs).
esquema = OAuth2PasswordBearer(tokenUrl="auth/login")


def gerar_hash(senha: str) -> str:
    # bcrypt mistura um "sal" aleatorio em cada hash: duas senhas iguais
    # geram hashes diferentes, e o hash nao volta para a senha.
    return bcrypt.hashpw(senha.encode(), bcrypt.gensalt()).decode()


def senha_confere(senha: str, senha_hash: str) -> bool:
    return bcrypt.checkpw(senha.encode(), senha_hash.encode())


def criar_token(usuario: Usuario) -> str:
    conteudo = {
        "sub": str(usuario.id),                          # quem e
        "sessao": usuario.sessao,                        # qual sessao (ver logout)
        "exp": datetime.now(timezone.utc) + VALIDADE,    # ate quando vale
    }
    return jwt.encode(conteudo, SEGREDO, algorithm=ALGORITMO)


def usuario_atual(token: str = Depends(esquema), db: Session = Depends(abrir_sessao)) -> Usuario:
    """Abre o token e devolve o usuario logado. Qualquer falha vira 401."""
    recusado = HTTPException(status_code=401,
                             detail="Sessao encerrada ou expirada. Entre novamente.",
                             headers={"WWW-Authenticate": "Bearer"})
    try:
        # confere a assinatura e o "exp" de uma vez
        conteudo = jwt.decode(token, SEGREDO, algorithms=[ALGORITMO])
    except jwt.InvalidTokenError:
        raise recusado
    usuario = db.get(Usuario, int(conteudo["sub"]))
    if usuario is None or usuario.sessao != conteudo.get("sessao"):
        raise recusado
    return usuario
