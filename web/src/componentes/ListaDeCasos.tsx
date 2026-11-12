// Lista curta de casos (data, numero, risco e faixa), cada um levando ao
// detalhe. Usada no historico do paciente e no resultado da busca por nome.

import { Link } from "react-router-dom";
import { ChevronRight } from "lucide-react";
import type { CasoLinha } from "../api";
import { data, pct } from "../formatar";
import { FaixaSelo } from "./Faixa";

export function ListaDeCasos({ casos }: { casos: CasoLinha[] }) {
  return (
    <ul className="casos-curtos">
      {casos.map((c) => (
        <li key={c.id}>
          <Link to={`/casos/${c.id}`}>
            <span className="casos-curtos-data numero">{data(c.data_notificacao)}</span>
            <span className="casos-curtos-id">Caso {c.identificador}</span>
            <span className="casos-curtos-prob numero">{pct(c.probabilidade)}</span>
            <FaixaSelo faixa={c.faixa} />
            <ChevronRight size={18} aria-hidden />
          </Link>
        </li>
      ))}
    </ul>
  );
}
