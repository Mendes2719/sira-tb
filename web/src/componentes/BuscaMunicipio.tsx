// Campo de municipio com busca pelo nome (RF10).
//
// O profissional digita "campinas", escolhe na lista e o formulario guarda
// o codigo IBGE (350950), que e o que o modelo entende. Segue o padrao de
// combobox acessivel: setas sobem e descem na lista, Enter escolhe, Esc fecha,
// e o leitor de tela anuncia a opcao ativa.

import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { LoaderCircle, MapPin, X } from "lucide-react";
import { api, type Municipio } from "../api";

// (nao exportado: arquivo de componente que exporta outra coisa perde o recarregamento rapido do Vite)
const nomeMunicipio = (m: Municipio) => `${m.nome} – ${m.uf}`;

interface Props {
  id: string;
  valor: Municipio | null;
  aoMudar: (m: Municipio | null) => void;
  invalido?: boolean;
  descritoPor?: string;
  obrigatorio?: boolean;
  placeholder?: string;
}

export function BuscaMunicipio({ id, valor, aoMudar, invalido, descritoPor, obrigatorio, placeholder }: Props) {
  const [texto, setTexto] = useState(valor ? nomeMunicipio(valor) : "");
  const [opcoes, setOpcoes] = useState<Municipio[]>([]);
  const [aberto, setAberto] = useState(false);
  const [ativo, setAtivo] = useState(0);
  const [buscando, setBuscando] = useState(false);
  const idLista = `${id}-lista`;

  // O nome que esta escolhido agora. Texto igual a ele nao e busca: e a
  // propria escolha sendo exibida.
  //
  // Antes isso era conferido contra o `valor` que vem do pai. Na fila, o pai
  // guarda o municipio no endereco da pagina, e o React Router atualiza o
  // endereco depois do texto: no intervalo, o campo via "Campinas – SP" sem
  // valor, buscava esse texto e ligava o carregando; quando o valor chegava, a
  // busca era cancelada e nada desligava o carregando. O icone ficava girando
  // para sempre (09/11). Guardar a escolha aqui, na hora do clique, fecha o
  // intervalo.
  const escolhido = useRef<string | null>(valor ? nomeMunicipio(valor) : null);

  // Acompanha mudancas de fora (ex.: "Limpar filtros" da fila). Quando a
  // escolha some, o texto so e apagado se ainda mostrava essa escolha; se o
  // usuario esta digitando outra coisa, o que ele digitou fica.
  const codigo = valor?.codigo ?? null;
  useEffect(() => {
    const anterior = escolhido.current;
    escolhido.current = valor ? nomeMunicipio(valor) : null;
    setTexto((atual) => (valor ? nomeMunicipio(valor) : atual === anterior ? "" : atual));
    // so interessa quando o municipio escolhido muda, nao quando o objeto e recriado
  }, [codigo]);

  // Busca enquanto digita, esperando 200 ms de pausa para nao pedir a cada tecla
  useEffect(() => {
    const termo = texto.trim();
    if (texto === escolhido.current || termo.length < 2) {
      setOpcoes([]);
      setBuscando(false);
      return;
    }
    let cancelado = false; // resposta de uma busca antiga nao sobrescreve a nova
    setBuscando(true);
    const espera = setTimeout(() => {
      api
        .municipios(termo)
        .then((r) => {
          if (cancelado) return;
          setOpcoes(r);
          setAtivo(0);
          setAberto(true);
        })
        .catch(() => !cancelado && setOpcoes([]))
        .finally(() => !cancelado && setBuscando(false));
    }, 200);
    return () => {
      cancelado = true;
      clearTimeout(espera);
    };
  }, [texto]);

  function escolher(m: Municipio) {
    escolhido.current = nomeMunicipio(m);
    aoMudar(m);
    setTexto(nomeMunicipio(m));
    setAberto(false);
  }

  function limpar() {
    escolhido.current = null;
    aoMudar(null);
    setTexto("");
    setOpcoes([]);
  }

  function aoTeclar(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setAberto(true);
      setAtivo((a) => Math.min(a + 1, opcoes.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setAtivo((a) => Math.max(a - 1, 0));
    } else if (e.key === "Enter" && aberto && opcoes[ativo]) {
      e.preventDefault();
      escolher(opcoes[ativo]);
    } else if (e.key === "Escape") {
      setAberto(false);
    }
  }

  const mostrarLista = aberto && opcoes.length > 0;

  return (
    <div className="busca-municipio">
      <MapPin className="busca-icone" size={18} aria-hidden />
      <input
        id={id}
        className="entrada"
        role="combobox"
        aria-expanded={mostrarLista}
        aria-controls={idLista}
        aria-autocomplete="list"
        aria-activedescendant={mostrarLista ? `${id}-op-${ativo}` : undefined}
        aria-invalid={invalido || undefined}
        aria-describedby={descritoPor}
        aria-required={obrigatorio || undefined}
        autoComplete="off"
        placeholder={placeholder ?? "Digite o nome do município"}
        value={texto}
        onChange={(e) => {
          setTexto(e.target.value);
          if (valor) aoMudar(null); // mudou o texto: a escolha anterior deixa de valer
        }}
        onKeyDown={aoTeclar}
        onFocus={() => opcoes.length && setAberto(true)}
        onBlur={() => setAberto(false)}
      />
      {buscando ? (
        <LoaderCircle className="busca-acao girando" size={18} aria-hidden />
      ) : (
        texto && (
          <button type="button" className="busca-acao" onClick={limpar} aria-label="Limpar município">
            <X size={16} aria-hidden />
          </button>
        )
      )}
      <ul
        id={idLista}
        role="listbox"
        className="lista-flutuante"
        hidden={!mostrarLista}
        // impede o campo de perder o foco antes do clique na opcao
        onMouseDown={(e) => e.preventDefault()}
      >
        {opcoes.map((m, i) => (
          <li
            key={m.codigo}
            id={`${id}-op-${i}`}
            role="option"
            className={i === ativo ? "ativo" : undefined}
            aria-selected={i === ativo}
            onClick={() => escolher(m)}
            onMouseEnter={() => setAtivo(i)}
          >
            <span>{m.nome}</span>
            <small>
              {m.uf} · {m.codigo}
            </small>
          </li>
        ))}
      </ul>
    </div>
  );
}
