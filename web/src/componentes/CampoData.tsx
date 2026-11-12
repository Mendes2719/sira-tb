// Campo de data com calendario proprio.
//
// Substitui o <input type="date"> do navegador (09/11, pedido do Gui): o
// calendario nativo muda de cara em cada navegador, nao segue a paleta e,
// para uma data de nascimento, obriga a voltar decadas clicando mes a mes.
//
// Dois jeitos de preencher:
//   digitando "20041990": as barras entram sozinhas e vira 20/04/1990;
//   pelo calendario: o titulo ("Abril 1990") abre a escolha de ano e mes.
// Teclado no calendario: setas andam um dia ou uma semana, PageUp/PageDown
// trocam o mes (com Shift, o ano), Home/End vao ao inicio/fim da semana,
// Enter escolhe, Esc fecha.
//
// As datas circulam como texto "AAAA-MM-DD", igual ao que a API recebe. A
// conta de dias usa Date so por dentro, sempre na hora local, para o fuso
// nao trocar o dia.

import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { CalendarDays, ChevronLeft, ChevronRight } from "lucide-react";

const MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"];
const SEMANA = ["D", "S", "T", "Q", "Q", "S", "S"];
const SEMANA_NOMES = ["domingo", "segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado"];

interface Dia {
  a: number;
  m: number; // 0 a 11
  d: number;
}

const doisDigitos = (n: number) => String(n).padStart(2, "0");
const paraIso = ({ a, m, d }: Dia) => `${a}-${doisDigitos(m + 1)}-${doisDigitos(d)}`;
const diasNoMes = (a: number, m: number) => new Date(a, m + 1, 0).getDate();

function deIso(iso: string): Dia | null {
  const r = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  return r ? { a: +r[1], m: +r[2] - 1, d: +r[3] } : null;
}

function somarDias(dia: Dia, n: number): Dia {
  const dt = new Date(dia.a, dia.m, dia.d + n);
  return { a: dt.getFullYear(), m: dt.getMonth(), d: dt.getDate() };
}

function somarMeses(dia: Dia, n: number): Dia {
  const total = dia.a * 12 + dia.m + n;
  const a = Math.floor(total / 12);
  const m = total - a * 12;
  return { a, m, d: Math.min(dia.d, diasNoMes(a, m)) };
}

function hoje(): Dia {
  const t = new Date();
  return { a: t.getFullYear(), m: t.getMonth(), d: t.getDate() };
}

const diaDaSemana = (dia: Dia) => new Date(dia.a, dia.m, dia.d).getDay();
const mesmoDia = (x: Dia | null, y: Dia | null) => !!x && !!y && x.a === y.a && x.m === y.m && x.d === y.d;

/** "2026-09-10" -> "10/09/2026" */
function textoDe(iso: string) {
  const d = deIso(iso);
  return d ? `${doisDigitos(d.d)}/${doisDigitos(d.m + 1)}/${d.a}` : "";
}

/** So digitos, com as barras no lugar: "100920" -> "10/09/20" */
function mascarar(v: string) {
  const n = v.replace(/\D/g, "").slice(0, 8);
  return [n.slice(0, 2), n.slice(2, 4), n.slice(4)].filter(Boolean).join("/");
}

/** "10/09/2026" -> "2026-09-10"; data que nao existe -> null */
function lerTexto(t: string): string | null {
  const r = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(t);
  if (!r) return null;
  const dia = { d: +r[1], m: +r[2] - 1, a: +r[3] };
  if (dia.a < 1900 || dia.m < 0 || dia.m > 11 || dia.d < 1 || dia.d > diasNoMes(dia.a, dia.m)) return null;
  return paraIso(dia);
}

interface Props {
  id: string;
  valor: string; // "AAAA-MM-DD" ou ""
  aoMudar: (iso: string) => void;
  min?: string;
  max?: string;
  invalido?: boolean;
  descritoPor?: string;
  obrigatorio?: boolean;
  /** nome para leitor de tela quando nao ha <label> (filtros) */
  rotulo?: string;
  compacto?: boolean;
}

