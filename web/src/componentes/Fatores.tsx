// Os fatores que mais pesaram na estimativa (RF06, RF11).
//
// Barras divergentes a partir do zero: para a direita o que aumentou o
// risco, para a esquerda o que reduziu. O tamanho e o efeito em pontos
// percentuais, na mesma escala para todos os fatores do paciente.
// Cada linha tambem diz em texto "aumenta" ou "reduz": a cor nao e a unica pista.

import { Info } from "lucide-react";
import type { Fator } from "../api";
import { pct, pp, rotulo, valorDoFator } from "../formatar";

interface Props {
  fatores: Fator[];
  base: number;
  /** nome do municipio do caso, para mostrar no lugar do codigo IBGE */
  municipio?: string | null;
}

export function Fatores({ fatores, base, municipio }: Props) {
  const maior = Math.max(...fatores.map((f) => Math.abs(f.pontos_percentuais)), 1);

  return (
    <div>
      <ul className="fatores">
        {fatores.map((f) => {
          const largura = (Math.abs(f.pontos_percentuais) / maior) * 100;
          return (
            <li key={f.fator} className={`fator ${f.efeito}`}>
              <div className="fator-texto">
                <strong>{rotulo(f.fator)}</strong>
                <span>{valorDoFator(f, municipio)}</span>
              </div>
              <div className="fator-barra" aria-hidden>
                <div className="fator-lado esquerdo">
                  {f.efeito === "reduz" && <i style={{ width: `${largura}%` }} />}
                </div>
                <div className="fator-lado direito">
                  {f.efeito === "aumenta" && <i style={{ width: `${largura}%` }} />}
                </div>
              </div>
              <div className="fator-valor numero">
                {pp(f.pontos_percentuais)}
                <small>{f.efeito}</small>
              </div>
            </li>
          );
        })}
      </ul>
      <p className="fatores-nota">
        <Info size={16} aria-hidden />
        <span>
          Parte de {pct(base)}, a média histórica. Os valores não somam o total.
        </span>
      </p>
    </div>
  );
}
