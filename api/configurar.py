"""
Prepara o banco de dados. Quem chama e o iniciar.py, a cada vez que o
sistema sobe; da para rodar sozinho tambem:  python api/configurar.py

O que faz:
  1. Se nao existe api/.env, pergunta qual banco usar e cria o arquivo.
       Supabase do grupo: pede so a senha do banco (o endereco ja esta
       aqui, em SUPABASE_DO_GRUPO) e testa a conexao antes de gravar.
       Banco local: um SQLite em api/sira.db, so neste computador.
  2. Cria as tabelas que faltarem e confere a chave do paciente.
  3. Se o banco nao tem nenhum usuario, cria o de demonstracao
     (demo@sira.tb / sira2026) e 60 casos ficticios.

O api/.env tem a senha do banco e as chaves do sistema. O do grupo vai no
repositorio, de proposito (12/11): repositorio privado, projeto temporario,
e o grupo queria clonar e rodar sem configurar nada. Com ele, o iniciar.py
nem pergunta nada; as perguntas daqui so aparecem sem api/.env, por exemplo
quando alguem o apaga para usar um banco local.

Lapide: ate 12/11 o api/.env ficava fora do Git e cada computador recebia
o arquivo por mensagem privada.

Sem terminal para perguntar (rodando dentro de outro programa, por
exemplo), escolhe o banco local.
"""

import getpass
import os
import secrets
import subprocess
import sys
from datetime import date
from pathlib import Path
from urllib.parse import quote

from sqlalchemy import create_engine, inspect, text

from paciente import impressao_da_chave

PASTA = Path(__file__).resolve().parent
ENV = PASTA / ".env"
SQLITE = PASTA / "sira.db"

# O Supabase do grupo, pelo "Session pooler". Nao ha segredo aqui: a senha
# entra na hora, no lugar de {senha}.
#
# Por que o pooler, e nao a conexao direta (db.kbywisojtivinvjaaorn.supabase.co):
# medido em 12/11, a conexao direta deste projeto so tem endereco IPv6 (o DNS
# nao devolve nenhum IPv4), e muita rede de casa e de faculdade so tem IPv4.
# Nela, a API simplesmente nao conecta. O pooler tem IPv4 e funciona em
# qualquer rede. O host certo (aws-0, na regiao us-east-2) foi achado
# testando: os outros respondem "tenant/user not found".
#
# E por que montar o endereco aqui, em vez de pedir para colar: na primeira
# configuracao, achar o endereco certo no painel do Supabase levou tres
# tentativas (um pedaco do endereco, o endereco da API REST e, por fim, a
# conexao direta). A senha e a unica coisa que so a pessoa sabe.
SUPABASE_DO_GRUPO = ("postgresql://postgres.kbywisojtivinvjaaorn:{senha}"
                     "@aws-0-us-east-2.pooler.supabase.com:5432/postgres")


def driver(url: str) -> str:
    """O endereco como o Supabase mostra (postgresql://) com o driver que o SQLAlchemy usa."""
    for prefixo in ("postgresql://", "postgres://"):
        if url.startswith(prefixo):
            return "postgresql+psycopg://" + url[len(prefixo):]
    return url


def motor(url: str):
    if url.startswith("postgresql"):
        return create_engine(driver(url), connect_args={"prepare_threshold": None, "connect_timeout": 10})
    return create_engine(url)


PAUSADO = ("O Supabase não achou o projeto. No plano grátis ele pausa depois de 7 dias sem uso: "
           "entre em supabase.com, abra o projeto e clique em Restore project (leva alguns minutos). "
           "Depois rode o iniciar de novo.")


def explicar(erro: Exception) -> str:
    """Traduz os erros de conexao mais comuns. A senha nunca aparece nas mensagens do driver."""
    texto = str(getattr(erro, "orig", erro))
    for pista, explicacao in [
        ("password authentication failed", "Senha errada."),
        # O pooler responde "tenant/user ... not found" quando o projeto esta
        # pausado: medido em 21/11, depois de 8 dias sem uso, com o mesmo
        # endereco que funcionava em 12/11. O endereco do grupo ja esta no
        # codigo, entao a causa mais provavel e a pausa, nao um erro de copia.
        ("tenant/user", PAUSADO),
        ("Tenant or user not found", PAUSADO),
        ("could not translate host name", "Não encontrei o servidor: confira o endereço e a internet."),
        ("getaddrinfo", "Não encontrei o servidor: confira o endereço e a internet."),
        ("timeout", "O servidor não respondeu: confira a internet (algumas redes bloqueiam a porta 5432)."),
        ("Network is unreachable", "Rede sem acesso a este endereço. Use o Session pooler, não a conexão direta."),
    ]:
        if pista.lower() in texto.lower():
            return explicacao
    return texto.strip().splitlines()[-1][:300]


def ler_banco(url: str):
    """(resumo da chave gravado no banco, se o banco ja tem casos). Banco vazio da (None, False)."""
    with motor(url).connect() as conexao:
        tabelas = inspect(conexao).get_table_names()
        impressao = None
        if "configuracao" in tabelas:
            impressao = conexao.execute(
                text("select valor from configuracao where nome = 'impressao_chave_paciente'")).scalar()
        tem_casos = "casos" in tabelas and conexao.execute(text("select count(*) from casos")).scalar() > 0
    return impressao, tem_casos


