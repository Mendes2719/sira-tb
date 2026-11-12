// Um campo do formulario de notificacao, desenhado a partir do que /campos
// informa (tipo, opcoes, se e obrigatorio). Nada aqui conhece um campo
// especifico: se o modelo for retreinado com outras opcoes, a tela acompanha
// (RNF06). Quem chama so escolhe a apresentacao (variante, sufixo, botoes).
//
//   data                         -> CampoData (digitar ou calendario)
//   numero                       -> campo numerico (com sufixo ou com - e +)
//   ate 4 opcoes (Sim/Nao etc.)  -> pilulas, uma clicada so
//   mais opcoes                  -> CampoSelecao (lista propria)
// Campo opcional ganha a opcao "Ignorado", que e como o SINAN chama o vazio.
//
// O grupo de opcoes usa div com role="radiogroup" e aria-labelledby, e nao
// fieldset/legend: a legend nao se deixa posicionar numa linha flexivel, e a
// variante "linha" (rotulo a esquerda, opcoes a direita) precisa disso. Os ids
// sao montados do nome do campo, sem useId.

import type { ReactNode } from "react";
import { Check, CircleAlert, Minus, Plus, TriangleAlert } from "lucide-react";
import type { Campo } from "../api";
import { rotulo } from "../formatar";
import { CampoData } from "./CampoData";
import { CampoSelecao } from "./CampoSelecao";

interface Moldura {
  id: string;
  titulo: string;
  obrigatorio: boolean;
  dica?: string;
  aviso?: string;
  erro?: string;
}

/** Ids da dica, do aviso e do erro, para o leitor de tela ler junto com o campo */
export function descricoes(id: string, dica?: string, erro?: string, aviso?: string) {
  return [dica && `${id}-dica`, aviso && `${id}-aviso`, erro && `${id}-erro`].filter(Boolean).join(" ") || undefined;
}

function Rodape({ id, dica, aviso, erro }: Omit<Moldura, "titulo" | "obrigatorio">) {
  return (
    <>
      {dica && (
        <span id={`${id}-dica`} className="campo-dica">
          {dica}
        </span>
      )}
      {aviso && (
        <span id={`${id}-aviso`} className="campo-aviso">
          <TriangleAlert size={14} aria-hidden /> {aviso}
        </span>
      )}
      {erro && (
        <span id={`${id}-erro`} className="campo-erro">
          <CircleAlert size={14} aria-hidden /> {erro}
        </span>
      )}
    </>
  );
}

function Titulo({ titulo, obrigatorio }: { titulo: string; obrigatorio: boolean }) {
  return (
    <>
      {titulo}
      {obrigatorio && (
        <span className="obrigatorio" title="Obrigatório">
          *<span className="sr-only"> (obrigatório)</span>
        </span>
      )}
    </>
  );
}

/** Rotulo + controle + dica + erro, para campos de um controle so */
export function CampoRotulado({
  id,
  titulo,
  obrigatorio,
  dica,
  aviso,
  erro,
  children,
}: Moldura & { children: ReactNode }) {
  return (
    <div className="campo">
      <label className="campo-rotulo" htmlFor={id}>
        <Titulo titulo={titulo} obrigatorio={obrigatorio} />
      </label>
      {children}
      <Rodape id={id} dica={dica} aviso={aviso} erro={erro} />
    </div>
  );
}

interface Props {
  nome: string;
  campo: Campo;
  titulo: string;
  dica?: string;
  aviso?: string;
  valor: string;
  erro?: string;
  aoMudar: (valor: string) => void;
  /** "linha": rotulo a esquerda e opcoes a direita (usado nas vulnerabilidades) */
  variante?: "padrao" | "linha";
  /** texto dentro do campo numerico, depois do numero ("anos") */
  sufixo?: string;
  /** botoes - e + ao lado do campo numerico (bom para contagens pequenas) */
  botoes?: boolean;
}

