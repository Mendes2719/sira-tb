"""
Sobe o SIRA-TB com um comando so. Na raiz do projeto:

    Windows        dois cliques em iniciar.bat (ou iniciar.bat no terminal)
    Mac e Linux    ./iniciar.sh
    qualquer um    python iniciar.py

Na primeira vez instala tudo, o que leva alguns minutos; nas seguintes so
confere o que mudou e sobe em segundos. No fim mostra o link do sistema e
abre o navegador. Para parar, Ctrl+C.

Precisa ter instalado antes: Python 3.11 ou mais novo e Node.js 20.19 ou
mais novo. O resto este arquivo instala.

As etapas, e cada uma se pula sozinha quando ja esta feita:
  1. Python: cria o ambiente .venv e instala o requirements.txt
  2. Telas: instala as bibliotecas do front e gera a versao de producao (web/dist)
  3. Banco: api/configurar.py (na primeira vez pergunta qual banco usar)
  4. Servidor: api/servidor.py, com as telas e a API num endereco so

Opcoes:  --porta 8000      porta preferida (se estiver ocupada, usa a proxima livre)
         --sem-navegador   so mostra o link, sem abrir o navegador

Este arquivo usa so a biblioteca padrao do Python de proposito: ele roda
ANTES de as bibliotecas do projeto existirem, e e ele que as instala.
"""

import argparse
import hashlib
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
WEB = RAIZ / "web"
VENV = RAIZ / ".venv"
PYTHON_VENV = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

PYTHON_MINIMO = (3, 11)
NODE_MINIMO = (20, 19)  # o minimo do Vite 8


def etapa(numero, texto):
    print(f"\n[{numero}/4] {texto}", flush=True)


def parar(mensagem):
    print(f"\n{mensagem}\n", flush=True)
    sys.exit(1)


def rodar(comando, **opcoes):
    """Roda um comando mostrando a saida dele; se falhar, para tudo."""
    resultado = subprocess.run(comando, cwd=opcoes.pop("cwd", RAIZ), **opcoes)
    if resultado.returncode != 0:
        parar(f"O comando falhou: {' '.join(map(str, comando))}\nA mensagem de erro está logo acima.")


def resumo(*arquivos):
    """Um resumo do conteudo dos arquivos: muda se qualquer um deles mudar."""
    h = hashlib.sha256()
    for arquivo in arquivos:
        h.update(arquivo.read_bytes())
    return h.hexdigest()


def ja_feito(marca: Path, valor: str) -> bool:
    return marca.exists() and marca.read_text(encoding="utf-8") == valor


# ---------------------------------------------------------------------------
# 1. Python
# ---------------------------------------------------------------------------

def preparar_python():
    etapa(1, "Python e bibliotecas")
    if sys.version_info < PYTHON_MINIMO:
        parar(f"Este Python é o {sys.version.split()[0]}; o SIRA-TB precisa do 3.11 ou mais novo.\n"
              "Baixe o 3.12 em https://www.python.org/downloads/")

    if not PYTHON_VENV.exists():
        print("Criando o ambiente .venv...")
        rodar([sys.executable, "-m", "venv", str(VENV)])

    # A marca guarda o resumo do requirements.txt instalado: so reinstala se ele mudar
    marca = VENV / "sira-requisitos.txt"
    requisitos = resumo(RAIZ / "requirements.txt")
    if ja_feito(marca, requisitos):
        print("Bibliotecas em dia.")
        return
    print("Instalando as bibliotecas (na primeira vez demora alguns minutos)...")
    rodar([PYTHON_VENV, "-m", "pip", "install", "--disable-pip-version-check", "-r", "requirements.txt"])
    marca.write_text(requisitos, encoding="utf-8")


# ---------------------------------------------------------------------------
# 2. Telas
# ---------------------------------------------------------------------------

def versao_do_node(node):
    texto = subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip()
    return tuple(int(parte) for parte in texto.lstrip("v").split(".")[:2])