def perguntar_supabase() -> str:
    print()
    print("Digite a senha do banco do Supabase do grupo (ela não aparece enquanto digita).")
    print("Para usar outro projeto do Supabase, cole o endereço dele no lugar da senha.")
    while True:
        resposta = getpass.getpass("Senha: ").strip()
        if not resposta:
            return ""
        if resposta.startswith(("postgresql://", "postgres://")):
            url = resposta.strip('"').strip("'")
            if "[YOUR-PASSWORD]" in url:
                senha = getpass.getpass("Senha desse banco: ")
                url = url.replace("[YOUR-PASSWORD]", quote(senha, safe=""))
        else:
            # quote: senha com @ # / % quebraria o endereco; assim ela vai como texto
            url = SUPABASE_DO_GRUPO.format(senha=quote(resposta, safe=""))
        print("  Testando a conexão...")
        try:
            ler_banco(url)
        except Exception as erro:
            print(f"  Não conectou. {explicar(erro)} Tente de novo, ou Enter vazio para voltar.")
            continue
        print("  Conectou.")
        return url


def escolher_banco() -> str:
    """O DATABASE_URL do novo api/.env: o endereco do Supabase, ou vazio para o SQLite local."""
    if not sys.stdin.isatty():
        print("Sem api/.env e sem terminal para perguntar: usando o banco local (api/sira.db).")
        return ""
    print()
    print("Primeira vez neste computador. Qual banco o SIRA-TB vai usar?")
    print()
    print("  1  Supabase do grupo   o banco compartilhado (pede a senha do banco)")
    print("  2  Banco local         só neste computador, com casos fictícios")
    print()
    print("Se alguém do grupo te mandou o arquivo .env, feche esta janela, coloque o")
    print("arquivo em api/.env e rode o iniciar de novo: assim nada é perguntado.")
    print()
    while True:
        try:
            escolha = input("Escolha 1 ou 2 [1]: ").strip() or "1"
        except EOFError:
            # O isatty acima nao basta no Windows: medido em 12/11, a entrada
            # vinda do NUL (o "< /dev/null" do Git Bash) diz que e terminal,
            # e o input recebe fim de arquivo. Sem resposta, vale o local.
            print("\nSem resposta do terminal: usando o banco local (api/sira.db).")
            return ""
        if escolha == "2":
            return ""
        if escolha == "1":
            url = perguntar_supabase()
            if url:
                return url
            print()
        else:
            print("  Digite 1 ou 2.")


def pedir_chave(impressao: str) -> str:
    """O banco ja tem dono: a chave do paciente tem de ser a mesma de quem o configurou."""
    print()
    print("Este banco já foi configurado em outro computador. Para os códigos de paciente")
    print("baterem, use a mesma SIRA_CHAVE_PACIENTE (está no api/.env de quem configurou).")
    while True:
        chave = getpass.getpass("SIRA_CHAVE_PACIENTE (não aparece enquanto digita): ").strip()
        os.environ["SIRA_CHAVE_PACIENTE"] = chave
        if impressao_da_chave() == impressao:
            return chave
        print("  Não é a chave deste banco. Tente de novo (Ctrl+C para sair).")


def criar_env():
    url = escolher_banco()
    impressao, tem_casos = ler_banco(url or f"sqlite:///{SQLITE}")
    if impressao:
        chave = pedir_chave(impressao)
    elif tem_casos:
        # casos sem resumo gravado vem de antes deste arquivo existir, quando
        # a API rodava sem .env, com a chave de desenvolvimento (vazio = ela)
        chave = ""
    else:
        chave = secrets.token_urlsafe(48)

    onde = "o Supabase do grupo" if url else "o banco local (api/sira.db)"
    ENV.write_text(
        f"# Criado pelo iniciar em {date.today():%d/%m/%Y}, apontando para {onde}.\n"
        "# Se este arquivo substituiu o do grupo (o que vem no repositorio), nao faca\n"
        "# commit dele; git restore api/.env traz o do grupo de volta.\n"
        "# O que cada linha quer dizer esta em api/.env.exemplo.\n"
        f"DATABASE_URL={url}\n"
        f"SIRA_SEGREDO={secrets.token_urlsafe(48)}\n"
        f"SIRA_CHAVE_PACIENTE={chave}\n",
        encoding="utf-8",
    )
    print(f"Configuração gravada em api/.env ({onde}).")


def preparar_banco():
    # So agora: banco.py le o api/.env ao ser importado
    from sqlalchemy import func, select
    from sqlalchemy.exc import OperationalError

    from banco import SessaoBanco, Usuario, conferir_chave_paciente, criar_tabelas, engine

    onde = "Supabase" if engine.dialect.name == "postgresql" else "banco local (api/sira.db)"
    try:
        criar_tabelas()
        conferir_chave_paciente()
        with SessaoBanco() as sessao:
            usuarios = sessao.scalar(select(func.count()).select_from(Usuario))
    except OperationalError as erro:
        sys.exit(f"\nNão consegui conectar ao banco do api/.env. {explicar(erro)}\n"
                 "Para configurar de novo, apague o arquivo api/.env e rode o iniciar.")
    except RuntimeError as erro:
        sys.exit(f"\n{erro}")
    print(f"Banco: {onde}.")

    if usuarios == 0:
        print("Banco vazio: criando o usuário de demonstração e 60 casos fictícios...")
        subprocess.run([sys.executable, str(PASTA / "popular_demo.py"), "60"], cwd=PASTA, check=True)


if __name__ == "__main__":
    # Cada linha sai na hora. Sem isto, com a saida indo para um arquivo, as
    # mensagens daqui ficavam presas e saiam depois das do popular_demo.py.
    sys.stdout.reconfigure(line_buffering=True)
    try:
        if not ENV.exists():
            criar_env()
        preparar_banco()
    except (KeyboardInterrupt, EOFError):
        # depois de gravado o api/.env (durante a criacao dos casos, por exemplo) ele fica
        sys.exit("\nCancelado." if ENV.exists() else "\nCancelado. Nada foi gravado no api/.env.")
