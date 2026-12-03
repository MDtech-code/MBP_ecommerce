import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./styles/index.css";
import App from "./App.jsx";
import { QueryClientProvider } from "@tanstack/react-query";
import { GoogleOAuthProvider } from "@react-oauth/google";
import { ApolloProvider } from "@apollo/client/react";
import { client, setupInterceptors } from "@shared/api";
import { initAuthSync, queryClient } from "@shared/lib";

// Bootstrap side-effects — run once, before React renders anything.
initAuthSync();
setupInterceptors();

const container = document.getElementById("root");

// TS null-safety: getElementById can return null.
// The guard makes the failure explicit instead of a runtime crash later.
if (!container) {
  throw new Error("Root element #root not found in index.html");
}

createRoot(container).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <ApolloProvider client={client}>
        <GoogleOAuthProvider clientId={import.meta.env.VITE_GOOGLE_CLIENT_ID}>
          <App />
        </GoogleOAuthProvider>
      </ApolloProvider>
    </QueryClientProvider>
  </StrictMode>,
);
