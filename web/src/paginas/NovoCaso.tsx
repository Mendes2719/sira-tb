// Cadastro de caso (RF10).
//
// O formulario e montado a partir de /campos: tipos, opcoes e quais sao
// obrigatorios vem da API. Esta tela so decide a ARRUMACAO, agrupando os
// campos em secoes como a ficha de notificacao. Campo novo que a API
// passe a mandar e nao esteja em nenhuma secao cai em "Outros campos",
// em vez de sumir.
//
// Ao salvar, a API calcula o risco, grava o caso e devolve tudo; a tela de
// resultado abre com essa resposta, sem buscar de novo (RF11).
//
// Segunda versao (09/11, pedido do Gui: mais moderna e mais legivel):
// secoes numeradas com o que falta em cada uma, um indice ao lado que leva
// ao campo, vulnerabilidades em linhas (nome a esquerda, Sim/Nao/Ignorado a
// direita), contador com - e + nos contatos e o intervalo entre diagnostico
// e tratamento calculado enquanto se preenche.

import { useMemo, useRef, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import {
  Check,
  CircleAlert,
  HeartPulse,
  IdCard,
  Info,
  LoaderCircle,
  LockKeyhole,
  MapPin,
  ShieldAlert,
  Stethoscope,
  UserRound,
  Users,
} from "lucide-react";
import { api, ErroApi, type Municipio } from "../api";
import { BuscaMunicipio } from "../componentes/BuscaMunicipio";
import { CampoData } from "../componentes/CampoData";
import { CampoFormulario, CampoRotulado, descricoes } from "../componentes/CampoFormulario";
import { useCampos } from "../dados";
import { rotulo } from "../formatar";

const SECOES = [
  {
    // campos proprios da tela, nao do modelo: o numero do caso e o nome e a
    // data de nascimento, que viram o codigo do paciente (ver api/paciente.py)
    titulo: "Identificação",
    descricao: "Nome, nascimento e número do caso",
    Icone: IdCard,
    campos: [] as string[],
    identificacao: true,
  },
  {
    titulo: "Notificação",
    descricao: "Datas e residência",
    Icone: MapPin,
    campos: ["data_notificacao", "data_diagnostico", "data_inicio_tratamento", "municipio_residencia"],
  },
  {
    titulo: "Paciente",
    descricao: "Idade, sexo, raça/cor e escolaridade",
    Icone: UserRound,
    campos: ["idade", "sexo", "raca_cor", "escolaridade"],
  },
  {
    titulo: "Clínica e exames",
    descricao: "Entrada, forma clínica e exames",
    Icone: Stethoscope,
    campos: ["tipo_entrada", "forma_clinica", "baciloscopia_escarro", "cultura_escarro", "teste_molecular", "sorologia_hiv", "raio_x_torax"],
  },
  {
    titulo: "Vulnerabilidades",
    descricao: "Sem resposta fica Ignorado",
    Icone: HeartPulse,
    campos: ["usa_alcool", "usa_drogas", "tabagista", "tem_doenca_mental", "situacao_de_rua", "privado_liberdade", "imigrante"],
    linhas: true,
  },
  {
    titulo: "Contatos",
    descricao: "Pessoas próximas identificadas",
    Icone: Users,
    campos: ["qtd_contatos"],
  },
];

// Nomes mais curtos que a descricao da API, onde ajuda
const TITULOS: Record<string, string> = {
  municipio_residencia: "Município de residência",
  qtd_contatos: "Contatos identificados",
  data_inicio_tratamento: "Início do tratamento",
};

const DICAS: Record<string, string> = {
  municipio_residencia: "Digite e escolha na lista.",
  imigrante: "Conta nas vulnerabilidades, não no modelo.",
};

const SUFIXOS: Record<string, string> = { idade: "anos" };
const COM_BOTOES = new Set(["qtd_contatos"]);
const LIMITES: Record<string, [number, number]> = { idade: [0, 120], qtd_contatos: [0, 200] };

const DICA_IDENTIFICADOR = "Nº da notificação ou do prontuário.";
// RNF02: dizer na tela o que acontece com o nome, e nao so na documentacao
const DICA_NOME = "Como no documento. Não fica gravado.";
const DICA_NASCIMENTO = "Separa homônimos e calcula a idade.";
const IDENTIFICACAO = ["identificador", "paciente_nome", "paciente_nascimento"];

/** Idade completa em `dia` de quem nasceu em `nascimento` (datas AAAA-MM-DD) */
function idadeEm(nascimento: string, dia: string) {
  const [an, mn, dn] = nascimento.split("-").map(Number);
  const [ad, md, dd] = dia.split("-").map(Number);
  if (!an || !ad) return null;
  const idade = ad - an - (md < mn || (md === mn && dd < dn) ? 1 : 0);
  return idade >= 0 && idade <= 120 ? idade : null;
}

const hojeIso = () => new Date().toISOString().slice(0, 10);

/**
 * O que dizer sob "Inicio do tratamento". O modelo usa os dias entre o
 * diagnostico e o inicio, e trata como erro de registro o que ficar fora de
 * -30 a 365 dias (mesma regra do tratamento dos dados, em prever.py). Quem
 * preenche ve a conta na hora e e avisado antes de salvar.
 */
function intervaloDoTratamento(diagnostico?: string, inicio?: string): { dica?: string; aviso?: string } {
  if (!diagnostico || !inicio) {
    return {};
  }
  const dias = Math.round((Date.parse(inicio) - Date.parse(diagnostico)) / 86_400_000);
  if (dias < -30 || dias > 365) {
    return { aviso: `${Math.abs(dias)} dias ${dias < 0 ? "antes" : "depois"} do diagnóstico. O modelo vai ignorar.` };
  }
  if (dias === 0) return { dica: "No mesmo dia do diagnóstico." };
  return { dica: `${Math.abs(dias)} ${Math.abs(dias) === 1 ? "dia" : "dias"} ${dias < 0 ? "antes" : "depois"} do diagnóstico.` };
}

export function NovoCaso() {
  const camposApi = useCampos();
  const navegar = useNavigate();
  const formulario = useRef<HTMLFormElement>(null);

  const [identificador, setIdentificador] = useState("");
  const [nomePaciente, setNomePaciente] = useState("");
  const [nascimento, setNascimento] = useState("");
  // a idade e preenchida pela data de nascimento ate a pessoa mexer nela a mao
  const [idadeEditada, setIdadeEditada] = useState(false);
  const [valores, setValores] = useState<Record<string, string>>({});
  const [municipio, setMunicipio] = useState<Municipio | null>(null);
  const [erros, setErros] = useState<Record<string, string>>({});
  const [erroGeral, setErroGeral] = useState("");
  const [enviando, setEnviando] = useState(false);

  const secoes = useMemo(() => {
    if (!camposApi) return [];
    const usados = new Set(SECOES.flatMap((s) => s.campos));
    const outros = Object.keys(camposApi).filter((n) => !usados.has(n));
    const lista = SECOES.map((s) => ({ ...s, campos: s.campos.filter((n) => n in camposApi) }));
    if (outros.length) {
      lista.push({ titulo: "Outros campos", descricao: "", Icone: Info, campos: outros, identificacao: false });
    }
    return lista;
  }, [camposApi]);

  if (!camposApi) {
    return (
      <div className="carregando">
        <LoaderCircle className="girando" aria-hidden /> Carregando o formulário…
      </div>
    );
  }
  const campos = camposApi; // daqui para baixo os campos ja chegaram

  const PROPRIOS: Record<string, string> = {
    identificador,
    paciente_nome: nomePaciente,
    paciente_nascimento: nascimento,
  };
  const preenchido = (nome: string) =>
    nome in PROPRIOS
      ? PROPRIOS[nome].trim() !== ""
      : nome === "municipio_residencia"
        ? municipio !== null
        : (valores[nome] ?? "").trim() !== "";

  const titulo = (nome: string) => TITULOS[nome] ?? rotulo(campos[nome]?.descricao ?? nome);
  const obrigatorios = [...IDENTIFICACAO, ...Object.keys(campos).filter((n) => campos[n].obrigatorio)];
  const idadeAutomatica = !idadeEditada && nascimento !== "" && valores.idade !== undefined && valores.idade !== "";
  const faltando = obrigatorios.filter((n) => !preenchido(n));
  const opcionaisVazios = Object.keys(campos).filter((n) => !campos[n].obrigatorio && !preenchido(n)).length;
  const intervalo = intervaloDoTratamento(valores.data_diagnostico, valores.data_inicio_tratamento);

  /** Situacao de uma secao: o que falta dos obrigatorios, ou quantos opcionais foram marcados */
  function situacao(nomes: string[], identificacao: boolean) {
    const exigidos = (identificacao ? [...IDENTIFICACAO, ...nomes] : nomes).filter(
      (n) => IDENTIFICACAO.includes(n) || campos[n].obrigatorio,
    );
    const pendentes = exigidos.filter((n) => !preenchido(n));
    if (exigidos.length) {
      return {
        completa: pendentes.length === 0,
        texto: pendentes.length === 0 ? "Completa" : `${pendentes.length} ${pendentes.length === 1 ? "pendente" : "pendentes"}`,
        pendentes,
      };
    }
    const feitos = nomes.filter(preenchido).length;
    return {
      completa: feitos === nomes.length,
      texto: feitos ? `${feitos} de ${nomes.length}` : "Opcional",
      pendentes: [] as string[],
    };
  }

  function limparErro(nome: string) {
    if (erros[nome]) setErros(({ [nome]: _, ...resto }) => resto);
  }

  function mudar(nome: string, valor: string) {
    setValores((v) => {
      const novo = { ...v, [nome]: valor };
      // mudou a data da notificacao: a idade (nesse dia) acompanha
      if (nome === "data_notificacao" && !idadeEditada && nascimento) {
        const idade = idadeEm(nascimento, valor || hojeIso());
        if (idade !== null) novo.idade = String(idade);
      }
      return novo;
    });
    if (nome === "idade") setIdadeEditada(valor !== "");
    limparErro(nome);
  }

  function mudarNascimento(valor: string) {
    setNascimento(valor);
    limparErro("paciente_nascimento");
    if (!idadeEditada && valor) {
      const idade = idadeEm(valor, valores.data_notificacao || hojeIso());
      if (idade !== null) {
        setValores((v) => ({ ...v, idade: String(idade) }));
        limparErro("idade");
      }
    }
  }

  function validar() {
    const novos: Record<string, string> = {};
    for (const nome of faltando) {
      novos[nome] = nome === "municipio_residencia" ? "Escolha na lista." : "Obrigatório.";
    }
    // nome completo: com uma palavra so, "Maria" de um caso viraria a mesma
    // "Maria" de outro caso, se nascidas no mesmo dia
    if (nomePaciente.trim() && nomePaciente.trim().split(/\s+/).length < 2) {
      novos.paciente_nome = "Inclua o sobrenome.";
    }
    if (nascimento) {
      const referencia = valores.data_notificacao || hojeIso();
      if (nascimento > referencia) novos.paciente_nascimento = "Depois da notificação.";
      else if (idadeEm(nascimento, referencia) === null) novos.paciente_nascimento = "Data inválida.";
    }
    for (const [nome, [min, max]] of Object.entries(LIMITES)) {
      const v = valores[nome];
      if (v && (!Number.isInteger(Number(v)) || Number(v) < min || Number(v) > max)) {
        novos[nome] = `De ${min} a ${max}.`;
      }
    }
    return novos;
  }

  function focarCampo(nome: string) {
    const alvo = formulario.current?.querySelector<HTMLElement>(`#campo-${nome}`);
    alvo?.focus({ preventScroll: true });
    alvo?.scrollIntoView({ block: "center", behavior: "smooth" });
  }

  function focarPrimeiroErro(nomes: string[]) {
    const primeiro = obrigatorios.concat(Object.keys(campos)).find((n) => nomes.includes(n));
    if (primeiro) focarCampo(primeiro);
  }

  /** Indice lateral: vai ao primeiro campo pendente da secao, ou ao topo dela */
  function irParaSecao(i: number, pendentes: string[]) {
    if (pendentes.length) focarCampo(pendentes[0]);
    else document.getElementById(`bloco-${i}`)?.scrollIntoView({ block: "start", behavior: "smooth" });
  }

  function montarCorpo() {
    const corpo: Record<string, unknown> = {
      identificador: identificador.trim(),
      paciente_nome: nomePaciente.trim(),
      paciente_nascimento: nascimento,
    };
    for (const [nome, campo] of Object.entries(campos)) {
      if (nome === "municipio_residencia") {
        if (municipio) corpo[nome] = municipio.codigo;
        continue;
      }
      const v = (valores[nome] ?? "").trim();
      if (v) corpo[nome] = campo.tipo === "numero" ? Number(v) : v; // vazio nao vai: e "ignorado"
    }
    return corpo;
  }

  async function aoEnviar(e: FormEvent) {
    e.preventDefault();
    setErroGeral("");
    const novos = validar();
    setErros(novos);
    if (Object.keys(novos).length) {
      focarPrimeiroErro(Object.keys(novos));
      return;
    }
    setEnviando(true);
    try {
      const caso = await api.criarCaso(montarCorpo());
      navegar(`/casos/${caso.id}`, { state: { caso, novo: true } });
    } catch (falha) {
      setEnviando(false);
      if (falha instanceof ErroApi && Array.isArray(falha.detalhe)) {
        // erro de validacao da API: aponta o campo (loc = ["body", "idade"])
        const daApi: Record<string, string> = {};
        for (const item of falha.detalhe) {
          const campo = String(item.loc[1]);
          daApi[campo] =
            campo === "paciente_nascimento"
              ? "Depois da notificação."
              : "Valor não aceito.";
        }
        setErros(daApi);
        setErroGeral("Confira os campos em vermelho.");
        focarPrimeiroErro(Object.keys(daApi));
      } else {
        setErroGeral(falha instanceof ErroApi ? rotulo(String(falha.detalhe)) : "Não foi possível salvar.");
      }
    }
  }

  const feitos = obrigatorios.length - faltando.length;

  return (
    <div className="entrar-tela">
      <header className="cabecalho">
        <div>
          <h1>Novo caso</h1>
          <p>
            Campos com <span className="obrigatorio">*</span> são obrigatórios.
          </p>
        </div>
      </header>

      <form ref={formulario} className="novo-caso" onSubmit={aoEnviar} noValidate>
        <div className="secoes">
          {secoes.map(({ titulo: tituloSecao, descricao, Icone, campos: nomes, identificacao, ...resto }, i) => {
            const estado = situacao(nomes, !!identificacao);
            const emLinhas = "linhas" in resto && resto.linhas;
            return (
              <section key={tituloSecao} id={`bloco-${i}`} className="cartao secao" aria-labelledby={`secao-${i}`}>
                <div className="secao-topo">
                  <span className="secao-numero" aria-hidden>
                    {i + 1}
                  </span>
                  <div className="secao-titulo">
                    <h2 id={`secao-${i}`}>
                      <Icone size={18} aria-hidden /> {tituloSecao}
                    </h2>
                    {descricao && <p>{descricao}</p>}
                  </div>
                  <span className={estado.completa ? "secao-estado completa" : "secao-estado"}>
                    {estado.completa && <Check size={14} strokeWidth={2.6} aria-hidden />}
                    {estado.texto}
                  </span>
                </div>

                <div className={emLinhas ? "secao-campos em-linhas" : "secao-campos"}>
                  {identificacao && (
                    <>
                      <CampoRotulado
                        id="campo-paciente_nome"
                        titulo="Nome completo do paciente"
                        obrigatorio
                        dica={DICA_NOME}
                        erro={erros.paciente_nome}
                      >
                        <div className="entrada-icone">
                          <LockKeyhole size={17} aria-hidden />
                          <input
                            id="campo-paciente_nome"
                            className="entrada"
                            maxLength={120}
                            autoComplete="off"
                            spellCheck={false}
                            value={nomePaciente}
                            onChange={(e) => {
                              setNomePaciente(e.target.value);
                              limparErro("paciente_nome");
                            }}
                            aria-required
                            aria-invalid={erros.paciente_nome ? true : undefined}
                            aria-describedby={descricoes("campo-paciente_nome", DICA_NOME, erros.paciente_nome)}
                          />
                        </div>
                      </CampoRotulado>

                      <CampoRotulado
                        id="campo-paciente_nascimento"
                        titulo="Data de nascimento"
                        obrigatorio
                        dica={DICA_NASCIMENTO}
                        erro={erros.paciente_nascimento}
                      >
                        <CampoData
                          id="campo-paciente_nascimento"
                          max={hojeIso()}
                          valor={nascimento}
                          aoMudar={mudarNascimento}
                          obrigatorio
                          invalido={!!erros.paciente_nascimento}
                          descritoPor={descricoes(
                            "campo-paciente_nascimento",
                            DICA_NASCIMENTO,
                            erros.paciente_nascimento,
                          )}
                        />
                      </CampoRotulado>

                      <CampoRotulado
                        id="campo-identificador"
                        titulo="Identificador do caso"
                        obrigatorio
                        dica={DICA_IDENTIFICADOR}
                        erro={erros.identificador}
                      >
                        <input
                          id="campo-identificador"
                          className="entrada"
                          maxLength={40}
                          placeholder="Ex.: 2026-0091"
                          value={identificador}
                          onChange={(e) => {
                            setIdentificador(e.target.value);
                            limparErro("identificador");
                          }}
                          aria-required
                          aria-invalid={erros.identificador ? true : undefined}
                          aria-describedby={descricoes("campo-identificador", DICA_IDENTIFICADOR, erros.identificador)}
                        />
                      </CampoRotulado>
                    </>
                  )}

                  {nomes.map((nome) =>
                    nome === "municipio_residencia" ? (
                      <CampoRotulado
                        key={nome}
                        id={`campo-${nome}`}
                        titulo={titulo(nome)}
                        obrigatorio={campos[nome].obrigatorio}
                        dica={DICAS[nome]}
                        erro={erros[nome]}
                      >
                        <BuscaMunicipio
                          id={`campo-${nome}`}
                          valor={municipio}
                          aoMudar={(m) => {
                            setMunicipio(m);
                            if (m && erros[nome]) setErros(({ [nome]: _, ...r }) => r);
                          }}
                          invalido={!!erros[nome]}
                          obrigatorio={campos[nome].obrigatorio}
                          descritoPor={descricoes(`campo-${nome}`, DICAS[nome], erros[nome])}
                        />
                      </CampoRotulado>
                    ) : (
                      <CampoFormulario
                        key={nome}
                        nome={nome}
                        campo={campos[nome]}
                        titulo={titulo(nome)}
                        dica={
                          nome === "data_inicio_tratamento"
                            ? intervalo.dica
                            : nome === "idade" && idadeAutomatica
                              ? "Calculada pelo nascimento."
                              : DICAS[nome]
                        }
                        aviso={nome === "data_inicio_tratamento" ? intervalo.aviso : undefined}
                        valor={valores[nome] ?? ""}
                        erro={erros[nome]}
                        aoMudar={(v) => mudar(nome, v)}
                        variante={emLinhas ? "linha" : "padrao"}
                        sufixo={SUFIXOS[nome]}
                        botoes={COM_BOTOES.has(nome)}
                      />
                    ),
                  )}
                </div>
              </section>
            );
          })}
        </div>

        <aside className="resumo-envio" aria-label="Resumo do preenchimento">
          <div className="cartao">
            <div className="progresso-topo">
              <span>Obrigatórios</span>
              <strong className="numero">
                {feitos}
                <small> de {obrigatorios.length}</small>
              </strong>
            </div>
            <div
              className="progresso"
              role="progressbar"
              aria-label="Campos obrigatórios preenchidos"
              aria-valuemin={0}
              aria-valuemax={obrigatorios.length}
              aria-valuenow={feitos}
            >
              <i style={{ width: `${(feitos / obrigatorios.length) * 100}%` }} />
            </div>

            <nav className="indice" aria-label="Seções do formulário">
              <ol>
                {secoes.map((s, i) => {
                  const estado = situacao(s.campos, !!s.identificacao);
                  return (
                    <li key={s.titulo}>
                      <button
                        type="button"
                        className={estado.completa ? "completa" : undefined}
                        onClick={() => irParaSecao(i, estado.pendentes)}
                        aria-label={`${s.titulo}: ${estado.texto}`}
                      >
                        <span className="indice-numero" aria-hidden>
                          {estado.completa ? <Check size={14} strokeWidth={2.8} /> : i + 1}
                        </span>
                        <span className="indice-titulo">{s.titulo}</span>
                        <span className="indice-estado">{estado.texto}</span>
                      </button>
                    </li>
                  );
                })}
              </ol>
            </nav>

            {opcionaisVazios > 0 && (
              <p className="nota-ignorados">
                <ShieldAlert size={16} aria-hidden />
                <span>
                  {opcionaisVazios} {opcionaisVazios === 1 ? "campo" : "campos"} como Ignorado. Ficha incompleta eleva
                  o risco.
                </span>
              </p>
            )}

            {erroGeral && (
              <div className="alerta alerta-erro" role="alert">
                <CircleAlert size={18} aria-hidden /> {erroGeral}
              </div>
            )}

            <button type="submit" className="botao botao-primario botao-largo" disabled={enviando}>
              {enviando && <LoaderCircle size={18} className="girando" aria-hidden />}
              {enviando ? "Calculando…" : "Calcular risco e salvar"}
            </button>
          </div>
        </aside>
      </form>
    </div>
  );
}
