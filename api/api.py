"""
API do SIRA-TB.

Rodar:        python -m uvicorn api:app --app-dir api --reload   (a partir da raiz do projeto)
Documentacao: http://localhost:8000/docs  (da para testar tudo por la;
              para as rotas com login, clique em "Authorize" e entre)

Modelo (RF05 a RF08)
  GET  /saude        status e metricas do modelo carregado               publica
  GET  /campos       campos do formulario, valores aceitos, obrigatorios  publica
  POST /prever       risco de um paciente, sem gravar nada                com login
  POST /priorizar    varios pacientes, do maior para o menor risco        com login

Aplicacao web (RF09 a RF14), todas com login exceto o proprio login
  POST /auth/login   e-mail e senha -> token
  POST /auth/logout  encerra a sessao
  GET  /auth/eu      quem esta logado
  GET  /municipios   busca de municipio pelo nome
  POST /casos        cadastra um caso: preve, grava e devolve o resultado
  GET  /casos        lista priorizada, do maior para o menor risco, com filtros
  GET  /casos/{id}   detalhe de um caso, com os outros casos do mesmo paciente
  POST /casos/busca-paciente   casos de um paciente, pelo nome e nascimento

O esquema de entrada e montado a partir de modelo/metadados.json:
se o modelo for retreinado com outras categorias, a API acompanha
sem precisar mudar este arquivo.

Onde esta cada coisa:
  prever.py        o modelo: monta as variaveis e calcula risco e fatores
  banco.py         as tabelas (usuarios e casos) e a conexao
  autenticacao.py  hash da senha, token JWT e a verificacao do login
  municipios.py    a busca de municipio pelo nome
  paciente.py      o codigo do paciente (nome + nascimento -> HMAC), sem gravar o nome
"""

import os
from datetime import date, datetime
from typing import Annotated, Literal, Optional, Union

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, ConfigDict, StringConstraints, create_model
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from autenticacao import criar_token, senha_confere, usuario_atual
from banco import Caso, Usuario, abrir_sessao, conferir_chave_paciente, criar_tabelas
from municipios import POR_CODIGO, buscar
from paciente import codigo_curto, codigo_paciente
from prever import Preditor

preditor = Preditor()
criar_tabelas()
conferir_chave_paciente()

app = FastAPI(title="SIRA-TB",
              description="Risco de abandono do tratamento de tuberculose",
              version=preditor.meta["versao"])

# Quem pode chamar a API pelo navegador (RNF01). No desenvolvimento o front
# usa o proxy do Vite e nem passa por aqui; em producao, coloque o endereco
# do front em SIRA_ORIGENS (varios separados por virgula).
ORIGENS = (os.getenv("SIRA_ORIGENS") or "http://localhost:5173").split(",")
app.add_middleware(CORSMiddleware, allow_origins=ORIGENS, allow_methods=["*"], allow_headers=["*"])

# Rotas com esta dependencia so respondem a quem mandou um token valido
LOGIN = [Depends(usuario_atual)]


# ---------------------------------------------------------------------------
# Esquemas de entrada, montados a partir dos campos do modelo
# ---------------------------------------------------------------------------

TIPOS = {"data": date, "numero": float, "municipio": str, "escolaridade": Union[int, str]}

def _campo(info):
    t = Literal[tuple(info["valores"])] if info["tipo"] == "categoria" else TIPOS[info["tipo"]]
    # obrigatorio precisa vir preenchido; opcional aceita null = ignorado
    return (t, ...) if info["obrigatorio"] else (Optional[t], None)


CAMPOS = {nome: _campo(info) for nome, info in preditor.campos.items()}
SEM_EXTRAS = ConfigDict(extra="forbid")   # campo com nome errado vira erro, nao some calado

Paciente = create_model(
    "Paciente", __config__=SEM_EXTRAS,
    id=(Optional[str], None),                # identificador do caso; nao entra no modelo
    **CAMPOS,
)

# O caso cadastrado e o mesmo paciente, mais a identificacao: o numero do
# caso e o nome e a data de nascimento, que viram o codigo do paciente e nao
# sao gravados (ver paciente.py).
Identificador = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
NomePaciente = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]
NovoCaso = create_model(
    "NovoCaso", __config__=SEM_EXTRAS,
    identificador=(Identificador, ...),
    paciente_nome=(NomePaciente, ...),
    paciente_nascimento=(date, ...),
    **CAMPOS,
)
# o que e identificacao, e nao entra no modelo nem na coluna "dados"
IDENTIFICACAO = {"identificador", "paciente_nome", "paciente_nascimento"}


