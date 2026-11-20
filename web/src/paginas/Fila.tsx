// Fila de prioridade: a lista priorizada (RF12) com os indicadores e
// graficos de apoio (RF14).
//
// Os filtros moram no endereco da pagina (?faixa=Alto&municipio=350950...),
// entao uma fila filtrada pode ser recarregada, guardada ou enviada a um
// colega. A API devolve os casos ja filtrados e em ordem; indicadores e
// graficos sao calculados da MESMA lista que aparece na tabela, e por isso
// sempre conferem com ela.

import { useEffect, useMemo, useState, type CSSProperties } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Activity,
  CircleAlert,
  ClipboardPlus,
  FunnelX,
  HandHeart,
  LoaderCircle,
  Minus,
  Plus,
  TriangleAlert,
  UserRoundSearch,
  Users,
} from "lucide-react";
import { api, ErroApi, type CasoLinha, type Filtros } from "../api";
import { BuscaMunicipio } from "../componentes/BuscaMunicipio";
import { BuscaPaciente } from "../componentes/BuscaPaciente";
import { CampoData } from "../componentes/CampoData";
import { FaixaSelo } from "../componentes/Faixa";
import { classeFaixa, cor, corFaixa, data, FAIXAS, inteiro, pct, rotulo, valorDoFator } from "../formatar";

const MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];

// Cobertura de TDO no pais: 30,4% dos casos novos de TB pulmonar em 2021 e
// 33,3% em 2024 (boletins epidemiologicos de tuberculose do Ministerio da
// Saude, mar. 2023 e mar. 2026). 30% e o ponto de partida, mas cada equipe
// ajusta a sua. Guardado so neste navegador.
const CHAVE_CAPACIDADE = "sira.capacidade";

function lerCapacidade() {
  try {
    const v = Number(localStorage.getItem(CHAVE_CAPACIDADE));
    return v >= 5 && v <= 100 ? v : 30;
  } catch {
    return 30;
  }
}