export function CampoFormulario(props: Props) {
  const { nome, campo, titulo, dica, aviso, valor, erro, aoMudar, variante = "padrao", sufixo, botoes } = props;
  const id = `campo-${nome}`;
  const opcoes = campo.valores ?? [];
  const descritoPor = descricoes(id, dica, erro, aviso);
  const comuns = {
    id,
    "aria-invalid": erro ? true : undefined,
    "aria-describedby": descritoPor,
    "aria-required": campo.obrigatorio || undefined,
  };

  // ---- opcoes em pilulas ----
  if (campo.tipo === "categoria" && opcoes.length <= 4) {
    const escolhas = opcoes.map((o) => ({ valor: o, texto: rotulo(o) }));
    if (!campo.obrigatorio) escolhas.push({ valor: "", texto: "Ignorado" });

    const grupo = (
      <div
        className={variante === "linha" ? "pilulas segmentado" : "pilulas"}
        role="radiogroup"
        aria-labelledby={`${id}-rotulo`}
        aria-describedby={descritoPor}
        aria-invalid={erro ? true : undefined}
        aria-required={campo.obrigatorio || undefined}
      >
        {escolhas.map((e, i) => {
          const marcado = valor === e.valor;
          // Sim e Nao ganham classe propria para o CSS pintar cada resposta
          // de uma cor (11/11, pedido do Murilo). As outras opcoes, como
          // "Pulmonar" ou "Positiva", continuam na cor padrao de marcado.
          const resposta = e.valor === "Sim" ? " resposta-sim" : e.valor === "Nao" ? " resposta-nao" : "";
          return (
            <label key={e.valor || "ignorado"} className={e.valor === "" ? "pilula ignorado" : `pilula${resposta}`}>
              <input
                type="radio"
                name={id}
                id={i === 0 ? id : undefined}
                value={e.valor}
                checked={marcado}
                onChange={() => aoMudar(e.valor)}
              />
              <span>
                {marcado && e.valor !== "" && <Check size={15} strokeWidth={2.6} aria-hidden />}
                {e.texto}
              </span>
            </label>
          );
        })}
      </div>
    );

    return (
      <div className={variante === "linha" ? "campo campo-linha" : "campo"}>
        <span id={`${id}-rotulo`} className="campo-rotulo">
          <Titulo titulo={titulo} obrigatorio={campo.obrigatorio} />
        </span>
        {grupo}
        <Rodape id={id} dica={dica} aviso={aviso} erro={erro} />
      </div>
    );
  }

  // ---- um controle so ----
  let controle: ReactNode;
  if (campo.tipo === "data") {
    controle = (
      <CampoData
        id={id}
        valor={valor}
        aoMudar={aoMudar}
        invalido={!!erro}
        descritoPor={descritoPor}
        obrigatorio={campo.obrigatorio}
      />
    );
  } else if (campo.tipo === "numero") {
    const entrada = (
      <input
        type="number"
        inputMode="numeric"
        min={0}
        step={1}
        className="entrada"
        placeholder={campo.obrigatorio ? undefined : "Ignorado"}
        {...comuns}
        value={valor}
        onChange={(e) => aoMudar(e.target.value)}
      />
    );
    if (botoes) {
      const atual = valor === "" ? null : Number(valor);
      controle = (
        <div className="contador">
          <button
            type="button"
            onClick={() => aoMudar(String(Math.max(0, (atual ?? 1) - 1)))}
            aria-label={`Diminuir ${titulo.toLowerCase()}`}
          >
            <Minus size={18} aria-hidden />
          </button>
          {entrada}
          <button type="button" onClick={() => aoMudar(String((atual ?? 0) + 1))} aria-label={`Aumentar ${titulo.toLowerCase()}`}>
            <Plus size={18} aria-hidden />
          </button>
        </div>
      );
    } else if (sufixo) {
      controle = (
        <div className="entrada-sufixo">
          {entrada}
          <span aria-hidden>{sufixo}</span>
        </div>
      );
    } else {
      controle = entrada;
    }
  } else {
    // campo opcional comeca a lista com "Ignorado", que e o vazio
    const lista = opcoes.map((o) => ({ valor: o, texto: rotulo(o) }));
    if (!campo.obrigatorio) lista.unshift({ valor: "", texto: "Ignorado" });
    controle = (
      <CampoSelecao
        id={id}
        valor={valor}
        opcoes={lista}
        aoMudar={aoMudar}
        vazio={campo.obrigatorio ? "Selecione…" : "Ignorado"}
        invalido={!!erro}
        descritoPor={descritoPor}
        obrigatorio={campo.obrigatorio}
      />
    );
  }

  return (
    <CampoRotulado id={id} titulo={titulo} obrigatorio={campo.obrigatorio} dica={dica} aviso={aviso} erro={erro}>
      {controle}
    </CampoRotulado>
  );
}
