// Lista de opcoes propria, no lugar do <select> do navegador.
//
// O <select> nativo abre uma lista que o CSS nao alcanca: fundo azul de
// sistema, fonte e espacamento do Windows, nada da paleta (09/11, pedido do
// Gui). Esta segue o padrao de acessibilidade "combobox so de escolha" do
// W3C: o botao tem role="combobox" e o foco fica nele; as setas andam pela
// lista, Enter ou espaco escolhe, Esc fecha, e digitar uma letra pula para
// a primeira opcao que comeca com ela, como no select de verdade.

import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { Check, ChevronDown } from "lucide-react";

export interface Opcao {
  valor: string;
  texto: string;
}

interface Props {
  id: string;
  valor: string;
  opcoes: Opcao[];
  aoMudar: (valor: string) => void;
  /** o que aparece sem nada escolhido ("Selecione…") */
  vazio: string;
  invalido?: boolean;
  descritoPor?: string;
  obrigatorio?: boolean;
}

export function CampoSelecao({ id, valor, opcoes, aoMudar, vazio, invalido, descritoPor, obrigatorio }: Props) {
  const [aberto, setAberto] = useState(false);
  const [ativo, setAtivo] = useState(0);
  const [paraCima, setParaCima] = useState(false);
  const caixa = useRef<HTMLDivElement>(null);
  const lista = useRef<HTMLUListElement>(null);
  const digitado = useRef({ texto: "", ate: 0 });

  const indiceAtual = opcoes.findIndex((o) => o.valor === valor);
  const atual = indiceAtual >= 0 ? opcoes[indiceAtual] : null;

  useEffect(() => {
    if (!aberto) return;
    const fora = (e: MouseEvent) => {
      if (!caixa.current?.contains(e.target as Node)) setAberto(false);
    };
    document.addEventListener("mousedown", fora);
    return () => document.removeEventListener("mousedown", fora);
  }, [aberto]);

  // a opcao ativa fica sempre visivel quando a lista rola
  useEffect(() => {
    if (aberto) lista.current?.querySelector(`#${id}-op-${ativo}`)?.scrollIntoView({ block: "nearest" });
  }, [aberto, ativo, id]);

  function abrir() {
    setAtivo(Math.max(indiceAtual, 0));
    const r = caixa.current?.getBoundingClientRect();
    setParaCima(!!r && window.innerHeight - r.bottom < 320 && r.top > window.innerHeight - r.bottom);
    setAberto(true);
  }

  function escolher(i: number) {
    aoMudar(opcoes[i].valor);
    setAberto(false);
  }

  /** digitar "s" pula para "Superior..."; "su" continua refinando por 0,7 s */
  function pularPara(letra: string) {
    const agora = Date.now();
    const busca = (agora < digitado.current.ate ? digitado.current.texto : "") + letra.toLowerCase();
    digitado.current = { texto: busca, ate: agora + 700 };
    const i = opcoes.findIndex((o) =>
      o.texto
        .toLowerCase()
        .normalize("NFD")
        .replace(/[̀-ͯ]/g, "")
        .startsWith(busca),
    );
    if (i >= 0) {
      if (aberto) setAtivo(i);
      else aoMudar(opcoes[i].valor);
    }
  }

  function aoTeclar(e: KeyboardEvent<HTMLButtonElement>) {
    if (!aberto) {
      if (["ArrowDown", "ArrowUp", "Enter", " "].includes(e.key)) {
        e.preventDefault();
        abrir();
      } else if (e.key.length === 1 && /\p{L}/u.test(e.key)) {
        pularPara(e.key);
      }
      return;
    }
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setAtivo((a) => Math.min(a + 1, opcoes.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setAtivo((a) => Math.max(a - 1, 0));
    } else if (e.key === "Home") {
      e.preventDefault();
      setAtivo(0);
    } else if (e.key === "End") {
      e.preventDefault();
      setAtivo(opcoes.length - 1);
    } else if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      escolher(ativo);
    } else if (e.key === "Escape" || e.key === "Tab") {
      setAberto(false);
    } else if (e.key.length === 1 && /\p{L}/u.test(e.key)) {
      pularPara(e.key);
    }
  }

  return (
    <div className="selecao" ref={caixa}>
      <button
        id={id}
        type="button"
        role="combobox"
        className="entrada selecao-botao"
        aria-haspopup="listbox"
        aria-expanded={aberto}
        aria-controls={`${id}-lista`}
        aria-activedescendant={aberto ? `${id}-op-${ativo}` : undefined}
        aria-invalid={invalido || undefined}
        aria-describedby={descritoPor}
        aria-required={obrigatorio || undefined}
        onClick={() => (aberto ? setAberto(false) : abrir())}
        onKeyDown={aoTeclar}
      >
        <span className={atual && atual.valor !== "" ? undefined : "selecao-vazio"}>{atual?.texto ?? vazio}</span>
        <ChevronDown size={18} className={aberto ? "girado" : undefined} aria-hidden />
      </button>

      <ul
        id={`${id}-lista`}
        ref={lista}
        role="listbox"
        className={paraCima ? "lista-flutuante para-cima" : "lista-flutuante"}
        hidden={!aberto}
        onMouseDown={(e) => e.preventDefault()} // o botao nao perde o foco no clique
      >
        {opcoes.map((o, i) => (
          <li
            key={o.valor || "vazio"}
            id={`${id}-op-${i}`}
            role="option"
            aria-selected={o.valor === valor}
            className={[i === ativo && "ativo", o.valor === "" && "neutra"].filter(Boolean).join(" ") || undefined}
            onClick={() => escolher(i)}
            onMouseEnter={() => setAtivo(i)}
          >
            <span>{o.texto}</span>
            {o.valor === valor && <Check size={16} strokeWidth={2.6} aria-hidden />}
          </li>
        ))}
      </ul>
    </div>
  );
}
