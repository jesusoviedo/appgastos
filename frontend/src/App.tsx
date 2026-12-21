import { useEffect, useState } from "react";
import { Link, NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import Categories from "./pages/Categories";
import Compare from "./pages/Compare";
import Dashboard from "./pages/Dashboard";
import Expenses from "./pages/Expenses";
import Incomes from "./pages/Incomes";
import ProjectionPage from "./pages/Projection";
import Yearly from "./pages/Yearly";

const LINKS = [
  { to: "/", label: "Resumen mensual", end: true },
  { to: "/anual", label: "Vista anual" },
  { to: "/comparar", label: "Comparar periodos" },
  { to: "/proyeccion", label: "Proyección" },
  { to: "/gastos", label: "Gastos" },
  { to: "/ingresos", label: "Ingresos" },
  { to: "/categorias", label: "Categorías" },
];

/** Barra inferior para el celular: lo más usado a mano, el resto en "Más", y un botón para cargar gastos. */
function MobileNav() {
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const extras = LINKS.slice(1, 4).concat(LINKS[6]);
  const extraActive = extras.some((link) => pathname.startsWith(link.to));

  useEffect(() => setOpen(false), [pathname]);
  useEffect(() => {
    if (!open) return;
    const close = (event: KeyboardEvent) => event.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [open]);

  return (
    <>
      <Link className="fab" to="/gastos" state={{ nuevo: true }} aria-label="Cargar un gasto">
        + Gasto
      </Link>
      {open && <div className="more-backdrop" onClick={() => setOpen(false)} />}
      {open && (
        <div className="more-sheet" role="menu">
          {extras.map((link) => (
            <NavLink key={link.to} to={link.to} role="menuitem">
              {link.label}
            </NavLink>
          ))}
        </div>
      )}
      <nav className="tabbar" aria-label="Navegación principal">
        <NavLink to="/" end>Resumen</NavLink>
        <NavLink to="/gastos">Gastos</NavLink>
        <NavLink to="/ingresos">Ingresos</NavLink>
        <button
          type="button"
          className={extraActive || open ? "active" : undefined}
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          Más
        </button>
      </nav>
    </>
  );
}

export default function App() {
  // Al cambiar de pantalla (por ejemplo desde un gráfico), se vuelve arriba.
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);

  return (
    <div className="layout">
      <nav className="sidebar">
        <div className="brand">AppGastos</div>
        {LINKS.map((link) => (
          <NavLink key={link.to} to={link.to} end={link.end}>
            {link.label}
          </NavLink>
        ))}
      </nav>
      <main className="content">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/anual" element={<Yearly />} />
          <Route path="/comparar" element={<Compare />} />
          <Route path="/proyeccion" element={<ProjectionPage />} />
          <Route path="/gastos" element={<Expenses />} />
          <Route path="/ingresos" element={<Incomes />} />
          <Route path="/categorias" element={<Categories />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      <MobileNav />
    </div>
  );
}
