// Formatacao de numeros, datas e textos para a tela, em portugues.

const pctFmt = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const intFmt = new Intl.NumberFormat("pt-BR");

/** 0.6108 -> "61,1%" */
export const pct = (p: number) => `${pctFmt.format(p * 100)}%`;

/** 26.7 -> "+26,7 p.p."  e  -3.9 -> "−3,9 p.p." (sinal de menos tipografico) */
export const pp = (v: number) => `${v >= 0 ? "+" : "−"}${pctFmt.format(Math.abs(v))} p.p.`;

export const inteiro = (n: number) => intFmt.format(n);

/** "2026-09-10" -> "10/09/2026". Lido a mao para o fuso nao trocar o dia. */
export function data(iso: string) {
  const [a, m, d] = iso.slice(0, 10).split("-");
  return `${d}/${m}/${a}`;
}

/** "2026-11-09T14:32:05" -> "09/11/2026 às 14:32" */
export function dataHora(iso: string) {
  return `${data(iso)} às ${iso.slice(11, 16)}`;
}

/** "Muito alto" -> "muito-alto", o nome da classe CSS da faixa */
export const classeFaixa = (faixa: string) => faixa.toLowerCase().replace(/\s+/g, "-");

export const FAIXAS = ["Baixo", "Moderado", "Alto", "Muito alto"];

/** Le uma cor dos tokens CSS (tokens.css), para os graficos usarem a mesma paleta. */
export function cor(nome: string) {
  return getComputedStyle(document.documentElement).getPropertyValue(`--${nome}`).trim();
}

export const corFaixa = (faixa: string) => cor(classeFaixa(faixa));

// Os valores vem do modelo sem acento (as categorias do SINAN foram
// gravadas assim no treino e precisam continuar iguais para o modelo
// reconhecer). A tela acentua so na hora de mostrar. Palavra que nao
// estiver aqui aparece como veio: um retreino com categoria nova nao
// quebra nada, so aparece sem acento.
const ACENTOS: Record<string, string> = {
  Nao: "Não", nao: "não", Indigena: "Indígena", Pos: "Pós", obito: "óbito", apos: "após",
  Transferencia: "Transferência", Detectavel: "Detectável", detectavel: "detectável",
  sensivel: "sensível", serie: "série", Medio: "Médio", Raca: "Raça", clinica: "clínica",
  Clinica: "Clínica", torax: "tórax", alcool: "álcool", ilicitas: "ilícitas", Doenca: "Doença",
  Situacao: "Situação", Numero: "Número", Municipio: "Município", municipio: "município",
  residencia: "residência", codigo: "código", notificacao: "notificação",
  diagnostico: "diagnóstico", inicio: "início", historico: "histórico",
  invalido: "inválido", valido: "válido", obrigatorios: "obrigatórios", Sessao: "Sessão",
};

export function rotulo(texto: string | number | null | undefined): string {
  if (texto === null || texto === undefined) return "";
  return String(texto)
    .replace(/\b(\d)a\b/g, "$1ª") // "1a a 4a serie" -> "1ª a 4ª série"
    .replace(/\b[A-Za-z]+\b/g, (p) => ACENTOS[p] ?? p);
}

/**
 * O valor de um fator, como a equipe reconhece. A API devolve o que foi
 * informado no formulario: a data em ISO e o municipio pelo codigo IBGE.
 * Aqui a data vira dd/mm/aaaa e o codigo vira o nome, quando o caso tem.
 */
export function valorDoFator(fator: { fator: string; valor: string | number }, municipio?: string | null) {
  const v = String(fator.valor);
  if (/^\d{4}-\d{2}-\d{2}$/.test(v)) return data(v);
  if (municipio && /^\d{6}$/.test(v) && fator.fator.startsWith("Municipio")) return municipio;
  return rotulo(v);
}

/**
 * Os avisos vem do prever.py, escritos para a linha de comando ("2 campo(s)
 * nao informado(s)..."). O prever.py fica como esta, porque o terminal
 * tambem usa; a tela reescreve os dois avisos conhecidos e mostra os outros
 * como vierem, so acentuados.
 */
export function avisoLegivel(aviso: string) {
  const campos = /^(\d+) campo\(s\) nao informado\(s\)/.exec(aviso);
  if (campos) {
    const n = Number(campos[1]);
    return `${n} ${n === 1 ? "campo" : "campos"} como Ignorado. Ficha incompleta eleva o risco.`;
  }
  if (aviso.startsWith("municipio sem casos no historico")) {
    return "Município sem histórico. Usada a taxa nacional.";
  }
  const texto = rotulo(aviso);
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}

/** "Joana da Silva" -> "JS" */
export function iniciais(nome: string) {
  const partes = nome.trim().split(/\s+/).filter((p) => p.length > 2 || /^[A-Z]/.test(p));
  return ((partes[0]?.[0] ?? "") + (partes.length > 1 ? partes[partes.length - 1][0] : "")).toUpperCase();
}
