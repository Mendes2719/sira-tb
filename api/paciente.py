"""
Codigo do paciente: reconhecer a mesma pessoa em notificacoes diferentes
sem guardar o nome dela (RNF02).

    nome + data de nascimento  ->  HMAC-SHA256 com uma chave secreta  ->  codigo

O nome e a data de nascimento NAO sao gravados em lugar nenhum. Entram,
viram o codigo e sao descartados. O banco so tem o codigo.

Por que data de nascimento, e nao as datas do caso: ela separa homonimos e
nao muda de uma notificacao para outra. As datas do caso e o numero da
notificacao mudam a cada notificacao; com eles, o mesmo paciente notificado
de novo (um reingresso, por exemplo) ganharia outro codigo, e o codigo
deixaria de reconhecer a pessoa. Nome + nascimento e tambem o que o SUS usa
para ligar registros de uma mesma pessoa.

Por que HMAC, e nao um hash simples (SHA-256 puro): nomes e datas de
nascimento sao poucos. Com um hash simples, quem tivesse o banco poderia
calcular o hash de todos os nomes comuns com todas as datas e descobrir
quem e cada codigo. O HMAC mistura na conta uma chave que so o servidor
tem; sem ela, nao ha como refazer a conta.

Pela LGPD, isto e pseudonimizacao (art. 13, par. 4): o codigo continua
sendo dado pessoal enquanto a chave existir, mas o banco sozinho nao
revela quem e o paciente.

A chave (SIRA_CHAVE_PACIENTE) e separada da que assina os tokens
(SIRA_SEGREDO) de proposito. Trocar a dos tokens so derruba as sessoes.
Trocar a do paciente quebraria a ligacao com todos os casos ja gravados:
depois que houver casos no banco, ela NUNCA deve mudar.
"""

import hashlib
import hmac
import os
import re
import unicodedata
from datetime import date


def _chave() -> bytes:
    # lida na hora (e nao ao importar) para valer o que banco.py carregou do .env
    return (os.getenv("SIRA_CHAVE_PACIENTE") or "sira-tb-chave-paciente-de-desenvolvimento").encode()


def normalizar_nome(nome: str) -> str:
    """'  Joao  da Silva ', 'JOÃO DA SILVA' e 'joão da silva' viram 'JOAO DA SILVA'.

    Sem acento, em maiusculas, so letras e um espaco entre as palavras. Hifen
    e apostrofo viram espaco ("D'Avila" e "D Avila" dao o mesmo). O que nao
    da para resolver aqui e nome escrito de outro jeito ("Joao Silva" contra
    "Joao da Silva"): por isso a tela pede o nome completo, como no documento.
    """
    sem_acento = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    so_letras = re.sub(r"[^A-Za-z]+", " ", sem_acento)
    return " ".join(so_letras.upper().split())


def codigo_paciente(nome: str, nascimento: date) -> str:
    """O codigo completo (64 caracteres hexadecimais). E o que vai para o banco."""
    mensagem = f"{normalizar_nome(nome)}|{nascimento.isoformat()}".encode()
    return hmac.new(_chave(), mensagem, hashlib.sha256).hexdigest()


def codigo_curto(codigo: str) -> str:
    """O que aparece na tela: 'P-7F3A-9C21'. So para leitura; as buscas usam o codigo inteiro."""
    c = codigo[:8].upper()
    return f"P-{c[:4]}-{c[4:]}"


def impressao_da_chave() -> str:
    """Um resumo da chave que identifica a chave sem revela-la.

    Vai para o banco (ver conferir_chave_paciente, em banco.py) para que um
    computador com a chave errada seja barrado. Sao 16 caracteres do
    SHA-256 da chave: da para comparar duas chaves, mas nao da para
    voltar do resumo para a chave, entao guardar isto ao lado dos codigos
    nao enfraquece a pseudonimizacao.
    """
    return hashlib.sha256(b"sira-tb|" + _chave()).hexdigest()[:16]