export function Fila() {
  const navegar = useNavigate();
  const [params, setParams] = useSearchParams();
  const [casos, setCasos] = useState<CasoLinha[] | null>(null);
  const [erro, setErro] = useState("");
  const [capacidade, setCapacidade] = useState(lerCapacidade);
  const [buscandoPaciente, setBuscandoPaciente] = useState(false);

  const filtros: Filtros = {
    faixa: params.getAll("faixa"),
    inicio: params.get("inicio") ?? undefined,
    fim: params.get("fim") ?? undefined,
    municipio: params.get("municipio") ?? undefined,
  };
  const temFiltro = filtros.faixa.length > 0 || !!filtros.inicio || !!filtros.fim || !!filtros.municipio;
  const chave = params.toString();

  useEffect(() => {
    let cancelado = false;
    setErro("");
    api
      .listarCasos(filtros)
      .then((r) => !cancelado && setCasos(r))
      .catch((e) => !cancelado && setErro(e instanceof ErroApi ? rotulo(String(e.detalhe)) : "Não foi possível carregar a fila."));
    return () => {
      cancelado = true;
    };
    // a lista depende so do endereco: quando um filtro muda, a chave muda
  }, [chave]);

  function alterar(mudanca: (p: URLSearchParams) => void) {
    const novo = new URLSearchParams(params);
    mudanca(novo);
    setParams(novo, { replace: true });
  }

  function alternarFaixa(faixa: string) {
    alterar((p) => {
      const atuais = p.getAll("faixa");
      p.delete("faixa");
      const proximas = atuais.includes(faixa) ? atuais.filter((f) => f !== faixa) : [...atuais, faixa];
      proximas.forEach((f) => p.append("faixa", f));
    });
  }

  function mudarData(nome: "inicio" | "fim", valor: string) {
    alterar((p) => (valor ? p.set(nome, valor) : p.delete(nome)));
  }

  function limparFiltros() {
    setParams(new URLSearchParams(), { replace: true });
  }

  function mudarCapacidade(valor: number) {
    const v = Math.min(100, Math.max(5, valor));
    setCapacidade(v);
    try {
      localStorage.setItem(CHAVE_CAPACIDADE, String(v));
    } catch {
      /* sem armazenamento: vale so ate recarregar */
    }
  }

  const resumo = useMemo(() => (casos ? resumir(casos, capacidade) : null), [casos, capacidade]);

  return (
    <div className="entrar-tela">
      <header className="cabecalho">
        <div>
          <h1>Fila de prioridade</h1>
          <p>Do maior para o menor risco. Os primeiros são candidatos ao TDO.</p>
        </div>
        <div className="cabecalho-acoes">
          <button
            type="button"
            className="botao botao-secundario"
            onClick={() => setBuscandoPaciente((b) => !b)}
            aria-expanded={buscandoPaciente}
          >
            <UserRoundSearch size={18} aria-hidden /> Buscar paciente
          </button>
          <Link to="/novo" className="botao botao-primario">
            <ClipboardPlus size={18} aria-hidden /> Novo caso
          </Link>
        </div>
      </header>

      {buscandoPaciente && <BuscaPaciente aoFechar={() => setBuscandoPaciente(false)} />}

      <section className="filtros" aria-label="Filtros da fila">
        <div className="filtro-grupo">
          <span className="filtro-rotulo" id="rotulo-faixas">
            Faixa
          </span>
          <div className="filtro-faixas" role="group" aria-labelledby="rotulo-faixas">
            {FAIXAS.map((f) => (
              <button
                key={f}
                type="button"
                className={`filtro-faixa ${classeFaixa(f)}`}
                aria-pressed={filtros.faixa.includes(f)}
                onClick={() => alternarFaixa(f)}
              >
                {f}
              </button>
            ))}
          </div>
        </div>

        <div className="filtro-grupo">
          <span className="filtro-rotulo">Notificação</span>
          <div className="filtro-periodo">
            <CampoData
              id="filtro-inicio"
              compacto
              rotulo="Notificação a partir de"
              valor={filtros.inicio ?? ""}
              max={filtros.fim}
              aoMudar={(v) => mudarData("inicio", v)}
            />
            <span aria-hidden>até</span>
            <CampoData
              id="filtro-fim"
              compacto
              rotulo="Notificação até"
              valor={filtros.fim ?? ""}
              min={filtros.inicio}
              aoMudar={(v) => mudarData("fim", v)}
            />
          </div>
        </div>

        <div className="filtro-grupo filtro-municipio">
          <label className="filtro-rotulo" htmlFor="filtro-municipio">
            Município
          </label>
          <BuscaMunicipio
            id="filtro-municipio"
            placeholder="Todos os municípios"
            valor={
              filtros.municipio
                ? { codigo: filtros.municipio, nome: params.get("mn") ?? filtros.municipio, uf: params.get("muf") ?? "" }
                : null
            }
            aoMudar={(m) =>
              alterar((p) => {
                if (m) {
                  p.set("municipio", m.codigo);
                  p.set("mn", m.nome);
                  p.set("muf", m.uf);
                } else {
                  ["municipio", "mn", "muf"].forEach((k) => p.delete(k));
                }
              })
            }
          />
        </div>

        {temFiltro && (
          <button type="button" className="botao botao-fantasma filtro-limpar" onClick={limparFiltros}>
            <FunnelX size={17} aria-hidden /> Limpar filtros
          </button>
        )}
      </section>

      {erro && (
        <div className="alerta alerta-erro" role="alert">
          <CircleAlert size={18} aria-hidden /> {erro}
        </div>
      )}

      {!casos && !erro && (
        <div className="carregando">
          <LoaderCircle className="girando" aria-hidden /> Carregando a fila…
        </div>
      )}

      {casos && resumo && (
        <>
          <section className="indicadores" aria-label="Indicadores da fila">
            <article className="cartao indicador">
              <div className="indicador-topo">
                <Users size={17} aria-hidden />
                Casos na fila
              </div>
              <strong className="indicador-numero numero">{inteiro(resumo.total)}</strong>
              <p className="indicador-sub">
                {resumo.total
                  ? `notificados de ${data(resumo.primeiraData)} a ${data(resumo.ultimaData)}`
                  : "nenhum caso com estes filtros"}
              </p>
            </article>

            {/* 11/11: este indicador era o unico em cartao escuro. O Murilo
                apontou: "do nada mudar o padrao das cores dos blocos". Os
                quatro agora sao iguais; ver a lapide em paginas.css. */}
            <article className="cartao indicador">
              <div className="indicador-topo">
                <TriangleAlert size={17} aria-hidden />
                Alto e Muito alto
              </div>
              <strong className="indicador-numero numero">{inteiro(resumo.altos)}</strong>
              <p className="indicador-sub">{resumo.total ? `${pct(resumo.altos / resumo.total)} da fila` : "—"}</p>
            </article>

            <article className="cartao indicador">
              <div className="indicador-topo">
                <Activity size={17} aria-hidden />
                Probabilidade média
              </div>
              <strong className="indicador-numero numero">{resumo.total ? pct(resumo.media) : "—"}</strong>
              <p className="indicador-sub">
                {resumo.total ? `cerca de ${inteiro(Math.round(resumo.esperados))} abandonos esperados` : "—"}
              </p>
            </article>

            <article className="cartao indicador indicador-tdo">
              <div className="indicador-topo">
                <HandHeart size={17} aria-hidden />
                <label htmlFor="capacidade">Capacidade de TDO</label>
                <span className="tdo-percentual numero">{capacidade}%</span>
              </div>
              <strong className="indicador-numero numero">
                {inteiro(resumo.priorizados)} <small>{resumo.priorizados === 1 ? "paciente" : "pacientes"}</small>
              </strong>
              <div className="controle-capacidade">
                <button
                  type="button"
                  onClick={() => mudarCapacidade(capacidade - 5)}
                  disabled={capacidade <= 5}
                  aria-label="Diminuir capacidade"
                >
                  <Minus size={16} aria-hidden />
                </button>
                <input
                  id="capacidade"
                  type="range"
                  className="deslizante"
                  min={5}
                  max={100}
                  step={5}
                  value={capacidade}
                  onChange={(e) => mudarCapacidade(Number(e.target.value))}
                  aria-valuetext={`${capacidade}% da fila`}
                  // quanto do trilho fica preenchido; o CSS pinta ate esse ponto
                  style={{ "--preenchido": `${((capacidade - 5) / 95) * 100}%` } as CSSProperties}
                />
                <button
                  type="button"
                  onClick={() => mudarCapacidade(capacidade + 5)}
                  disabled={capacidade >= 100}
                  aria-label="Aumentar capacidade"
                >
                  <Plus size={16} aria-hidden />
                </button>
              </div>
              <p className="indicador-sub">
                {resumo.total ? `com ${pct(resumo.cobertura)} dos abandonos esperados` : "—"}
              </p>
            </article>
          </section>

          {resumo.total > 0 && <Graficos casos={casos} />}

          <section className="cartao tabela-cartao">
            <div className="cartao-titulo">
              <div>
                <h2>Fila priorizada</h2>
                <p>
                  {inteiro(resumo.total)} {resumo.total === 1 ? "caso" : "casos"} ·{" "}
                  {inteiro(resumo.priorizados)} {resumo.priorizados === 1 ? "cabe" : "cabem"} no TDO
                </p>
              </div>
              <span className="legenda-tdo">
                <i aria-hidden /> Prioridade para TDO
              </span>
            </div>

            {resumo.total === 0 ? (
              <div className="vazio">
                {temFiltro ? (
                  <>
                    <p>Nenhum caso com esses filtros.</p>
                    <button className="botao botao-secundario" onClick={limparFiltros}>
                      Limpar filtros
                    </button>
                  </>
                ) : (
                  <>
                    <p>Nenhum caso cadastrado ainda.</p>
                    <Link to="/novo" className="botao botao-primario">
                      <ClipboardPlus size={18} aria-hidden /> Cadastrar o primeiro caso
                    </Link>
                  </>
                )}
              </div>
            ) : (
              <div className="tabela-rolagem">
                <table className="tabela">
                  <thead>
                    <tr>
                      <th scope="col" className="col-pos">
                        #
                      </th>
                      <th scope="col">Caso</th>
                      <th scope="col">Notificação</th>
                      <th scope="col">Município</th>
                      <th scope="col" className="col-fator">
                        Principal fator de risco
                      </th>
                      <th scope="col" className="col-prob">
                        Probabilidade
                      </th>
                      <th scope="col">Faixa</th>
                    </tr>
                  </thead>
                  <tbody>
                    {casos.map((c, i) => {
                      const tdo = i < resumo.priorizados;
                      return (
                        <FilaLinha
                          key={c.id}
                          caso={c}
                          posicao={i + 1}
                          tdo={tdo}
                          corte={i === resumo.priorizados - 1 && resumo.priorizados < resumo.total}
                          abrir={() => navegar(`/casos/${c.id}`)}
                        />
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}

function FilaLinha({
  caso,
  posicao,
  tdo,
  corte,
  abrir,
}: {
  caso: CasoLinha;
  posicao: number;
  tdo: boolean;
  corte: boolean;
  abrir: () => void;
}) {
  const fator = caso.fator_principal;
  return (
    <>
      <tr className={tdo ? "linha-tdo" : undefined} onClick={abrir}>
        <td className="col-pos">
          <span className="posicao numero" title={tdo ? "Cabe na capacidade de TDO" : undefined}>
            {posicao}
          </span>
        </td>
        <td>
          {/* o link e o que o teclado alcanca; o clique na linha inteira e atalho do mouse */}
          <div className="caso-id-bloco">
            <Link to={`/casos/${caso.id}`} className="caso-id" onClick={(e) => e.stopPropagation()}>
              {caso.identificador}
            </Link>
            {caso.paciente && <span className="codigo-paciente pequeno">{caso.paciente}</span>}
          </div>
        </td>
        <td className="numero">{data(caso.data_notificacao)}</td>
        <td>
          {caso.municipio ? (
            <>
              {caso.municipio} <span className="uf">{caso.uf}</span>
            </>
          ) : (
            caso.municipio_codigo ?? "—"
          )}
        </td>
        <td className="col-fator">
          {fator ? (
            <span title={`${rotulo(fator.fator)}: ${valorDoFator(fator, caso.municipio)}`}>
              {rotulo(fator.fator)}: <strong>{valorDoFator(fator, caso.municipio)}</strong>
            </span>
          ) : (
            "—"
          )}
        </td>
        <td className="col-prob">
          <div className={`barra-prob cor-${classeFaixa(caso.faixa)}`}>
            <span className="numero">{pct(caso.probabilidade)}</span>
            <div className="barra-trilho" aria-hidden>
              <i style={{ width: `${Math.max(caso.probabilidade * 100, 2)}%` }} />
            </div>
          </div>
        </td>
        <td>
          <FaixaSelo faixa={caso.faixa} />
        </td>
      </tr>
      {corte && (
        <tr className="linha-corte">
          <td colSpan={7}>
            <span>
              <HandHeart size={15} aria-hidden /> Limite do TDO
            </span>
          </td>
        </tr>
      )}
    </>
  );
}

function resumir(casos: CasoLinha[], capacidade: number) {
  const total = casos.length;
  const soma = casos.reduce((s, c) => s + c.probabilidade, 0);
  const priorizados = total ? Math.max(1, Math.ceil((total * capacidade) / 100)) : 0;
  // A soma das probabilidades e o numero esperado de abandonos: o modelo e
  // calibrado (em cada faixa, previsto e observado diferem menos de 1 p.p.).
  // A parte dessa soma que cai nos primeiros da fila e quanto do abandono
  // esperado a capacidade de TDO alcanca.
  const somaPriorizados = casos.slice(0, priorizados).reduce((s, c) => s + c.probabilidade, 0);
  const datas = casos.map((c) => c.data_notificacao).sort();
  return {
    total,
    altos: casos.filter((c) => c.faixa === "Alto" || c.faixa === "Muito alto").length,
    media: total ? soma / total : 0,
    esperados: soma,
    priorizados,
    cobertura: soma ? somaPriorizados / soma : 0,
    primeiraData: datas[0] ?? "",
    ultimaData: datas[datas.length - 1] ?? "",
  };
}

function Graficos({ casos }: { casos: CasoLinha[] }) {
  const porFaixa = FAIXAS.map((faixa) => ({
    faixa,
    casos: casos.filter((c) => c.faixa === faixa).length,
  }));

  const meses = new Map<string, Record<string, number>>();
  for (const c of casos) {
    const mes = c.data_notificacao.slice(0, 7);
    const linha = meses.get(mes) ?? Object.fromEntries(FAIXAS.map((f) => [f, 0]));
    linha[c.faixa] = (linha[c.faixa] ?? 0) + 1;
    meses.set(mes, linha);
  }
  const porMes = [...meses.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([mes, contagem]) => {
      const [ano, m] = mes.split("-");
      return { mes: `${MESES[Number(m) - 1]}/${ano.slice(2)}`, ...contagem };
    });

  const eixo = { fontSize: 12, fill: cor("texto-3") };
  const grade = cor("borda");
  const dica = {
    contentStyle: {
      borderRadius: 12,
      border: `1px solid ${grade}`,
      boxShadow: "0 10px 28px -14px rgb(15 31 30 / .25)",
      fontSize: 13,
    },
    cursor: { fill: cor("superficie-3") },
  };

  return (
    <section className="graficos">
      <article className="cartao">
        <div className="cartao-titulo">
          <div>
            <h2>Distribuição por faixa</h2>
            <p>Casos da fila em cada faixa de risco</p>
          </div>
        </div>
        <ResponsiveContainer width="100%" height={230}>
          <BarChart data={porFaixa} layout="vertical" margin={{ left: 8, right: 36, top: 4, bottom: 4 }}>
            <CartesianGrid horizontal={false} stroke={grade} />
            <XAxis type="number" allowDecimals={false} tick={eixo} axisLine={false} tickLine={false} />
            <YAxis type="category" dataKey="faixa" width={84} tick={eixo} axisLine={false} tickLine={false} />
            <Tooltip {...dica} formatter={(v) => [v, "Casos"]} />
            <Bar
              dataKey="casos"
              radius={[0, 10, 10, 0]}
              barSize={26}
              label={{ position: "right", fontSize: 13, fontWeight: 650, fill: cor("texto") }}
            >
              {porFaixa.map((d) => (
                <Cell key={d.faixa} fill={corFaixa(d.faixa)} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </article>

      <article className="cartao">
        <div className="cartao-titulo">
          <div>
            <h2>Notificações por mês</h2>
            <p>Casos de cada mês, por faixa</p>
          </div>
        </div>
        <ResponsiveContainer width="100%" height={230}>
          <BarChart data={porMes} margin={{ left: -16, right: 8, top: 4, bottom: 4 }}>
            <CartesianGrid vertical={false} stroke={grade} />
            <XAxis dataKey="mes" tick={eixo} axisLine={false} tickLine={false} />
            <YAxis allowDecimals={false} tick={eixo} axisLine={false} tickLine={false} />
            <Tooltip {...dica} />
            {/* sem itemSorter a legenda sai em ordem alfabetica (Alto, Baixo...), e nao na ordem do risco */}
            <Legend
              iconType="circle"
              iconSize={9}
              wrapperStyle={{ fontSize: 13 }}
              itemSorter={(item) => FAIXAS.indexOf(String(item.value))}
            />
            {FAIXAS.map((f, i) => (
              <Bar
                key={f}
                dataKey={f}
                stackId="faixas"
                fill={corFaixa(f)}
                barSize={28}
                radius={i === FAIXAS.length - 1 ? [8, 8, 0, 0] : 0}
              />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </article>
    </section>
  );
}
