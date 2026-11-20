// Tela de login (RF09). Do lado esquerdo, o porque do sistema em tres
// numeros do proprio projeto; do direito, o formulario.
//
// 11/11, retoques pedidos pelo Murilo:
//   - sairam os aneis concentricos do fundo ("circulos com cara de IA"). No
//     lugar entraram os pulmoes da marca, enormes e cortados pela borda do
//     painel. E enfeite, mas e o desenho do projeto, e nao um padrao generico.
//   - os tres numeros perderam as caixas de vidro (fundo translucido com
//     borda), outro cacoete de tela pronta. Ficaram so os numeros.

import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { ArrowRight, CircleAlert, Eye, EyeOff, Info, KeyRound, LoaderCircle } from "lucide-react";
import { ErroApi } from "../api";
import { useAuth } from "../auth";
import { rotulo } from "../formatar";
import { Marca } from "../componentes/Logo";

export function Login() {
  const { usuario, entrar, expirou } = useAuth();
  const navegar = useNavigate();
  const destino = (useLocation().state as { de?: string } | null)?.de ?? "/";

  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [verSenha, setVerSenha] = useState(false);
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);

  if (usuario) return <Navigate to={destino} replace />;

  async function aoEnviar(e: FormEvent) {
    e.preventDefault();
    if (!email.trim() || !senha) {
      setErro("Informe o e-mail e a senha.");
      return;
    }
    setEnviando(true);
    setErro("");
    try {
      await entrar(email, senha);
      navegar(destino, { replace: true });
    } catch (falha) {
      setErro(falha instanceof ErroApi ? rotulo(String(falha.detalhe)) : "Não foi possível entrar.");
      setEnviando(false);
    }
  }

  return (
    <div className="login">
      <section className="login-painel" aria-label="Sobre o SIRA-TB">
        <div className="marca">
          <Marca />
        </div>
        <div className="login-chamada">
          <h1>Quem precisa de tratamento observado primeiro?</h1>
          <p>Risco de abandono do tratamento de tuberculose, calculado já na notificação.</p>
        </div>
        <dl className="login-numeros">
          <div>
            <dt>dos abandonos nos 30% de maior risco</dt>
            <dd className="numero">64%</dd>
          </div>
          <div>
            <dt>casos do SINAN no treino do modelo</dt>
            {/* o modelo final foi treinado com 2015 a 2022 (585.912 casos); 2023 ficou para o teste */}
            <dd className="numero">586 mil</dd>
          </div>
          <div>
            <dt>de AUC no teste com pacientes de 2023</dt>
            <dd className="numero">0,789</dd>
          </div>
        </dl>
        {/* so os pulmoes, numa cor: com o arco colorido da marca o enfeite ficava
            confuso naquele tamanho e manchava o azul do painel */}
        <img className="login-enfeite" src="/marca-traco.svg" alt="" aria-hidden draggable={false} />
      </section>

      <section className="login-formulario">
        <form onSubmit={aoEnviar} noValidate>
          <h2>Entrar</h2>
          <p className="login-sub">Só para equipes de saúde cadastradas.</p>

          {expirou && !erro && (
            <div className="alerta alerta-info" role="status">
              <Info size={18} aria-hidden /> Sessão encerrada. Entre de novo.
            </div>
          )}
          {erro && (
            <div className="alerta alerta-erro" role="alert">
              <CircleAlert size={18} aria-hidden /> {erro}
            </div>
          )}

          <div className="campo">
            <label className="campo-rotulo" htmlFor="email">
              E-mail
            </label>
            <input
              id="email"
              type="email"
              className="entrada"
              autoComplete="username"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              aria-invalid={erro ? true : undefined}
              autoFocus
            />
          </div>

          <div className="campo">
            <label className="campo-rotulo" htmlFor="senha">
              Senha
            </label>
            <div className="senha">
              <input
                id="senha"
                type={verSenha ? "text" : "password"}
                className="entrada"
                autoComplete="current-password"
                value={senha}
                onChange={(e) => setSenha(e.target.value)}
                aria-invalid={erro ? true : undefined}
              />
              <button
                type="button"
                className="botao botao-fantasma botao-icone"
                onClick={() => setVerSenha((v) => !v)}
                aria-label={verSenha ? "Esconder senha" : "Mostrar senha"}
                aria-pressed={verSenha}
              >
                {verSenha ? <EyeOff size={18} aria-hidden /> : <Eye size={18} aria-hidden />}
              </button>
            </div>
          </div>

          <button type="submit" className="botao botao-primario login-botao" disabled={enviando}>
            {enviando ? <LoaderCircle size={18} className="girando" aria-hidden /> : null}
            {enviando ? "Entrando…" : "Entrar"}
            {!enviando && <ArrowRight size={18} aria-hidden />}
          </button>

          <div className="login-rodape">
            <span className="chip-icone" aria-hidden>
              <KeyRound size={18} />
            </span>
            <p>
              <strong>Não tem acesso?</strong>
              <span>Peça ao administrador da secretaria.</span>
            </p>
          </div>
        </form>
      </section>
    </div>
  );
}
