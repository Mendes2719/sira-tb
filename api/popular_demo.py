"""
Popula o banco com um usuario e casos FICTICIOS, para demonstrar o sistema.

A partir da raiz do projeto:
    python api/popular_demo.py        cria 60 casos
    python api/popular_demo.py 200    cria 200
    python api/popular_demo.py 0      so a paciente do roteiro (abaixo), se faltar

Usuario de demonstracao: demo@sira.tb, senha sira2026.

Os pacientes sao inventados. Cada campo e sorteado com proporcoes
aproximadas das que aparecem nas notificacoes de tuberculose (maioria
masculina, caso novo, forma pulmonar...), e o municipio e sorteado com
peso pelo volume de casos do historico. Os nomes sao combinacoes ao acaso
de nomes e sobrenomes comuns. Nada disso vem de paciente real.

Alguns pacientes voltam com uma segunda notificacao (reingresso ou
recidiva), para a tela mostrar o historico do paciente.

A paciente do roteiro. Os nomes sorteados ninguem conhece, entao ninguem
consegue mostrar a busca de paciente com eles; e a fila nunca mostra nome
(o banco so guarda o codigo, ver paciente.py). Em 13/11 um colega rodou o
sistema no Supabase, procurou a paciente das telas do PDF e nao achou: ela
so existia no banco local de quem tirou as fotos. Agora ela fica em
demo_roteiro.json (Rita de Cassia Moura, 20/04/1990, tres notificacoes) e e
criada sempre que falta, em qualquer banco. Os casos sao identificados pelo
identificador, entao rodar de novo nao duplica nada.

O risco, por outro lado, e o de verdade: cada caso passa pela mesma rota
POST /casos que o formulario usa, com o mesmo modelo e as mesmas regras.
Por isso o script fala com a API pelo TestClient do FastAPI, como se
fosse um usuario preenchendo a ficha N vezes, em vez de gravar direto
no banco por outro caminho.
"""

import json
import random
import sys
import warnings
from datetime import date, timedelta
from pathlib import Path

# o TestClient avisa que vai trocar de biblioteca HTTP numa versao futura; nao afeta o uso
warnings.filterwarnings("ignore", message=".*httpx2.*")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select

from api import app, preditor
from autenticacao import gerar_hash
from banco import Caso, SessaoBanco, Usuario
from municipios import POR_CODIGO

EMAIL, SENHA = "demo@sira.tb", "sira2026"
QUANTIDADE = int(sys.argv[1]) if len(sys.argv) > 1 else 60

# Proporcoes aproximadas. None = campo deixado em branco (ignorado).
PESOS = {
    "sexo": {"Masculino": 70, "Feminino": 30},
    "raca_cor": {"Parda": 48, "Branca": 30, "Preta": 14, "Amarela": 1, "Indigena": 1, None: 6},
    "tipo_entrada": {"Caso novo": 80, "Recidiva": 6, "Reingresso apos abandono": 7,
                     "Transferencia": 5, "Nao sabe": 1, "Pos-obito": 1},
    "forma_clinica": {"Pulmonar": 85, "Extrapulmonar": 12, "Pulmonar + Extrapulmonar": 3},
    "baciloscopia_escarro": {"Positiva": 45, "Negativa": 20, "Nao realizada": 30, "Nao se aplica": 5},
    "cultura_escarro": {"Nao realizada": 60, "Positiva": 15, "Negativa": 10, "Em andamento": 15},
    "sorologia_hiv": {"Negativo": 80, "Positivo": 8, "Nao realizado": 8, "Em andamento": 4},
    "teste_molecular": {"Detectavel sensivel a rifampicina": 45, "Nao realizado": 33,
                        "Nao detectavel": 10, "Inconclusivo": 2,
                        "Detectavel resistente a rifampicina": 2, None: 8},
    "raio_x_torax": {"Suspeito": 75, "Normal": 5, "Nao realizado": 15, "Outra patologia": 2, None: 3},
}
# vulnerabilidades: chance de "Sim" (o resto se divide entre "Nao" e em branco)
SIM = {"usa_alcool": 18, "usa_drogas": 14, "tabagista": 25, "tem_doenca_mental": 3,
       "situacao_de_rua": 4, "privado_liberdade": 9, "imigrante": 1}


def sortear(pesos: dict):
    return random.choices(list(pesos), weights=list(pesos.values()))[0]


# Nomes inventados: um nome e dois sobrenomes comuns, sorteados ao acaso
NOMES = ["Ana", "Maria", "Francisca", "Antonia", "Adriana", "Juliana", "Marcia", "Fernanda", "Patricia",
         "Aline", "Jose", "Joao", "Antonio", "Francisco", "Carlos", "Paulo", "Pedro", "Lucas", "Luiz",
         "Marcos", "Gabriel", "Rafael", "Daniel", "Marcelo", "Bruno", "Eduardo", "Felipe", "Raimundo"]
SOBRENOMES = ["Silva", "Santos", "Oliveira", "Souza", "Rodrigues", "Ferreira", "Alves", "Pereira", "Lima",
              "Gomes", "Costa", "Ribeiro", "Martins", "Carvalho", "Almeida", "Lopes", "Soares", "Fernandes",
              "Vieira", "Barbosa", "Rocha", "Dias", "Nascimento", "Andrade", "Moreira", "Nunes", "Mendes"]


def nome_ficticio():
    return f"{random.choice(NOMES)} {' '.join(random.sample(SOBRENOMES, 2))}"


