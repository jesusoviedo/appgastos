import { Fragment, useEffect, useState } from "react";
import { Link, NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { api } from "./api";
import { useDismissedAlerts } from "./alerts";
import { useAuth } from "./components/auth";
import OfflineBanner from "./components/OfflineBanner";
import { useAsync } from "./hooks";
import Accounts from "./pages/Accounts";
import Budgets from "./pages/Budgets";
import Categories from "./pages/Categories";
import Compare from "./pages/Compare";
import Dashboard from "./pages/Dashboard";
import Debts from "./pages/Debts";
import Expenses from "./pages/Expenses";
import Goals from "./pages/Goals";
import ImportPage from "./pages/Import";
import NetWorthPage from "./pages/NetWorth";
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
  { to: "/patrimonio", label: "Patrimonio" },
  { to: "/gastos", label: "Gastos" },
  { to: "/ingresos", label: "Ingresos" },
  { to: "/presupuestos", label: "Presupuestos" },
  { to: "/cuentas", label: "Cuentas" },
  { to: "/metas", label: "Metas de ahorro" },
  { to: "/deudas", label: "Deudas" },
  { to: "/categorias", label: "Categorías" },
  { to: "/etiquetas", label: "Etiquetas" },
  { to: "/importar", label: "Importar" },
];

/** Primer enlace de cada grupo del menú lateral: informes, movimientos y organización. */
const GROUP_START = new Set(["/gastos", "/categorias"]);

/** En el celular, Resumen, Gastos e Ingresos van en la barra inferior y el resto en "Más". */
const PRIMARY = ["/", "/gastos", "/ingresos"];

/** Barra inferior para el celular: lo más usado a mano, el resto en "Más", y un botón para cargar gastos. */
function MobileNav({ alertCount }: { alertCount: number }) {
  const auth = useAuth();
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
          {auth.required && (
            <button type="button" className="ghost sheet-logout" role="menuitem" onClick={auth.logout}>
              Cerrar sesión{auth.username ? ` (${auth.username})` : ""}
            </button>
          )}
        </div>
      )}
      <nav className="tabbar" aria-label="Navegación principal">
        <NavLink to="/" end>
          Resumen{alertCount > 0 && <span className="count-badge" aria-label={`${alertCount} alerta(s)`}>{alertCount}</span>}
        </NavLink>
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

/** Alertas del mes actual que todavía no se descartaron, para el contador del menú. */
function useAlertCount(): number {
  const alerts = useAsync(() => api.alerts(), []);
  const { dismissed } = useDismissedAlerts();
  return (alerts.data?.items ?? []).filter((item) => !dismissed.has(item.id)).length;
}

export default function App() {
  const auth = useAuth();
  const alertCount = useAlertCount();
  // Al cambiar de pantalla (por ejemplo desde un gráfico), se vuelve arriba.
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);

  return (
    <div className="layout">
      <nav className="sidebar">
        <div className="brand">
          <img src="/favicon.svg" alt="" width={30} height={30} />
          Pirapire
        </div>
        {LINKS.map((link, index) => (
          <Fragment key={link.to}>
            {GROUP_START.has(link.to) && index > 0 && <hr className="nav-sep" />}
            <NavLink to={link.to} end={link.end}>
              {link.label}
              {link.to === "/" && alertCount > 0 && (
                <span className="count-badge" aria-label={`${alertCount} alerta(s)`}>{alertCount}</span>
              )}
            </NavLink>
          </Fragment>
        ))}
        {auth.required && (
          <button type="button" className="sidebar-logout" onClick={auth.logout}>
            Cerrar sesión{auth.username ? ` (${auth.username})` : ""}
          </button>
        )}
      </nav>
      <main className="content">
        <OfflineBanner />
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/anual" element={<Yearly />} />
          <Route path="/comparar" element={<Compare />} />
          <Route path="/proyeccion" element={<ProjectionPage />} />
          <Route path="/patrimonio" element={<NetWorthPage />} />
          <Route path="/gastos" element={<Expenses />} />
          <Route path="/ingresos" element={<Incomes />} />
          <Route path="/presupuestos" element={<Budgets />} />
          <Route path="/cuentas" element={<Accounts />} />
          <Route path="/metas" element={<Goals />} />
          <Route path="/deudas" element={<Debts />} />
          <Route path="/categorias" element={<Categories />} />
          <Route path="/etiquetas" element={<Tags />} />
          <Route path="/etiquetas/:id" element={<TagDetailPage />} />
          <Route path="/importar" element={<ImportPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      <MobileNav alertCount={alertCount} />
    </div>
  );
}
