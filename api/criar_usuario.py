"""
Cadastra um usuario do sistema.

Nao existe tela publica de cadastro: o sistema guarda dados de saude, e
quem decide quem entra e o administrador da secretaria (o RF09 parte de
"usuario cadastrado"). Este script e esse administrador.

A partir da raiz do projeto:
    python api/criar_usuario.py "Nome Completo" email@exemplo.com

A senha e pedida no terminal e nao aparece enquanto e digitada.
Se o e-mail ja existir, a senha dele e trocada.
"""

import getpass
import sys

from sqlalchemy import select

from autenticacao import gerar_hash
from banco import SessaoBanco, Usuario, criar_tabelas

if len(sys.argv) != 3:
    sys.exit(__doc__)

nome, email = sys.argv[1].strip(), sys.argv[2].strip().lower()
senha = getpass.getpass("Senha: ")
if len(senha) < 8:
    sys.exit("A senha precisa ter pelo menos 8 caracteres.")
if getpass.getpass("Repita a senha: ") != senha:
    sys.exit("As senhas nao conferem.")

criar_tabelas()
with SessaoBanco() as db:
    usuario = db.scalar(select(Usuario).where(Usuario.email == email))
    if usuario:
        usuario.nome, usuario.senha_hash = nome, gerar_hash(senha)
        usuario.sessao += 1  # derruba sessoes abertas com a senha antiga
        print(f"Senha de {email} atualizada.")
    else:
        db.add(Usuario(nome=nome, email=email, senha_hash=gerar_hash(senha)))
        print(f"Usuario {email} criado.")
    db.commit()