def idade_em(nascimento: date, dia: date):
    return dia.year - nascimento.year - ((dia.month, dia.day) < (nascimento.month, nascimento.day))


# municipios com nome conhecido, sorteados com peso pelo volume de casos
volume = preditor.meta["municipio"]["volume"]
codigos = [c for c in volume if c in POR_CODIGO]
pesos_municipio = [volume[c] for c in codigos]


def paciente_ficticio() -> dict:
    hoje = date.today()
    notificacao = hoje - timedelta(days=random.randint(0, 180))
    diagnostico = notificacao - timedelta(days=random.randint(0, 20))
    inicio = diagnostico + timedelta(days=random.randint(0, 12))
    escolaridade = preditor.campos["escolaridade"]["valores"]

    p = {
        "identificador": str(random.randint(1_000_000, 9_999_999)),  # como o n. da notificacao
        "data_notificacao": notificacao.isoformat(),
        "data_diagnostico": diagnostico.isoformat(),
        "data_inicio_tratamento": inicio.isoformat() if random.random() > 0.05 else None,
        "municipio_residencia": random.choices(codigos, weights=pesos_municipio)[0],
        "idade": int(min(85, max(15, random.gauss(38, 15)))),
        "escolaridade": random.choice(escolaridade) if random.random() > 0.25 else None,
        "qtd_contatos": random.choice([0, 1, 2, 2, 3, 3, 4, 5, 6]) if random.random() > 0.05 else None,
    }
    p.update({campo: sortear(pesos) for campo, pesos in PESOS.items()})

    # Na vida real as vulnerabilidades andam juntas (alcool, drogas, rua,
    # abandono anterior). Sorteadas cada uma por si, quase ninguem caia em
    # risco alto: na primeira versao, 60 casos deram so 10 em Alto e Muito
    # alto (17%), contra 32% no teste de 2023. Um quarto dos pacientes
    # recebe entao esse perfil, com as chances triplicadas.
    vulneravel = random.random() < 0.25
    for campo, chance in SIM.items():
        chance = min(60, chance * 3) if vulneravel else chance
        p[campo] = sortear({"Sim": chance, "Nao": 94 - chance, None: 6})
    if vulneravel and random.random() < 0.3:
        p["tipo_entrada"] = "Reingresso apos abandono"
    return {k: v for k, v in p.items() if v is not None}


with SessaoBanco() as db:
    if db.scalar(select(Usuario).where(Usuario.email == EMAIL)) is None:
        db.add(Usuario(nome="Equipe de Demonstração", email=EMAIL, senha_hash=gerar_hash(SENHA)))
        db.commit()

cliente = TestClient(app)
token = cliente.post("/auth/login", data={"username": EMAIL, "password": SENHA}).json()["access_token"]
cabecalho = {"Authorization": f"Bearer {token}"}

# As notificacoes vao da mais antiga para a mais recente, para que um
# paciente que volta (reingresso ou recidiva) tenha o caso anterior ja gravado.
pacientes = sorted((paciente_ficticio() for _ in range(QUANTIDADE)), key=lambda p: p["data_notificacao"])

faixas, voltaram = {}, 0
ja_notificados = []  # (nome, nascimento, data da notificacao)
for p in pacientes:
    notificacao = date.fromisoformat(p["data_notificacao"])
    anteriores = [a for a in ja_notificados if a[2] <= notificacao - timedelta(days=45)]
    if anteriores and random.random() < 0.15:
        # a mesma pessoa de um caso anterior, notificada de novo
        nome, nascimento, _ = random.choice(anteriores)
        p["tipo_entrada"] = random.choice(["Reingresso apos abandono", "Recidiva"])
        voltaram += 1
    else:
        nome = nome_ficticio()
        nascimento = notificacao - timedelta(days=int(p["idade"] * 365.25) + random.randint(0, 360))
    p["idade"] = idade_em(nascimento, notificacao)
    p["paciente_nome"], p["paciente_nascimento"] = nome, nascimento.isoformat()
    ja_notificados.append((nome, nascimento, notificacao))

    resposta = cliente.post("/casos", json=p, headers=cabecalho)
    resposta.raise_for_status()
    faixa = resposta.json()["faixa"]
    faixas[faixa] = faixas.get(faixa, 0) + 1

if QUANTIDADE:
    print(f"{QUANTIDADE} casos ficticios criados: {faixas}")
    print(f"{voltaram} deles sao de pacientes que ja tinham caso anterior")

# A paciente do roteiro, pela mesma rota do formulario, so com os casos que faltam
roteiro = json.loads((Path(__file__).resolve().parent / "demo_roteiro.json").read_text(encoding="utf-8"))
with SessaoBanco() as db:
    existentes = set(db.scalars(select(Caso.identificador).where(
        Caso.identificador.in_([c["identificador"] for c in roteiro["casos"]]))))
faltam = [c for c in roteiro["casos"] if c["identificador"] not in existentes]
for c in faltam:  # ja estao em ordem de notificacao: o historico se monta caso a caso
    corpo = {**c, "paciente_nome": roteiro["paciente_nome"], "paciente_nascimento": roteiro["paciente_nascimento"]}
    cliente.post("/casos", json=corpo, headers=cabecalho).raise_for_status()
if faltam:
    print(f"Paciente do roteiro: {roteiro['paciente_nome']}, {len(faltam)} caso(s) criado(s)")

print(f"Entre com {EMAIL} / {SENHA}")
