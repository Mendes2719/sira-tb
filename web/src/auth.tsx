// Estado de login compartilhado por todas as telas (RF09).
//
// O token fica no localStorage para o login sobreviver a um recarregar da
// pagina. Ao abrir o sistema, se houver token, /auth/eu confirma que ele
// ainda vale. Se a API recusar o token em qualquer momento (expirou ou
// houve logout), api.ts dispara EVENTO_SESSAO_EXPIRADA e este contexto
// leva o usuario de volta para o login.

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { LoaderCircle } from "lucide-react";
import { api, EVENTO_SESSAO_EXPIRADA, token, type Usuario } from "./api";

interface ContextoAuth {
  usuario: Usuario | null;
  expirou: boolean;
  entrar: (email: string, senha: string) => Promise<void>;
  sair: () => Promise<void>;
}

const Contexto = createContext<ContextoAuth | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [usuario, setUsuario] = useState<Usuario | null>(null);
  const [carregando, setCarregando] = useState(() => token.ler() !== null);
  const [expirou, setExpirou] = useState(false);

  // recarregou a pagina com token guardado: confere se ainda vale
  useEffect(() => {
    if (!token.ler()) return;
    api
      .eu()
      .then(setUsuario)
      .catch(() => token.apagar())
      .finally(() => setCarregando(false));
  }, []);

  useEffect(() => {
    const aoExpirar = () => {
      setUsuario(null);
      setExpirou(true);
    };
    window.addEventListener(EVENTO_SESSAO_EXPIRADA, aoExpirar);
    return () => window.removeEventListener(EVENTO_SESSAO_EXPIRADA, aoExpirar);
  }, []);

  async function entrar(email: string, senha: string) {
    const resposta = await api.entrar(email, senha);
    token.salvar(resposta.access_token);
    setExpirou(false);
    setUsuario(resposta.usuario);
  }

  async function sair() {
    try {
      await api.sair(); // a API invalida o token: ele nao serve mais nem copiado
    } finally {
      token.apagar();
      setUsuario(null);
    }
  }

  if (carregando) {
    return (
      <div className="carregando" style={{ minHeight: "100vh" }}>
        <LoaderCircle className="girando" aria-hidden /> Carregando…
      </div>
    );
  }

  return <Contexto.Provider value={{ usuario, expirou, entrar, sair }}>{children}</Contexto.Provider>;
}

export function useAuth() {
  const contexto = useContext(Contexto);
  if (!contexto) throw new Error("useAuth fora do AuthProvider");
  return contexto;
}

/** Envolve as telas internas: sem login, vai para /login e volta depois. */
export function Protegida({ children }: { children: ReactNode }) {
  const { usuario } = useAuth();
  const local = useLocation();
  if (!usuario) return <Navigate to="/login" replace state={{ de: local.pathname + local.search }} />;
  return children;
}
