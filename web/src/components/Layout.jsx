import { NavLink } from "react-router-dom";
import { Icon } from "./icons.jsx";
import Bell from "./Bell.jsx";

const NAV = [
  { to: "/", end: true, label: "Início", ico: Icon.home },
  { to: "/processos", label: "Processos", ico: Icon.list },
  { to: "/auditoria", label: "Auditoria", ico: Icon.scroll },
  { to: "/falhas", label: "Falhas", ico: Icon.alert },
];

export default function Layout({ titulo, subtitulo, children }) {
  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">Data<em>jud</em></span>
        </div>
        <div className="brand-sub" style={{ padding: "0 10px 10px" }}>Monitoramento processual</div>
        <nav className="nav">
          {NAV.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.end} className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}>
              <n.ico className="nav-ico" />
              <span>{n.label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="nav-foot">
          Dados do Datajud (CNJ) e do DJEN.<br />Verificação automática a cada ciclo.
        </div>
      </aside>

      <div className="main">
        <header className="topbar">
          <div>
            <h1>{titulo}</h1>
            {subtitulo && <div className="topbar-sub">{subtitulo}</div>}
          </div>
          <Bell />
        </header>
        <main className="content">{children}</main>
      </div>
    </div>
  );
}
