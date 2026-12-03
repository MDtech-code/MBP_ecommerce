// src/shared/api/client.ts
import axios, { type CreateAxiosDefaults } from "axios";
import {
  API_BASE_URL,
  API_TIMEOUT,
  AUTH_BOOTSTRAP_TIMEOUT,
} from "@shared/config";

const baseConfig: CreateAxiosDefaults = {
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
};

// Primary client (auth + 401 refresh interceptors attach here)
export const api = axios.create({
  ...baseConfig,
  timeout: API_TIMEOUT,
});

// Bare client for bootstrap/refresh (no interceptors to prevent infinite 401 loops)
export const authClient = axios.create({
  ...baseConfig,
  timeout: AUTH_BOOTSTRAP_TIMEOUT,
});

if (import.meta.env.DEV) {
  console.log("[API:Client] Axios instances created (api & authClient)");
}