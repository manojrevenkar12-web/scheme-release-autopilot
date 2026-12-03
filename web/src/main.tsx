import "@fontsource-variable/libre-franklin";
import "@fontsource/ibm-plex-mono/400.css";
import "./shared/theme/tokens.css";
import "./shared/theme/global.css";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./app/App";

const root = document.getElementById("root");
if (root) {
  createRoot(root).render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
}
