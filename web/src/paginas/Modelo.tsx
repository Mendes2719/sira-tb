// Sobre o modelo: os numeros de /saude em linguagem de quem usa a fila,
// a calibracao por faixa e os limites de uso (RNF04, RNF08).

import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import {
  BookOpen,
  CalendarRange,
  History,
  LoaderCircle,
  Scale,
  ShieldCheck,
  Stethoscope,
  TriangleAlert,
} from "lucide-react";
import { FaixaSelo } from "../componentes/Faixa";
import { useSaude } from "../dados";
import { cor, FAIXAS, inteiro, pct } from "../formatar";

const nf = (casas: number) => new Intl.NumberFormat("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });

export function Modelo() {
  const saude = useSaude();

  if (!saude) {
    return (
      <div className="carregando">
        <LoaderCircle className="girando" aria-hidden /> Carregando…
      </div>
    );
  }

  const m = saude.metricas_teste_2023;
  const calibracao = FAIXAS.filter((f) => saude.faixas_teste_2023[f]).map((f) => ({
    faixa: f,
    Previsto: +(saude.faixas_teste_2023[f].prob_prevista * 100).toFixed(1),
    Observado: +(saude.faixas_teste_2023[f].abandono_real * 100).toFixed(1),
  }));
  const eixo = { fontSize: 12, fill: cor("texto-3") };
  const cortes = Object.fromEntries(saude.cortes_faixas);
  const pacientesTeste = Object.values(saude.faixas_teste_2023).reduce((s, f) => s + f.pacientes, 0);

  return (
    <div className="entrar-tela">
      <header className="cabecalho">
        <div>
          <h1>Sobre o modelo</h1>
          <p>Teste com {inteiro(pacientesTeste)} pacientes de 2023, fora do treino.</p>
        </div>
        <span className="pilula-info">
          <CalendarRange size={16} aria-hidden /> Versão {saude.versao} · treino {saude.anos_treino}
        </span>
      </header>

      <section className="indicadores" aria-label="Métricas do teste de 2023">
        <article className="cartao indicador">
          <div className="indicador-topo">Alto e Muito alto</div>
          <strong className="indicador-numero numero">{pct(m.recall)}</strong>
          <p className="indicador-sub">dos abandonos, em {pct(m.priorizados)} dos pacientes</p>
        </article>
        <article className="cartao indicador">
          <div className="indicador-topo">AUC</div>
          <strong className="indicador-numero numero">{nf(3).format(m.auc)}</strong>
          <p className="indicador-sub">chance de quem abandona vir antes na fila</p>
        </article>
        <article className="cartao indicador">
          <div className="indicador-topo">Previsto × real</div>
          <strong className="indicador-numero numero">
            {pct(m.prob_media_prevista)} <small>× {pct(m.abandono_real)}</small>
          </strong>
          <p className="indicador-sub">abandono médio em 2023</p>
        </article>
        <article className="cartao indicador">
          <div className="indicador-topo">KS e Brier</div>
          <strong className="indicador-numero numero">
            {nf(3).format(m.ks)} <small>· {nf(3).format(m.brier)}</small>
          </strong>
          <p className="indicador-sub">separação e erro das probabilidades</p>
        </article>
      </section>

      <div className="modelo-grade">
        <section className="cartao">
          <div className="cartao-titulo">
            <div>
              <h2>Calibração por faixa</h2>
              <p>Previsto e real em 2023 (%)</p>
            </div>
          </div>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={calibracao} margin={{ left: -12, right: 8, top: 8, bottom: 4 }}>
              <CartesianGrid vertical={false} stroke={cor("borda")} />
              <XAxis dataKey="faixa" tick={eixo} axisLine={false} tickLine={false} />
              <YAxis tick={eixo} axisLine={false} tickLine={false} unit="%" />
              <Tooltip
                formatter={(v) => `${nf(1).format(Number(v))}%`}
                contentStyle={{ borderRadius: 12, fontSize: 13 }}
                cursor={{ fill: cor("superficie-3") }}
              />
              <Legend
                iconType="circle"
                iconSize={9}
                wrapperStyle={{ fontSize: 13 }}
                itemSorter={(item) => (item.value === "Previsto" ? 0 : 1)}
              />
              <Bar dataKey="Previsto" fill={cor("marca-700")} radius={[8, 8, 0, 0]} barSize={26} />
              <Bar dataKey="Observado" fill={cor("acento-400")} radius={[8, 8, 0, 0]} barSize={26} />
            </BarChart>
          </ResponsiveContainer>
          <p className="nota">Diferença máxima de 0,7 ponto percentual.</p>
        </section>

        <section className="cartao">
          <div className="cartao-titulo">
            <div>
              <h2>
                <Scale size={18} aria-hidden /> As faixas de risco
              </h2>
              <p>Início de cada faixa e abandonos de 2023</p>
            </div>
          </div>
          <ul className="faixas-lista">
            {FAIXAS.map((f) => {
              const t = saude.faixas_teste_2023[f];
              return (
                <li key={f}>
                  <FaixaSelo faixa={f} />
                  <span className="faixas-corte">{cortes[f] ? `a partir de ${pct(cortes[f])}` : "abaixo de " + pct(cortes.Moderado)}</span>
                  {t && (
                    <span className="faixas-valor">
                      <strong className="numero">{pct(t.dos_abandonos)}</strong> dos abandonos
                    </span>
                  )}
                </li>
              );
            })}
          </ul>
        </section>
      </div>

      <section className="cartao limites">
        <div className="cartao-titulo">
          <h2>
            <BookOpen size={18} aria-hidden /> Limites de uso
          </h2>
        </div>
        <ul>
          <li>
            <Stethoscope aria-hidden />
            <div>
              <strong>Não diagnostica nem prescreve.</strong> Ordena a fila; quem decide é a equipe.
            </div>
          </li>
          <li>
            <History aria-hidden />
            <div>
              <strong>Aprende com o passado.</strong> Depois de 2022, usa o nível de abandono de 2022. Retreina se o
              erro passar de 1 ponto.
            </div>
          </li>
          <li>
            <TriangleAlert aria-hidden />
            <div>
              <strong>Ficha incompleta eleva o risco.</strong> Campos como Ignorado geram aviso.
            </div>
          </li>
          <li>
            <ShieldCheck aria-hidden />
            <div>
              <strong>Dados protegidos.</strong> Treino com dados anônimos do SINAN. Nome e nascimento não ficam
              gravados.
            </div>
          </li>
        </ul>
      </section>
    </div>
  );
}
