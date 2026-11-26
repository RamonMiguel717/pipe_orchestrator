import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { App } from "./App";
import { AuthGate } from "./auth/AuthGate";
import { consumeTokenFromLocation } from "./auth/token";
import "./styles.css";

// `pipeorc ui` abre /#token=…: guarda o token e limpa a URL antes de montar o roteador.
consumeTokenFromLocation();

const container = document.getElementById("root");
if (!container) throw new Error("#root não encontrado");

createRoot(container).render(
  <StrictMode>
    <BrowserRouter>
      <AuthGate>
        <App />
      </AuthGate>
    </BrowserRouter>
  </StrictMode>,
);
