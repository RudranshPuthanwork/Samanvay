import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource/ibm-plex-serif/latin-400.css";
import "@fontsource/ibm-plex-sans/latin-400.css";
import "@fontsource/ibm-plex-sans/latin-500.css";
import "@fontsource/ibm-plex-sans/latin-600.css";
import "@fontsource/ibm-plex-mono/latin-400.css";
import "../index.css";
import "./article.css";
import { Page } from "../lib/ErrorBoundary";
import { Article } from "./Article";

const root = document.getElementById("root");
if (!root) throw new Error("Missing #root element in case-study/index.html");

createRoot(root).render(
  <StrictMode>
    <Page>
      <Article />
    </Page>
  </StrictMode>,
);
