import { classeFaixa } from "../formatar";

/** Selo colorido da faixa de risco. A cor sempre vem com o nome escrito. */
export function FaixaSelo({ faixa, grande = false }: { faixa: string; grande?: boolean }) {
  return <span className={`faixa ${classeFaixa(faixa)} ${grande ? "faixa-g" : ""}`}>{faixa}</span>;
}