class BuscaPaciente(BaseModel):
    nome: NomePaciente
    nascimento: date


def _dados(p):
    return p.model_dump(exclude={"id"}, exclude_none=True)


# ---------------------------------------------------------------------------
# Modelo (RF05 a RF08)
# ---------------------------------------------------------------------------

@app.get("/saude")
def saude():
    m = preditor.meta
    return {"status": "ok", "versao": m["versao"], "treinado_em": m["treinado_em"],
            "anos_treino": m["anos_treino"], "metricas_teste_2023": m["metricas"],
            # onde comeca cada faixa (o medidor da tela de resultado desenha esses cortes)
            "cortes_faixas": m["faixas"],
            # previsto x observado em cada faixa no teste de 2023 (calibracao, RNF04)
            "faixas_teste_2023": m["faixas_teste"]}


@app.get("/campos")
def campos():
    return preditor.campos


@app.post("/prever", dependencies=LOGIN)
def prever(paciente: Paciente):
    try:
        return {"id": paciente.id, **preditor.prever(_dados(paciente))}
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@app.post("/priorizar", dependencies=LOGIN)
def priorizar(pacientes: list[Paciente]):
    try:
        resultados = preditor.prever_lote([_dados(p) for p in pacientes], n_fatores=3)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    for p, r in zip(pacientes, resultados):
        r["id"] = p.id
    return sorted(resultados, key=lambda r: -r["probabilidade"])


# ---------------------------------------------------------------------------
# Login (RF09)
# ---------------------------------------------------------------------------

def _usuario_json(u: Usuario):
    return {"id": u.id, "nome": u.nome, "email": u.email}


