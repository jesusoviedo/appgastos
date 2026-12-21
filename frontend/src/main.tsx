import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { api } from "./api";
import { AuthGate } from "./components/auth";
import { ToastProvider } from "./components/toast";
import { ConfigContext, DEFAULT_CONFIG } from "./format";
import type { AppConfig } from "./types";
import "./styles.css";

function Root() {
  const [config, setConfig] = useState<AppConfig>(DEFAULT_CONFIG);
  useEffect(() => {
    api.config().then(setConfig).catch(() => undefined);
  }, []);
  return (
    <ConfigContext.Provider value={config}>
      <ToastProvider>
        <AuthGate>
          <BrowserRouter>
            <App />
          </BrowserRouter>
        </AuthGate>
      </ToastProvider>
    </ConfigContext.Provider>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Root />
  </StrictMode>,
);

// Instalable y con uso sin conexión. Solo en la versión compilada (y solo funciona en https o localhost).
if ("serviceWorker" in navigator && import.meta.env.PROD) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => undefined);
  });
}
