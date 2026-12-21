import { useEffect } from "react";
import { NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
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
    </div>
  );
}
