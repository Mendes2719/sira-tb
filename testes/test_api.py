"""
Testes da API: login, cadastro de caso, lista priorizada e detalhe.

Cada teste confere um criterio de aceitacao da documentacao (RF09 a RF13,
RNF01 e RNF09). Rodar a partir da raiz do projeto:
    python -m pytest testes
"""

import json
from datetime import date

import pytest
from sqlalchemy import text

from banco import SessaoBanco, conferir_chave_paciente
from conftest import entrar
from paciente import codigo_paciente, normalizar_nome


def caso(paciente, identificador, nome="Maria Aparecida da Silva", nascimento="1992-03-15", **mudancas):
    """Um caso para cadastrar: o paciente de exemplo com a identificacao."""
    return {**paciente, "identificador": identificador,
            "paciente_nome": nome, "paciente_nascimento": nascimento, **mudancas}


# --- RF09 e RNF01: autenticacao ---------------------------------------------

def test_rotas_de_casos_exigem_login(cliente, paciente):
    assert cliente.get("/casos").status_code == 401
    assert cliente.get("/casos/1").status_code == 401
    assert cliente.post("/casos", json=caso(paciente, "X")).status_code == 401
    assert cliente.post("/prever", json=paciente).status_code == 401
    assert cliente.get("/municipios", params={"busca": "campinas"}).status_code == 401


def test_rotas_do_formulario_sao_publicas(cliente):
    assert cliente.get("/saude").status_code == 200
    campos = cliente.get("/campos").json()
    assert len(campos) == 23
    assert sum(c["obrigatorio"] for c in campos.values()) == 9


def test_senha_errada_e_recusada(cliente):
    r = cliente.post("/auth/login", data={"username": "teste@sira.tb", "password": "errada"})
    assert r.status_code == 401
    assert r.json()["detail"] == "E-mail ou senha incorretos."


def test_logout_invalida_o_token(cliente):
    cabecalho = entrar(cliente)
    assert cliente.get("/auth/eu", headers=cabecalho).status_code == 200
    assert cliente.post("/auth/logout", headers=cabecalho).status_code == 204
    # o mesmo token, depois do logout, nao entra mais
    assert cliente.get("/auth/eu", headers=cabecalho).status_code == 401
    assert cliente.get("/casos", headers=cabecalho).status_code == 401


# --- RF10: cadastro ----------------------------------------------------------

def test_busca_de_municipio_pelo_nome(cliente, cabecalho):
    r = cliente.get("/municipios", params={"busca": "campinas"}, headers=cabecalho).json()
    assert r[0] == {"codigo": "350950", "nome": "Campinas", "uf": "SP"}
    # sem acento e em minusculas tambem acha
    r = cliente.get("/municipios", params={"busca": "sao paulo"}, headers=cabecalho).json()
    assert r[0]["nome"] == "São Paulo"


def test_campo_obrigatorio_faltando_nao_salva(cliente, cabecalho, paciente):
    sem_idade = caso(paciente, "SEM-IDADE")
    del sem_idade["idade"]
    r = cliente.post("/casos", json=sem_idade, headers=cabecalho)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "idade"]


def test_identificador_e_obrigatorio(cliente, cabecalho, paciente):
    r = cliente.post("/casos", json=caso(paciente, "   "), headers=cabecalho)
    assert r.status_code == 422


# --- RF11, RF13 e RNF09: resultado, detalhe e rastreabilidade ---------------

def test_cadastro_devolve_o_resultado_e_grava(cliente, cabecalho, paciente):
    r = cliente.post("/casos", json=caso(paciente, "NOT-001"), headers=cabecalho)
    assert r.status_code == 201, r.text
    salvo = r.json()
    # mesmo numero do README e do prever.py
    assert salvo["probabilidade"] == 0.6108
    assert salvo["faixa"] == "Muito alto"
    assert salvo["municipio"] == "Campinas" and salvo["uf"] == "SP"
    assert salvo["resultado"]["fatores"][0]["fator"] == "Tipo de entrada"
    # rastreabilidade: quem, quando e com qual versao do modelo
    assert salvo["criado_por"] == "Usuario de Teste"
    assert salvo["versao_modelo"] == "2.0"
    assert salvo["criado_em"]

    # o detalhe mostra o mesmo que apareceu no cadastro
    detalhe = cliente.get(f"/casos/{salvo['id']}", headers=cabecalho).json()
    assert detalhe["resultado"] == salvo["resultado"]
    assert detalhe["dados"] == salvo["dados"]


def test_caso_inexistente_da_404(cliente, cabecalho):
    assert cliente.get("/casos/999999", headers=cabecalho).status_code == 404


# --- RF12: lista priorizada e filtros ----------------------------------------

def test_lista_vem_do_maior_para_o_menor_risco_e_filtra(cliente, cabecalho, paciente):
    baixo = caso(paciente, "LISTA-BAIXO", tipo_entrada="Caso novo", usa_drogas="Nao",
                 usa_alcool="Nao", tabagista="Nao", municipio_residencia="355030",
                 data_notificacao="2026-03-10", data_diagnostico="2026-03-02",
                 data_inicio_tratamento="2026-03-10", idade=60, sexo="Feminino")
    alto = caso(paciente, "LISTA-ALTO")
    for c in (baixo, alto):
        assert cliente.post("/casos", json=c, headers=cabecalho).status_code == 201

    lista = cliente.get("/casos", headers=cabecalho).json()
    probabilidades = [c["probabilidade"] for c in lista]
    assert probabilidades == sorted(probabilidades, reverse=True)
    ids = [c["identificador"] for c in lista]
    assert ids.index("LISTA-ALTO") < ids.index("LISTA-BAIXO")

    # cada filtro sozinho
    so_sp = cliente.get("/casos", params={"municipio": "355030"}, headers=cabecalho).json()
    assert {c["identificador"] for c in so_sp} == {"LISTA-BAIXO"}
    marco = cliente.get("/casos", params={"inicio": "2026-03-01", "fim": "2026-03-31"},
                        headers=cabecalho).json()
    assert {c["identificador"] for c in marco} == {"LISTA-BAIXO"}
    muito_alto = cliente.get("/casos", params={"faixa": "Muito alto"}, headers=cabecalho).json()
    assert all(c["faixa"] == "Muito alto" for c in muito_alto) and muito_alto

    # filtros combinados: Muito alto em Sao Paulo nao tem ninguem
    nada = cliente.get("/casos", params={"faixa": "Muito alto", "municipio": "355030"},
                       headers=cabecalho).json()
    assert nada == []


