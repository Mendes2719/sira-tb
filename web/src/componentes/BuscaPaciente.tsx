// Busca dos casos de um paciente pelo nome completo e pela data de nascimento.
//
// A tela nao conhece nomes: manda nome e nascimento para a API, que calcula
// o mesmo codigo do cadastro e devolve os casos com esse codigo. O que se
// digita aqui fica so no estado do componente e vai no corpo do pedido
// (POST), nunca no endereco da pagina, que fica no historico do navegador
// e nos logs do servidor (RNF02).

import { useState, type FormEvent } from "react";
import { CircleAlert, LoaderCircle, Search, UserRoundSearch, X } from "lucide-react";
import { api, ErroApi, type CasoLinha } from "../api";
import { rotulo } from "../formatar";
import { CampoData } from "./CampoData";
import { ListaDeCasos } from "./ListaDeCasos";

export function BuscaPaciente({ aoFechar }: { aoFechar: () => void }) {
  const [nome, setNome] = useState("");
  const [nascimento, setNascimento] = useState("");
  const [resultado, setResultado] = useState<CasoLinha[] | null>(null);
  const [buscando, setBuscando] = useState(false);
  const [erro, setErro] = useState("");

  async function buscar(e: FormEvent) {
    e.preventDefault();
    if (nome.trim().split(/\s+/).length < 2 || !nascimento) {
      setErro("Preencha o nome completo e o nascimento.");
      return;
    }
    setBuscando(true);
    setErro("");
    try {
      setResultado(await api.buscarPaciente(nome.trim(), nascimento));
    } catch (falha) {
      setErro(falha instanceof ErroApi ? rotulo(String(falha.detalhe)) : "Não foi possível buscar.");
    } finally {
      setBuscando(false);
    }
  }

  return (
    <section className="cartao busca-paciente entrar-tela" aria-labelledby="titulo-busca-paciente">
      <div className="cartao-titulo">
        <div>
          <h2 id="titulo-busca-paciente">
            <UserRoundSearch size={18} aria-hidden /> Buscar paciente
          </h2>
          <p>Nome completo e nascimento. Nada fica gravado.</p>
        </div>
        <button type="button" className="botao botao-fantasma botao-icone" onClick={aoFechar} aria-label="Fechar busca">
          <X size={18} aria-hidden />
        </button>
      </div>

      <form className="busca-paciente-form" onSubmit={buscar} noValidate>
        <div className="campo">
          <label className="campo-rotulo" htmlFor="busca-nome">
            Nome completo
          </label>
          <input
            id="busca-nome"
            className="entrada"
            autoComplete="off"
            spellCheck={false}
            value={nome}
            onChange={(e) => setNome(e.target.value)}
            autoFocus
          />
        </div>
        <div className="campo">
          <label className="campo-rotulo" htmlFor="busca-nascimento">
            Data de nascimento
          </label>
          <CampoData
            id="busca-nascimento"
            valor={nascimento}
            aoMudar={setNascimento}
            max={new Date().toISOString().slice(0, 10)}
          />
        </div>
        <button type="submit" className="botao botao-primario" disabled={buscando}>
          {buscando ? <LoaderCircle size={18} className="girando" aria-hidden /> : <Search size={18} aria-hidden />}
          Buscar
        </button>
      </form>

      {erro && (
        <div className="alerta alerta-erro" role="alert">
          <CircleAlert size={18} aria-hidden /> {erro}
        </div>
      )}

      {resultado && (
        <div className="busca-paciente-resultado" role="status">
          {resultado.length > 0 ? (
            <>
              <p>
                {resultado.length} {resultado.length === 1 ? "caso" : "casos"} deste paciente
                {resultado[0].paciente ? ` (${resultado[0].paciente})` : ""}:
              </p>
              <ListaDeCasos casos={resultado} />
            </>
          ) : (
            <p>
              Nenhum caso. Confira o nome completo e o nascimento.
            </p>
          )}
        </div>
      )}
    </section>
  );
}
