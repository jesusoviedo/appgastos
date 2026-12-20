import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { api } from "./api";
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
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </ConfigContext.Provider>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Root />
  </StrictMode>,
);
