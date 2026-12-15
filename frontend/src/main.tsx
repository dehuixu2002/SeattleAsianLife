import "leaflet/dist/leaflet.css";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { createPlacesApiClient } from "./api";
import "./styles/app.css";

const rootElement = document.getElementById("root");
if (!rootElement) {
  throw new Error("Root container element '#root' was not found.");
}

const localMode = rootElement.dataset.salMode;
const apiClient = localMode ? createPlacesApiClient({ mode: "live", apiBaseUrl: "" }) : undefined;

createRoot(rootElement).render(
  <StrictMode>
    <App apiClient={apiClient} demo={localMode === "demo"} />
  </StrictMode>,
);
