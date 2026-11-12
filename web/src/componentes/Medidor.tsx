// Medidor em semicirculo da probabilidade de abandono.
//
// O arco e dividido nas quatro faixas de risco, com os cortes reais do
// modelo (vindos de /saude). O trecho ate a probabilidade do paciente fica
// aceso, o resto apagado: da para ver de relance quais faixas ele ja passou.
// A escala e linear de 0 a 100%; por isso "Muito alto" ocupa mais da metade
// do arco, e isso e verdade: comeca em 48%.
//
// 11/11: o trecho apagado virou branco translucido. Antes era a cor da
// propria faixa a 22%, o que funcionava sobre o petroleo. Sobre o azul da
// paleta nova, vermelho a 22% vira um roxo sujo e ambar vira um verde-oliva:
// cores que nao existem na escala e que pareciam uma quinta faixa. Os cortes
// continuam visiveis pelas folgas entre os trechos.

import { classeFaixa, cor, FAIXAS } from "../formatar";

const CX = 100;
const CY = 100;
const R = 80;

function ponto(fracao: number) {
  const angulo = Math.PI * (1 - fracao);
  return [CX + R * Math.cos(angulo), CY - R * Math.sin(angulo)];
}

function arco(de: number, ate: number) {
  const [x1, y1] = ponto(de);
  const [x2, y2] = ponto(ate);
  return `M ${x1} ${y1} A ${R} ${R} 0 0 1 ${x2} ${y2}`;
}

interface Props {
  probabilidade: number;
  /** [["Moderado", 0.109], ["Alto", 0.235], ["Muito alto", 0.481]] */
  cortes: [string, number][];
}

export function Medidor({ probabilidade, cortes }: Props) {
  const inicios = [0, ...cortes.map(([, c]) => c)];
  const trechos = FAIXAS.map((faixa, i) => ({
    faixa,
    de: inicios[i] ?? 1,
    ate: inicios[i + 1] ?? 1,
  })).filter((t) => t.ate > t.de);

  const folga = 0.006; // espaco entre as faixas
  const [mx, my] = ponto(probabilidade);

  return (
    <svg viewBox="0 0 200 112" className="medidor" role="img" aria-label="Medidor de risco por faixa">
      {trechos.map(({ faixa, de, ate }) => {
        const c = cor(classeFaixa(faixa));
        const aceso = Math.min(ate, probabilidade);
        return (
          <g key={faixa}>
            <path d={arco(de + folga, ate - folga)} stroke="#fff" strokeOpacity={0.16} strokeWidth={14} fill="none" strokeLinecap="round" />
            {aceso > de + folga && (
              <path d={arco(de + folga, aceso)} stroke={c} strokeWidth={14} fill="none" strokeLinecap="round" />
            )}
          </g>
        );
      })}
      <circle cx={mx} cy={my} r={10} strokeWidth={4} style={{ fill: "var(--marca-900)", stroke: "var(--texto-sobre-escuro)" }} />
    </svg>
  );
}
