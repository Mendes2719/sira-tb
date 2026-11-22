// Moldura das telas internas: barra lateral com o menu, topo com a data e
// o usuario, e a tela da vez no <Outlet />.

import { useState, type PointerEvent } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { CalendarDays, ClipboardPlus, Gauge, ListOrdered, LogOut, ShieldCheck } from "lucide-react";
import { useAuth } from "../auth";
import { iniciais } from "../formatar";
import { Marca } from "./Logo";

const MENU = [
  { para: "/", rotulo: "Fila de prioridade", Icone: ListOrdered },
  { para: "/novo", rotulo: "Novo caso", Icone: ClipboardPlus },
  { para: "/modelo", rotulo: "Sobre o modelo", Icone: Gauge },
];

const hoje = new Intl.DateTimeFormat("pt-BR", { weekday: "long", day: "numeric", month: "long" }).format(
  new Date(),
);

export function Layout() {
  const { usuario, sair } = useAuth();
  const navegar = useNavigate();
  const { pathname } = useLocation();

  // A barra abre quando o MOUSE (ou a caneta) entra nela e fecha quando sai.
  // O toque e ignorado de proposito: no tablet, tocar num item troca de tela
  // e a barra tem de continuar fechada. Por que um evento, e nao :hover no
  // CSS, esta explicado em base.css, na regra .lateral.aberta.
  const [aberta, setAberta] = useState(false);
  const ponteiro = (abrir: boolean) => (e: PointerEvent) => {
    if (e.pointerType !== "touch") setAberta(abrir);
  };

  async function aoSair() {
    await sair();
    navegar("/login", { replace: true });
  }

  return (
    <div className="app">
      <aside
        className={aberta ? "lateral aberta" : "lateral"}
        onPointerEnter={ponteiro(true)}
        onPointerLeave={ponteiro(false)}
      >
        <NavLink to="/" className="marca" aria-label="SIRA-TB, início">
          <Marca />
        </NavLink>

        <nav className="menu" aria-label="Principal">
          {MENU.map(({ para, rotulo, Icone }) => (
            <NavLink
              key={para}
              to={para}
              end={para === "/"}
              title={rotulo}
              aria-label={rotulo}
              // o detalhe de um caso faz parte da fila: o item continua aceso la
              className={({ isActive }) =>
                isActive || (para === "/" && pathname.startsWith("/casos")) ? "active" : undefined
              }
            >
              <Icone size={20} aria-hidden />
              <span>{rotulo}</span>
            </NavLink>
          ))}
        </nav>

        {/* RNF08: o limite de uso fica visivel em todas as telas */}
        <div className="lateral-aviso">
          <strong title="Apoio à decisão">
            <ShieldCheck size={18} aria-hidden />
            <span>Apoio à decisão</span>
          </strong>
          <p>Não diagnostica nem prescreve. Quem decide é a equipe.</p>
        </div>
      </aside>

      <main className="principal">
        <div className="topo">
          <span className="pilula-info">
            <CalendarDays size={16} aria-hidden />
            {hoje}
          </span>
          <div className="usuario">
            <span className="avatar" aria-hidden>
              {iniciais(usuario?.nome ?? "")}
            </span>
            <span className="usuario-nome">{usuario?.nome}</span>
            <button className="botao botao-fantasma botao-icone" onClick={aoSair} title="Sair" aria-label="Sair">
              <LogOut size={18} aria-hidden />
            </button>
          </div>
        </div>
        <Outlet />
      </main>
    </div>
  );
}
