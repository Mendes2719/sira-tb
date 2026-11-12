// Resultado da predicao (RF11) e detalhe do caso (RF13): a mesma tela.
//
// Logo depois do cadastro ela abre com a resposta que o proprio cadastro
// devolveu (sem buscar de novo). Aberta pela fila, busca o caso na API.
// Nos dois caminhos o que aparece e o resultado GRAVADO no cadastro, entao
// o detalhe mostra exatamente o que foi visto naquele momento, mesmo que o
// modelo tenha sido retreinado depois (RNF09).

import { useEffect, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import {
  ArrowLeft,
  CircleAlert,
  CircleCheck,
  ClipboardList,
  ClipboardPlus,
  Fingerprint,
  History,
  LoaderCircle,
  LockKeyhole,
  ShieldCheck,
  TriangleAlert,
  TrendingUp,
  UserRound,
} from "lucide-react";
import { api, ErroApi, type CasoDetalhe } from "../api";
import { FaixaSelo } from "../componentes/Faixa";
import { Fatores } from "../componentes/Fatores";
import { ListaDeCasos } from "../componentes/ListaDeCasos";
import { Medidor } from "../componentes/Medidor";
import { useCampos, useSaude } from "../dados";
import { avisoLegivel, classeFaixa, data, dataHora, pct, rotulo } from "../formatar";

const TITULOS: Record<string, string> = {
  municipio_residencia: "Município de residência",
  qtd_contatos: "Contatos identificados",
};

export function Caso() {
  const { id } = useParams();
  const estado = useLocation().state as { caso?: CasoDetalhe; novo?: boolean } | null;
  const vindoDoCadastro = estado?.caso && String(estado.caso.id) === id ? estado.caso : null;

  const [caso, setCaso] = useState<CasoDetalhe | null>(vindoDoCadastro);
  const [erro, setErro] = useState("");
  const saude = useSaude();
  const campos = useCampos();

  useEffect(() => {
    if (vindoDoCadastro) return;
    let cancelado = false;
    setCaso(null);
    api
      .caso(id!)
      .then((c) => !cancelado && setCaso(c))
      .catch((e) => !cancelado && setErro(e instanceof ErroApi ? rotulo(String(e.detalhe)) : "Não foi possível carregar o caso."));
    return () => {
      cancelado = true;
    };
  }, [id, vindoDoCadastro]);

  if (erro) {
    return (
      <div className="entrar-tela">
        <Link to="/" className="voltar">
          <ArrowLeft size={16} aria-hidden /> Voltar para a fila
        </Link>
        <div className="alerta alerta-erro" role="alert">
          <CircleAlert size={18} aria-hidden /> {erro}
        </div>
      </div>
    );
  }

  if (!caso) {
    return (
      <div className="carregando">
        <LoaderCircle className="girando" aria-hidden /> Carregando o caso…
      </div>
    );
  }

  const r = caso.resultado;
  const municipio = caso.municipio ? `${caso.municipio} – ${caso.uf}` : (caso.municipio_codigo ?? "não informado");

  return (
    <div className="entrar-tela">
      <Link to="/" className="voltar">
        <ArrowLeft size={16} aria-hidden /> Fila de prioridade
      </Link>
      <header className="cabecalho">
        <div>
          <h1>Caso {caso.identificador}</h1>
          <p>
            Notificado em {data(caso.data_notificacao)} · {municipio}
            {caso.paciente && (
              <>
                {" · "}
                <span className="codigo-paciente" title="Código do paciente">
                  {caso.paciente}
                </span>
              </>
            )}
          </p>
        </div>
        {estado?.novo && (
          <Link to="/novo" className="botao botao-secundario">
            <ClipboardPlus size={18} aria-hidden /> Cadastrar outro caso
          </Link>
        )}
      </header>

      {estado?.novo && (
        <div className="alerta alerta-info aviso-salvo" role="status">
          <CircleCheck size={18} aria-hidden /> Caso salvo.
        </div>
      )}
      {/* um caso anterior do mesmo paciente costuma ser reingresso ou recidiva: vale avisar na hora */}
      {estado?.novo && caso.outros_casos.length > 0 && (
        <div className="alerta alerta-aviso aviso-salvo" role="status">
          <History size={18} aria-hidden />
          <span>
            Paciente já tem {caso.outros_casos.length} {caso.outros_casos.length === 1 ? "outro caso" : "outros casos"}.
          </span>
        </div>
      )}

      <div className="caso-grade">
        <div className="caso-coluna">
          <section className={`cartao cartao-escuro risco cor-${classeFaixa(r.faixa)}`} aria-label="Risco estimado">
            <div className="risco-topo">
              <span>Probabilidade de abandono</span>
              <FaixaSelo faixa={r.faixa} grande />
            </div>
            <div className="risco-medidor">
              {saude && <Medidor probabilidade={r.probabilidade} cortes={saude.cortes_faixas} />}
              <strong className="risco-numero numero">{pct(r.probabilidade)}</strong>
            </div>
            <dl className="risco-detalhes">
              <div>
                <dt>Comparação</dt>
                <dd>Risco maior que o de {r.percentil}% dos pacientes</dd>
              </div>
              <div>
                <dt>Posição na fila</dt>
                <dd>
                  <span className="numero">{caso.posicao}º</span> de {caso.total}
                </dd>
              </div>
            </dl>
          </section>

          <section className="cartao limite" aria-label="Como usar este resultado">
            <div className="cartao-titulo">
              <h2>
                <ShieldCheck size={18} aria-hidden /> Como usar este resultado
              </h2>
            </div>
            <p>
              Apoia a escolha de quem recebe TDO. <strong>Não diagnostica nem prescreve.</strong> Quem decide é a
              equipe.
            </p>
          </section>

          {caso.paciente && (
            <section className="cartao" aria-labelledby="titulo-paciente">
              <div className="cartao-titulo">
                <h2 id="titulo-paciente">
                  <UserRound size={18} aria-hidden /> Paciente
                </h2>
                <span className="codigo-paciente">{caso.paciente}</span>
              </div>
              {caso.outros_casos.length > 0 ? (
                <>
                  <p className="paciente-texto">
                    {caso.outros_casos.length === 1 ? "Outro caso" : "Outros casos"}:
                  </p>
                  <ListaDeCasos casos={caso.outros_casos} />
                </>
              ) : (
                <p className="paciente-texto">Primeiro caso do paciente.</p>
              )}
              <p className="paciente-nota">
                <LockKeyhole size={14} aria-hidden /> Nome e nascimento não ficam gravados.
              </p>
            </section>
          )}

          <section className="cartao" aria-label="Rastreabilidade">
            <div className="cartao-titulo">
              <h2>
                <Fingerprint size={18} aria-hidden /> Registro
              </h2>
            </div>
            <dl className="registro">
              <div>
                <dt>Cadastrado por</dt>
                <dd>{caso.criado_por}</dd>
              </div>
              <div>
                <dt>Em</dt>
                <dd>{dataHora(caso.criado_em)}</dd>
              </div>
              <div>
                <dt>Versão do modelo</dt>
                <dd>{caso.versao_modelo}</dd>
              </div>
            </dl>
          </section>
        </div>

        <div className="caso-coluna">
          <section className="cartao" aria-labelledby="titulo-fatores">
            <div className="cartao-titulo">
              <div>
                <h2 id="titulo-fatores">
                  <TrendingUp size={18} aria-hidden /> O que mais pesou
                </h2>
                <p>Efeito de cada fator, em pontos percentuais</p>
              </div>
            </div>
            <Fatores fatores={r.fatores} base={r.probabilidade_base} municipio={caso.municipio && municipio} />
          </section>

          {r.avisos.length > 0 && (
            <section className="avisos" aria-label="Avisos">
              {r.avisos.map((aviso) => (
                <div key={aviso} className="alerta alerta-aviso">
                  <TriangleAlert size={18} aria-hidden />
                  <span>{avisoLegivel(aviso)}</span>
                </div>
              ))}
            </section>
          )}

          <section className="cartao" aria-labelledby="titulo-dados">
            <div className="cartao-titulo">
              <h2 id="titulo-dados">
                <ClipboardList size={18} aria-hidden /> Dados da notificação
              </h2>
            </div>
            <dl className="dados-informados">
              {campos &&
                Object.entries(campos).map(([nome, campo]) => {
                  let valor = caso.dados[nome];
                  if (nome === "municipio_residencia" && valor) valor = municipio;
                  else if (campo.tipo === "data" && valor) valor = data(String(valor));
                  return (
                    <div key={nome}>
                      <dt>{TITULOS[nome] ?? rotulo(campo.descricao)}</dt>
                      <dd className={valor === undefined ? "ignorado" : undefined}>
                        {valor === undefined ? "Ignorado" : rotulo(valor)}
                      </dd>
                    </div>
                  );
                })}
            </dl>
          </section>
        </div>
      </div>
    </div>
  );
}
