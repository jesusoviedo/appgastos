import { Fragment, useEffect, useState } from "react";
import { Link, NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import Accounts from "./pages/Accounts";
import Budgets from "./pages/Budgets";
import Categories from "./pages/Categories";
import Compare from "./pages/Compare";
import Dashboard from "./pages/Dashboard";
import Expenses from "./pages/Expenses";
import ImportPage from "./pages/Import";
import Incomes from "./pages/Incomes";
import ProjectionPage from "./pages/Projection";
import TagDetailPage from "./pages/TagDetail";
import Tags from "./pages/Tags";
import Yearly from "./pages/Yearly";

const LINKS = [
  { to: "/", label: "Resumen mensual", end: true },
  { to: "/anual", label: "Vista anual" },
  { to: "/comparar", label: "Comparar periodos" },
  { to: "/proyeccion", label: "Proyección" },
  { to: "/gastos", label: "Gastos" },
  { to: "/ingresos", label: "Ingresos" },
  { to: "/presupuestos", label: "Presupuestos" },
  { to: "/cuentas", label: "Cuentas" },
  { to: "/categorias", label: "Categorías" },
  { to: "/etiquetas", label: "Etiquetas" },
  { to: "/importar", label: "Importar" },
];

/** Primer enlace de cada grupo del menú lateral: informes, movimientos y organización. */
const GROUP_START = new Set(["/gastos", "/categorias"]);

/** En el celular, Resumen, Gastos e Ingresos van en la barra inferior y el resto en "Más". */
const PRIMARY = ["/", "/gastos", "/ingresos"];

/** Barra inferior para el celular: lo más usado a mano, el resto en "Más", y un botón para cargar gastos. */
function MobileNav() {
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const extras = LINKS.filter((link) => !PRIMARY.includes(link.to));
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
        {LINKS.map((link, index) => (
          <Fragment key={link.to}>
            {GROUP_START.has(link.to) && index > 0 && <hr className="nav-sep" />}
            <NavLink to={link.to} end={link.end}>
              {link.label}
            </NavLink>
          </Fragment>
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
          <Route path="/presupuestos" element={<Budgets />} />
          <Route path="/cuentas" element={<Accounts />} />
          <Route path="/categorias" element={<Categories />} />
          <Route path="/etiquetas" element={<Tags />} />
          <Route path="/etiquetas/:id" element={<TagDetailPage />} />
          <Route path="/importar" element={<ImportPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      <MobileNav />
    </div>
  );
}