def preparar_telas():
    etapa(2, "Telas (front)")
    node, npm = shutil.which("node"), shutil.which("npm")
    if not node or not npm:
        parar("Node.js não encontrado. Instale a versão LTS em https://nodejs.org/ e rode de novo.")
    if versao_do_node(node) < NODE_MINIMO:
        parar(f"Este Node.js é antigo; o SIRA-TB precisa do {NODE_MINIMO[0]}.{NODE_MINIMO[1]} ou mais novo.\n"
              "Baixe a versão LTS em https://nodejs.org/")

    marca = WEB / "node_modules" / ".sira-instalado"
    trava = resumo(WEB / "package-lock.json")
    reinstalou = False
    if not ja_feito(marca, trava):
        print("Instalando as bibliotecas do front...")
        # npm ci, e nao npm install: instala exatamente o que esta no package-lock.json
        rodar([npm, "ci", "--no-audit", "--no-fund"], cwd=WEB)
        marca.write_text(trava, encoding="utf-8")
        reinstalou = True

    # Gera de novo so se algum arquivo do front for mais novo que a ultima versao gerada
    gerada = WEB / "dist" / "index.html"
    fontes = [*(WEB / "src").rglob("*"), *(WEB / "public").rglob("*"),
              *(WEB / nome for nome in ("index.html", "package.json", "vite.config.ts", "tsconfig.json"))]
    mais_nova = max(f.stat().st_mtime for f in fontes if f.is_file())
    if reinstalou or not gerada.exists() or mais_nova > gerada.stat().st_mtime:
        print("Gerando a versão de produção das telas...")
        rodar([npm, "run", "build"], cwd=WEB)
    else:
        print("Telas em dia.")


# ---------------------------------------------------------------------------
# 3. Banco e 4. Servidor
# ---------------------------------------------------------------------------

def preparar_banco():
    etapa(3, "Banco de dados")
    rodar([PYTHON_VENV, "api/configurar.py"])


def porta_livre(preferida):
    for porta in range(preferida, preferida + 20):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", porta))
                return porta
            except OSError:
                continue
    parar(f"Nenhuma porta livre entre {preferida} e {preferida + 19}.")


def subir_servidor(porta_preferida, abrir_navegador):
    etapa(4, "Servidor")
    porta = porta_livre(porta_preferida)
    # 127.0.0.1: o sistema so atende este computador, nao a rede toda
    servidor = subprocess.Popen(
        [PYTHON_VENV, "-m", "uvicorn", "servidor:app", "--app-dir", "api",
         "--host", "127.0.0.1", "--port", str(porta), "--log-level", "warning"],
        cwd=RAIZ,
    )
    endereco = f"http://localhost:{porta}"

    # Espera a API responder: ela carrega o modelo e conecta ao banco antes
    for _ in range(180):
        if servidor.poll() is not None:
            parar("O servidor parou ao subir. A mensagem de erro está logo acima.")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/saude", timeout=1):
                break
        except OSError:
            time.sleep(0.5)
    else:
        servidor.terminate()
        parar("O servidor não respondeu em 90 segundos.")

    linha = "-" * 52
    print(f"\n  {linha}")
    print(f"   SIRA-TB rodando em   {endereco}")
    print("   Entre com            demo@sira.tb  /  sira2026")
    print("   Para parar           Ctrl+C nesta janela")
    print(f"  {linha}\n", flush=True)
    if abrir_navegador:
        webbrowser.open(endereco)

    try:
        servidor.wait()
    except KeyboardInterrupt:
        servidor.terminate()
        servidor.wait()
        print("\nSIRA-TB parado.")


def main():
    # errors="replace": acento num terminal que nao seja UTF-8 vira "?", em vez de derrubar o script.
    # line_buffering: cada linha sai na hora; com a saida indo para um arquivo, "Instalando..."
    # aparecia depois do que o npm imprimia (visto no teste de 12/11).
    sys.stdout.reconfigure(errors="replace", line_buffering=True)
    opcoes = argparse.ArgumentParser(description="Sobe o SIRA-TB.")
    opcoes.add_argument("--porta", type=int, default=8000)
    opcoes.add_argument("--sem-navegador", action="store_true")
    args = opcoes.parse_args()

    print("SIRA-TB: preparando tudo para rodar.")
    preparar_python()
    preparar_telas()
    preparar_banco()
    subir_servidor(args.porta, not args.sem_navegador)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nCancelado.")