# --- Codigo do paciente (RNF02: reconhecer a pessoa sem guardar o nome) ----

def test_nome_e_nascimento_nao_sao_gravados(cliente, cabecalho, paciente):
    r = cliente.post("/casos", json=caso(paciente, "LGPD-1", nome="Joana Teixeira Prado",
                                         nascimento="1987-06-21"), headers=cabecalho)
    assert r.status_code == 201, r.text
    # le a linha crua do banco, todas as colunas, e procura qualquer pedaco
    with SessaoBanco() as db:
        linha = db.execute(text("select * from casos where id = :id"), {"id": r.json()["id"]}).mappings().one()
    gravado = json.dumps(dict(linha), default=str).upper()
    for pedaco in ("JOANA", "TEIXEIRA", "PRADO", "1987-06-21"):
        assert pedaco not in gravado
    # e a resposta da API so traz a forma curta do codigo
    assert r.json()["paciente"].startswith("P-") and len(r.json()["paciente"]) == 11


def test_nome_escrito_de_outro_jeito_da_o_mesmo_codigo():
    assert normalizar_nome("  José  Antônio d'Ávila ") == "JOSE ANTONIO D AVILA"
    nascimento = date(1980, 1, 2)
    assert codigo_paciente("José Antônio Ribeiro", nascimento) == codigo_paciente("JOSE ANTONIO RIBEIRO", nascimento)


def test_mesmo_paciente_e_reconhecido_e_homonimo_nao(cliente, cabecalho, paciente):
    primeiro = cliente.post("/casos", json=caso(paciente, "HIST-1", nome="José Antônio Ribeiro",
                                                nascimento="1980-01-02"), headers=cabecalho).json()
    # a mesma pessoa, notificada de novo, com o nome digitado de outro jeito
    segundo = cliente.post("/casos", json=caso(paciente, "HIST-2", nome="  jose antonio RIBEIRO ",
                                               nascimento="1980-01-02", data_notificacao="2026-10-01"),
                           headers=cabecalho).json()
    assert segundo["paciente"] == primeiro["paciente"]
    assert [c["identificador"] for c in segundo["outros_casos"]] == ["HIST-1"]

    # mesmo nome, outra data de nascimento: outra pessoa
    homonimo = cliente.post("/casos", json=caso(paciente, "HIST-3", nome="José Antônio Ribeiro",
                                                nascimento="1995-05-05"), headers=cabecalho).json()
    assert homonimo["paciente"] != primeiro["paciente"]
    assert homonimo["outros_casos"] == []


def test_busca_por_nome_acha_os_casos_do_paciente(cliente, cabecalho, paciente):
    for i in (1, 2):
        cliente.post("/casos", json=caso(paciente, f"BUSCA-{i}", nome="Clara Nunes Bastos",
                                         nascimento="2001-11-30"), headers=cabecalho)
    cliente.post("/casos", json=caso(paciente, "BUSCA-OUTRA", nome="Clara Nunes Bastos",
                                     nascimento="2001-11-29"), headers=cabecalho)

    r = cliente.post("/casos/busca-paciente", json={"nome": "clara nunes bastos", "nascimento": "2001-11-30"},
                     headers=cabecalho)
    assert r.status_code == 200
    assert {c["identificador"] for c in r.json()} == {"BUSCA-1", "BUSCA-2"}
    # sem login, nada
    sem_login = cliente.post("/casos/busca-paciente", json={"nome": "clara nunes bastos", "nascimento": "2001-11-30"})
    assert sem_login.status_code == 401


def test_nascimento_depois_da_notificacao_e_recusado(cliente, cabecalho, paciente):
    r = cliente.post("/casos", json=caso(paciente, "NASC", nascimento="2027-01-01"), headers=cabecalho)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "paciente_nascimento"]


def test_linha_da_lista_traz_o_que_o_rf12_pede(cliente, cabecalho, paciente):
    cliente.post("/casos", json=caso(paciente, "LINHA"), headers=cabecalho)
    linha = next(c for c in cliente.get("/casos", headers=cabecalho).json()
                 if c["identificador"] == "LINHA")
    for campo in ("identificador", "data_notificacao", "municipio", "probabilidade", "faixa"):
        assert linha[campo] is not None
    assert linha["fator_principal"]["efeito"] == "aumenta"


def test_banco_recusa_outra_chave_de_paciente(cliente, monkeypatch):
    # O banco ja guardou o resumo da chave quando a API subiu. Um computador
    # com outra chave daria outro codigo ao mesmo paciente; ele e barrado.
    conferir_chave_paciente()  # a chave certa passa
    monkeypatch.setenv("SIRA_CHAVE_PACIENTE", "uma-chave-que-nao-e-a-do-banco")
    with pytest.raises(RuntimeError, match="SIRA_CHAVE_PACIENTE"):
        conferir_chave_paciente()
