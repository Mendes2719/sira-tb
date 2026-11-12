// Comunicacao com a API do SIRA-TB.
//
// Todas as chamadas passam por pedir(), que poe o token de login no
// cabecalho e transforma resposta de erro em ErroApi. Os tipos abaixo
// espelham o que a API devolve (ver api/api.py).

const BASE = import.meta.env.VITE_API_URL ?? "/api";
const CHAVE_TOKEN = "sira.token";

// ---------- Tipos ----------

export type TipoCampo = "data" | "numero" | "municipio" | "escolaridade" | "categoria";

export interface Campo {
  tipo: TipoCampo;
  descricao: string;
  obrigatorio: boolean;
  valores?: string[];
}

export type Campos = Record<string, Campo>;

export interface Fator {
  fator: string;
  valor: string | number;
  efeito: "aumenta" | "reduz";
  pontos_percentuais: number;
  peso: number;
}

export interface Resultado {
  probabilidade: number;
  faixa: string;
  percentil: number;
  probabilidade_base: number;
  fatores: Fator[];
  avisos: string[];
}

export interface CasoLinha {
  id: number;
  identificador: string;
  /** forma curta do codigo do paciente ("P-7F3A-9C21"); o nome nunca sai da API */
  paciente: string | null;
  data_notificacao: string;
  municipio_codigo: string | null;
  municipio: string | null;
  uf: string | null;
  probabilidade: number;
  faixa: string;
  fator_principal: Fator | null;
}

export interface CasoDetalhe extends CasoLinha {
  percentil: number;
  posicao: number;
  total: number;
  dados: Record<string, string | number>;
  resultado: Resultado;
  /** outros casos do mesmo paciente, do mais recente para o mais antigo */
  outros_casos: CasoLinha[];
  versao_modelo: string;
  criado_em: string;
  criado_por: string;
}

export interface Usuario {
  id: number;
  nome: string;
  email: string;
}

export interface Municipio {
  codigo: string;
  nome: string;
  uf: string;
}

export interface FaixaTeste {
  pacientes: number;
  abandono_real: number;
  prob_prevista: number;
  abandonos: number;
  dos_abandonos: number;
}

export interface Saude {
  versao: string;
  treinado_em: string;
  anos_treino: string;
  metricas_teste_2023: Record<string, number>;
  cortes_faixas: [string, number][];
  faixas_teste_2023: Record<string, FaixaTeste>;
}

export interface Filtros {
  faixa: string[];
  inicio?: string;
  fim?: string;
  municipio?: string;
}

// ---------- Token de login ----------

export const token = {
  ler: () => localStorage.getItem(CHAVE_TOKEN),
  salvar: (t: string) => localStorage.setItem(CHAVE_TOKEN, t),
  apagar: () => localStorage.removeItem(CHAVE_TOKEN),
};

// Avisado quando a API recusa o token (sessao expirada ou encerrada).
// O AuthProvider escuta e manda o usuario de volta para o login.
export const EVENTO_SESSAO_EXPIRADA = "sira:sessao-expirada";

// ---------- Erros ----------

// Erro de validacao do FastAPI: lista com o campo (loc) e a mensagem
export interface ErroDeCampo {
  loc: (string | number)[];
  msg: string;
  type: string;
}

export class ErroApi extends Error {
  status: number;
  detalhe: string | ErroDeCampo[];

  constructor(status: number, detalhe: string | ErroDeCampo[]) {
    super(typeof detalhe === "string" ? detalhe : "Dados inválidos");
    this.status = status;
    this.detalhe = detalhe;
  }
}

async function pedir<T>(caminho: string, opcoes: RequestInit = {}): Promise<T> {
  const t = token.ler();
  const cabecalhos = new Headers(opcoes.headers);
  if (t) cabecalhos.set("Authorization", `Bearer ${t}`);

  let resposta: Response;
  try {
    resposta = await fetch(BASE + caminho, { ...opcoes, headers: cabecalhos });
  } catch {
    throw new ErroApi(0, "Sem conexão com a API.");
  }

  if (resposta.status === 401 && caminho !== "/auth/login") {
    token.apagar();
    window.dispatchEvent(new Event(EVENTO_SESSAO_EXPIRADA));
  }
  if (!resposta.ok) {
    const corpo = await resposta.json().catch(() => ({}));
    throw new ErroApi(resposta.status, corpo.detail ?? `Erro ${resposta.status}`);
  }
  if (resposta.status === 204) return undefined as T;
  return resposta.json() as Promise<T>;
}

function enviarJson(dados: unknown): RequestInit {
  return {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(dados),
  };
}

// ---------- Rotas ----------

export const api = {
  // O login usa o formulario padrao do OAuth2 (username/password), o mesmo
  // do botao "Authorize" da documentacao da API.
  entrar: (email: string, senha: string) =>
    pedir<{ access_token: string; usuario: Usuario }>("/auth/login", {
      method: "POST",
      body: new URLSearchParams({ username: email, password: senha }),
    }),
  sair: () => pedir<void>("/auth/logout", { method: "POST" }),
  eu: () => pedir<Usuario>("/auth/eu"),

  saude: () => pedir<Saude>("/saude"),
  campos: () => pedir<Campos>("/campos"),
  municipios: (busca: string) =>
    pedir<Municipio[]>(`/municipios?${new URLSearchParams({ busca })}`),

  criarCaso: (dados: Record<string, unknown>) => pedir<CasoDetalhe>("/casos", enviarJson(dados)),
  caso: (id: string | number) => pedir<CasoDetalhe>(`/casos/${id}`),
  // POST: nome e nascimento vao no corpo, nunca no endereco (que fica em log)
  buscarPaciente: (nome: string, nascimento: string) =>
    pedir<CasoLinha[]>("/casos/busca-paciente", enviarJson({ nome, nascimento })),
  listarCasos: (f: Filtros) => {
    const q = new URLSearchParams();
    f.faixa.forEach((x) => q.append("faixa", x));
    if (f.inicio) q.set("inicio", f.inicio);
    if (f.fim) q.set("fim", f.fim);
    if (f.municipio) q.set("municipio", f.municipio);
    return pedir<CasoLinha[]>(`/casos?${q}`);
  },
};