export function CampoData({ id, valor, aoMudar, min, max, invalido, descritoPor, obrigatorio, rotulo, compacto }: Props) {
  const [texto, setTexto] = useState(textoDe(valor));
  const [aberto, setAberto] = useState(false);
  const [vista, setVista] = useState<"dias" | "meses" | "anos">("dias");
  const [foco, setFoco] = useState<Dia>(() => deIso(valor) ?? hoje());
  const [paraCima, setParaCima] = useState(false);
  const caixa = useRef<HTMLDivElement>(null);
  const entrada = useRef<HTMLInputElement>(null);
  const grade = useRef<HTMLDivElement>(null);
  const focarGrade = useRef(false);

  // O que este campo mandou para fora por ultimo. Valor que chega igual a
  // ele e eco da propria digitacao: nao pode sobrescrever o texto pela
  // metade ("12/03/20") que a pessoa ainda esta digitando.
  const emitido = useRef(valor);
  useEffect(() => {
    if (valor !== emitido.current) {
      emitido.current = valor;
      setTexto(textoDe(valor));
    }
  }, [valor]);

  function emitir(iso: string) {
    emitido.current = iso;
    if (iso !== valor) aoMudar(iso);
  }

  const permitido = (iso: string) => (!min || iso >= min) && (!max || iso <= max);
  const escolhido = deIso(valor);
  const textoInvalido = texto.length === 10 && !(lerTexto(texto) && permitido(lerTexto(texto)!));

  // fecha ao clicar fora
  useEffect(() => {
    if (!aberto) return;
    const fora = (e: MouseEvent) => {
      if (!caixa.current?.contains(e.target as Node)) setAberto(false);
    };
    document.addEventListener("mousedown", fora);
    return () => document.removeEventListener("mousedown", fora);
  }, [aberto]);

  // navegando pelo teclado, o foco acompanha o dia em destaque
  useEffect(() => {
    if (aberto && vista === "dias" && focarGrade.current) {
      grade.current?.querySelector<HTMLButtonElement>(`[data-dia="${paraIso(foco)}"]`)?.focus();
    }
  }, [aberto, vista, foco]);

  function abrir(comTeclado: boolean) {
    const base = escolhido ?? hoje();
    setFoco(base);
    setVista("dias");
    // abre para cima quando falta espaco embaixo (campo perto do fim da tela)
    const r = caixa.current?.getBoundingClientRect();
    setParaCima(!!r && window.innerHeight - r.bottom < 400 && r.top > window.innerHeight - r.bottom);
    focarGrade.current = comTeclado;
    setAberto(true);
  }

  function fechar() {
    setAberto(false);
    focarGrade.current = false;
    entrada.current?.focus();
  }

  function escolher(dia: Dia) {
    const iso = paraIso(dia);
    if (!permitido(iso)) return;
    setTexto(textoDe(iso));
    emitir(iso);
    fechar();
  }

  function aoDigitar(v: string) {
    const t = mascarar(v);
    setTexto(t);
    const iso = lerTexto(t);
    if (iso && permitido(iso)) {
      emitir(iso);
      setFoco(deIso(iso)!);
    } else {
      emitir("");
    }
  }

  function teclaNaEntrada(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (aberto) {
        focarGrade.current = true;
        setFoco({ ...foco });
      } else abrir(true);
    } else if (e.key === "Escape" && aberto) {
      setAberto(false);
    }
  }

  function teclaNaGrade(e: KeyboardEvent<HTMLDivElement>) {
    const passos: Record<string, () => Dia> = {
      ArrowLeft: () => somarDias(foco, -1),
      ArrowRight: () => somarDias(foco, 1),
      ArrowUp: () => somarDias(foco, -7),
      ArrowDown: () => somarDias(foco, 7),
      Home: () => somarDias(foco, -diaDaSemana(foco)),
      End: () => somarDias(foco, 6 - diaDaSemana(foco)),
      PageUp: () => somarMeses(foco, e.shiftKey ? -12 : -1),
      PageDown: () => somarMeses(foco, e.shiftKey ? 12 : 1),
    };
    if (passos[e.key]) {
      e.preventDefault();
      focarGrade.current = true;
      setFoco(passos[e.key]());
    } else if (e.key === "Escape") {
      e.preventDefault();
      fechar();
    }
  }

  // ---- montagem da vista atual ----

  const primeiro: Dia = { a: foco.a, m: foco.m, d: 1 };
  const inicioGrade = somarDias(primeiro, -diaDaSemana(primeiro));
  const dias = Array.from({ length: 42 }, (_, i) => somarDias(inicioGrade, i));
  const inicioAnos = Math.floor(foco.a / 12) * 12;
  const diaDeHoje = hoje();

  const titulo =
    vista === "dias" ? `${MESES[foco.m]} ${foco.a}` : vista === "meses" ? `${foco.a}` : `${inicioAnos} a ${inicioAnos + 11}`;
  const passo = vista === "dias" ? 1 : vista === "meses" ? 12 : 144;

  return (
    <div className={compacto ? "data compacto" : "data"} ref={caixa}>
      <input
        ref={entrada}
        id={id}
        className="entrada"
        inputMode="numeric"
        autoComplete="off"
        placeholder="dd/mm/aaaa"
        value={texto}
        onChange={(e) => aoDigitar(e.target.value)}
        onKeyDown={teclaNaEntrada}
        onClick={() => !aberto && abrir(false)}
        aria-label={rotulo}
        aria-invalid={invalido || textoInvalido || undefined}
        aria-describedby={descritoPor}
        aria-required={obrigatorio || undefined}
        aria-haspopup="dialog"
        aria-expanded={aberto}
      />
      <button
        type="button"
        className="data-botao"
        tabIndex={-1}
        onClick={() => (aberto ? fechar() : abrir(true))}
        aria-label={aberto ? "Fechar calendário" : "Abrir calendário"}
      >
        <CalendarDays size={18} aria-hidden />
      </button>

      {aberto && (
        <div className={paraCima ? "calendario para-cima" : "calendario"} role="dialog" aria-label="Escolher data">
          <div className="calendario-topo">
            <button
              type="button"
              className="calendario-titulo"
              onClick={() => setVista(vista === "dias" ? "anos" : vista === "anos" ? "meses" : "dias")}
              aria-label={`${titulo}. Trocar ${vista === "dias" ? "o ano" : "a vista"}`}
            >
              {titulo}
              <ChevronRight size={16} className={vista === "dias" ? "" : "girado"} aria-hidden />
            </button>
            <div className="calendario-nav">
              <button type="button" onClick={() => setFoco((f) => somarMeses(f, -passo))} aria-label="Anterior">
                <ChevronLeft size={18} aria-hidden />
              </button>
              <button type="button" onClick={() => setFoco((f) => somarMeses(f, passo))} aria-label="Próximo">
                <ChevronRight size={18} aria-hidden />
              </button>
            </div>
          </div>

          {vista === "dias" && (
            <>
              <div className="calendario-semana" aria-hidden>
                {SEMANA.map((s, i) => (
                  <span key={i}>{s}</span>
                ))}
              </div>
              <div className="calendario-dias" role="grid" ref={grade} onKeyDown={teclaNaGrade}>
                {dias.map((dia) => {
                  const iso = paraIso(dia);
                  const classes = [
                    "calendario-dia",
                    dia.m !== foco.m && "fora",
                    mesmoDia(dia, diaDeHoje) && "hoje",
                    mesmoDia(dia, escolhido) && "escolhido",
                  ]
                    .filter(Boolean)
                    .join(" ");
                  return (
                    <button
                      key={iso}
                      type="button"
                      role="gridcell"
                      data-dia={iso}
                      className={classes}
                      tabIndex={mesmoDia(dia, foco) ? 0 : -1}
                      disabled={!permitido(iso)}
                      aria-selected={mesmoDia(dia, escolhido)}
                      aria-label={`${dia.d} de ${MESES[dia.m].toLowerCase()} de ${dia.a}, ${SEMANA_NOMES[diaDaSemana(dia)]}`}
                      onClick={() => escolher(dia)}
                    >
                      {dia.d}
                    </button>
                  );
                })}
              </div>
            </>
          )}

          {vista === "anos" && (
            <div className="calendario-grade-maior">
              {Array.from({ length: 12 }, (_, i) => inicioAnos + i).map((a) => (
                <button
                  key={a}
                  type="button"
                  className={a === (escolhido?.a ?? diaDeHoje.a) ? "atual" : undefined}
                  onClick={() => {
                    setFoco({ ...foco, a, d: Math.min(foco.d, diasNoMes(a, foco.m)) });
                    setVista("meses");
                  }}
                >
                  {a}
                </button>
              ))}
            </div>
          )}

          {vista === "meses" && (
            <div className="calendario-grade-maior">
              {MESES.map((nome, m) => (
                <button
                  key={nome}
                  type="button"
                  className={escolhido && escolhido.a === foco.a && escolhido.m === m ? "atual" : undefined}
                  onClick={() => {
                    setFoco({ ...foco, m, d: Math.min(foco.d, diasNoMes(foco.a, m)) });
                    setVista("dias");
                  }}
                >
                  {nome.slice(0, 3)}
                </button>
              ))}
            </div>
          )}

          <div className="calendario-rodape">
            <button
              type="button"
              onClick={() => {
                setTexto("");
                emitir("");
                fechar();
              }}
            >
              Limpar
            </button>
            {permitido(paraIso(diaDeHoje)) && (
              <button type="button" className="destaque" onClick={() => escolher(diaDeHoje)}>
                Hoje
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