@app.post("/auth/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(abrir_sessao)):
    # o formulario padrao do OAuth2 chama o campo de "username"; aqui ele e o e-mail
    usuario = db.scalar(select(Usuario).where(Usuario.email == form.username.strip().lower()))
    if usuario is None or not senha_confere(form.password, usuario.senha_hash):
        # mesma mensagem nos dois casos, para nao revelar quais e-mails existem
        raise HTTPException(status_code=401, detail="E-mail ou senha incorretos.")
    return {"access_token": criar_token(usuario), "token_type": "bearer",
            "usuario": _usuario_json(usuario)}


@app.post("/auth/logout", status_code=204)
def logout(usuario: Usuario = Depends(usuario_atual), db: Session = Depends(abrir_sessao)):
    # o token atual carrega o numero de sessao antigo e passa a ser recusado
    usuario.sessao += 1
    db.commit()


@app.get("/auth/eu")
def eu(usuario: Usuario = Depends(usuario_atual)):
    return _usuario_json(usuario)


# ---------------------------------------------------------------------------
# Casos (RF10 a RF14)
# ---------------------------------------------------------------------------

@app.get("/municipios", dependencies=LOGIN)
def municipios(busca: str = ""):
    return buscar(busca)


def _linha(c: Caso):
    """O que aparece em cada linha da lista priorizada (RF12)."""
    # o fator que mais AUMENTOU o risco, para a equipe ver o motivo sem abrir o caso
    fator = next((f for f in c.resultado["fatores"] if f["efeito"] == "aumenta"), None)
    return {"id": c.id, "identificador": c.identificador,
            # so a forma curta do codigo sai da API; o codigo inteiro fica no banco
            "paciente": codigo_curto(c.codigo_paciente) if c.codigo_paciente else None,
            "data_notificacao": c.data_notificacao.isoformat(),
            "municipio_codigo": c.municipio_codigo, "municipio": c.municipio_nome, "uf": c.uf,
            "probabilidade": c.probabilidade, "faixa": c.faixa, "fator_principal": fator}


def _casos_do_paciente(db: Session, codigo: str):
    consulta = select(Caso).where(Caso.codigo_paciente == codigo).order_by(Caso.data_notificacao.desc())
    return list(db.scalars(consulta))


def _detalhe(c: Caso, db: Session):
    """O caso completo: dados informados, resultado e rastreabilidade (RF11, RF13, RNF09)."""
    # posicao na fila: quantos casos tem risco maior que este, mais um
    acima = db.scalar(select(func.count()).where(Caso.probabilidade > c.probabilidade))
    total = db.scalar(select(func.count()).select_from(Caso))
    # outros casos do mesmo paciente: um caso anterior e sinal de reingresso ou recidiva
    outros = [o for o in _casos_do_paciente(db, c.codigo_paciente) if o.id != c.id] if c.codigo_paciente else []
    return {**_linha(c), "percentil": c.percentil, "posicao": acima + 1, "total": total,
            "dados": c.dados, "resultado": c.resultado,
            "outros_casos": [_linha(o) for o in outros],
            "versao_modelo": c.versao_modelo, "criado_em": c.criado_em.isoformat(timespec="seconds"),
            "criado_por": c.criado_por.nome}


@app.post("/casos", status_code=201)
def cadastrar_caso(caso: NovoCaso, usuario: Usuario = Depends(usuario_atual),
                   db: Session = Depends(abrir_sessao)):
    # mode="json" deixa as datas como texto, pronto para gravar na coluna JSON.
    # A identificacao fica de fora: o nome e o nascimento nunca chegam ao banco.
    dados = caso.model_dump(mode="json", exclude=IDENTIFICACAO, exclude_none=True)
    notificacao = date.fromisoformat(dados["data_notificacao"])
    if caso.paciente_nascimento > notificacao:
        raise HTTPException(status_code=422, detail=[{
            "loc": ["body", "paciente_nascimento"], "type": "value_error",
            "msg": "A data de nascimento e depois da data da notificacao."}])
    try:
        resultado = preditor.prever(dados)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    codigo = dados.get("municipio_residencia")
    municipio = POR_CODIGO.get(codigo, {})
    registro = Caso(
        identificador=caso.identificador,
        codigo_paciente=codigo_paciente(caso.paciente_nome, caso.paciente_nascimento),
        data_notificacao=notificacao,
        municipio_codigo=codigo, municipio_nome=municipio.get("nome"), uf=municipio.get("uf"),
        probabilidade=resultado["probabilidade"], faixa=resultado["faixa"],
        percentil=resultado["percentil"],
        dados=dados, resultado=resultado,
        versao_modelo=preditor.meta["versao"], criado_em=datetime.now(), criado_por=usuario,
    )
    db.add(registro)
    db.commit()
    return _detalhe(registro, db)


@app.get("/casos", dependencies=LOGIN)
def listar_casos(faixa: list[str] = Query(default=[]),
                 inicio: Optional[date] = None, fim: Optional[date] = None,
                 municipio: Optional[str] = None,
                 db: Session = Depends(abrir_sessao)):
    # Os filtros se combinam: cada um que vier preenchido acrescenta uma condicao
    consulta = select(Caso).order_by(Caso.probabilidade.desc(), Caso.id)
    if faixa:
        consulta = consulta.where(Caso.faixa.in_(faixa))
    if inicio:
        consulta = consulta.where(Caso.data_notificacao >= inicio)
    if fim:
        consulta = consulta.where(Caso.data_notificacao <= fim)
    if municipio:
        consulta = consulta.where(Caso.municipio_codigo == municipio)
    return [_linha(c) for c in db.scalars(consulta)]


@app.get("/casos/{caso_id}", dependencies=LOGIN)
def detalhe_caso(caso_id: int, db: Session = Depends(abrir_sessao)):
    caso = db.get(Caso, caso_id)
    if caso is None:
        raise HTTPException(status_code=404, detail="Caso nao encontrado.")
    return _detalhe(caso, db)


# POST, e nao GET com ?nome=: o que vai no endereco fica gravado nos logs do
# servidor, e nome e nascimento nao podem aparecer em log (RNF02).
@app.post("/casos/busca-paciente", dependencies=LOGIN)
def buscar_paciente(busca: BuscaPaciente, db: Session = Depends(abrir_sessao)):
    """Todos os casos de um paciente, do mais recente para o mais antigo."""
    codigo = codigo_paciente(busca.nome, busca.nascimento)
    return [_linha(c) for c in _casos_do_paciente(db, codigo)]
