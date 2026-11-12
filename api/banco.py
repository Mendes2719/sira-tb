"""
Banco de dados do SIRA-TB: a conexao e as tabelas.

  usuarios      quem entra no sistema (a senha fica so como hash, RNF01)
  casos         cada notificacao cadastrada, com o resultado do modelo
  configuracao  o resumo da chave do paciente (ver conferir_chave_paciente)

Qual banco:
  O banco do projeto e o PostgreSQL do Supabase. O endereco dele (com a
  senha) fica em api/.env, que vai no repositorio (ver configurar.py); o
  que cada linha quer dizer esta em api/.env.exemplo.

  Sem api/.env, a API usa SQLite, um arquivo em api/sira.db. Serve para
  desenvolver e rodar os testes sem internet e sem mexer no banco real.

  O codigo e o mesmo nos dois: quem traduz para o SQL de cada banco e o
  SQLAlchemy. Por isso nada aqui usa recurso exclusivo de um deles.

As tabelas sao criadas na primeira vez que a API sobe (criar_tabelas).
"""

import os
from datetime import date, datetime
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import JSON, ForeignKey, String, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

from paciente import impressao_da_chave

PASTA = Path(__file__).resolve().parent

# Le api/.env (DATABASE_URL, SIRA_SEGREDO, SIRA_ORIGENS). O que ja estiver
# definido no ambiente vale mais que o arquivo: e assim que os testes forcam
# um banco temporario mesmo com o .env apontando para o Supabase.
load_dotenv(PASTA / ".env")

URL = os.getenv("DATABASE_URL") or f"sqlite:///{PASTA / 'sira.db'}"
# O Supabase mostra o endereco como postgresql://...; o SQLAlchemy precisa
# saber qual driver usar (psycopg). Assim da para colar o endereco como vem.
for prefixo in ("postgresql://", "postgres://"):
    if URL.startswith(prefixo):
        URL = "postgresql+psycopg://" + URL[len(prefixo):]

if URL.startswith("postgresql"):
    # pool_pre_ping: o Supabase derruba conexoes paradas; antes de usar uma,
    # o SQLAlchemy confere se ainda esta viva e, se nao, abre outra.
    # prepare_threshold=None: o pooler do Supabase no modo "transaction"
    # (porta 6543) nao aceita prepared statements; desligando, a API
    # funciona nas duas portas do pooler.
    # connect_timeout=10: sem internet, a API desiste em 10 segundos com
    # uma mensagem, em vez de ficar parada sem dizer nada.
    engine = create_engine(URL, pool_pre_ping=True, connect_args={"prepare_threshold": None, "connect_timeout": 10})
else:
    engine = create_engine(URL)
SessaoBanco = sessionmaker(engine)


class Base(DeclarativeBase):
    pass


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(120), unique=True)
    senha_hash: Mapped[str] = mapped_column(String(100))
    # Numero da sessao atual. Vai dentro do token e sobe a cada logout:
    # um token com numero antigo deixa de valer na hora (ver autenticacao.py).
    sessao: Mapped[int] = mapped_column(default=0)


class Caso(Base):
    __tablename__ = "casos"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Como a equipe reconhece o caso: numero da notificacao, prontuario...
    identificador: Mapped[str] = mapped_column(String(40))

    # Como o sistema reconhece o PACIENTE em notificacoes diferentes: um
    # codigo calculado do nome e da data de nascimento (ver paciente.py).
    # O nome e a data de nascimento nao sao gravados, so este codigo (RNF02).
    codigo_paciente: Mapped[str | None] = mapped_column(String(64), index=True)

    # Colunas usadas pelos filtros e pela ordenacao da lista (RF12). Ficam
    # fora do JSON e com indice para a lista nao precisar ler tudo.
    data_notificacao: Mapped[date] = mapped_column(index=True)
    municipio_codigo: Mapped[str | None] = mapped_column(String(6), index=True)
    municipio_nome: Mapped[str | None] = mapped_column(String(80))
    uf: Mapped[str | None] = mapped_column(String(2))
    probabilidade: Mapped[float] = mapped_column(index=True)
    faixa: Mapped[str] = mapped_column(String(20), index=True)
    percentil: Mapped[int]

    # O formulario como foi enviado e a resposta completa do modelo
    # (fatores, avisos...). Guardar a resposta, em vez de recalcular,
    # garante que o detalhe mostre exatamente o que apareceu no cadastro,
    # mesmo depois de um retreino (RF13 e RNF09).
    dados: Mapped[dict] = mapped_column(JSON)
    resultado: Mapped[dict] = mapped_column(JSON)

    # Rastreabilidade (RNF09): quando, por quem e com qual versao do modelo
    versao_modelo: Mapped[str] = mapped_column(String(20))
    criado_em: Mapped[datetime]
    criado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    criado_por: Mapped[Usuario] = relationship()


class Configuracao(Base):
    """Pares nome/valor do proprio sistema. Hoje guarda uma coisa so: o resumo da chave do paciente."""

    __tablename__ = "configuracao"

    nome: Mapped[str] = mapped_column(String(40), primary_key=True)
    valor: Mapped[str] = mapped_column(String(200))


def conferir_chave_paciente():
    """Barra quem tenta usar o banco com uma SIRA_CHAVE_PACIENTE diferente da que ele ja usa.

    O Supabase e um banco so para o grupo inteiro, e cada computador roda
    a sua copia da API com o seu api/.env. Se dois computadores tiverem
    chaves diferentes, o mesmo paciente ganha um codigo em cada um, e o
    sistema deixa de reconhecer que e a mesma pessoa. Nada quebra na tela:
    o erro passa despercebido. Por isso o primeiro computador grava o
    resumo da chave dele, e a API dos outros se recusa a subir se o resumo
    nao bater, com uma mensagem que diz o que fazer.
    """
    with SessaoBanco() as sessao:
        gravada = sessao.get(Configuracao, "impressao_chave_paciente")
        if gravada is None:
            sessao.add(Configuracao(nome="impressao_chave_paciente", valor=impressao_da_chave()))
            sessao.commit()
        elif gravada.valor != impressao_da_chave():
            raise RuntimeError(
                "A SIRA_CHAVE_PACIENTE deste computador nao e a que este banco usa. "
                "Peca o arquivo api/.env a quem configurou o banco e use a chave dele."
            )


def criar_tabelas():
    Base.metadata.create_all(engine)
    if engine.dialect.name == "postgresql":
        # No Supabase, toda tabela do schema public ganha uma API REST
        # automatica, que qualquer um com a chave publica do projeto consegue
        # chamar. Sem isto, os casos (dados de saude) ficariam abertos por
        # ela (RNF01, RNF02). Ligar o RLS sem nenhuma politica fecha essa
        # porta. A nossa API nao e afetada: ela conecta como dona das
        # tabelas, e a dona nao passa pelo RLS.
        with engine.begin() as conexao:
            for tabela in Base.metadata.tables:
                conexao.execute(text(f"alter table {tabela} enable row level security"))


def abrir_sessao():
    """Usado pelas rotas (Depends): uma sessao do banco por requisicao, fechada no fim."""
    with SessaoBanco() as sessao:
        yield sessao
