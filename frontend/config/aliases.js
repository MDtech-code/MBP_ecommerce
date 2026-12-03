/**
 * Single source of truth for Feature-Sliced Design (FSD) path aliases.
 * Consumed by Vite (vite.config.js) and Vitest.
 * Keep in sync with `compilerOptions.paths` in jsconfig.json / tsconfig.json.
 */
import { fileURLToPath } from "node:url";

const FSD_LAYERS = ["app", "pages", "widgets", "features", "entities", "shared"];

export const aliases = Object.fromEntries(
  FSD_LAYERS.map((layer) => [
    `@${layer}`,
    fileURLToPath(new URL(`../src/${layer}`, import.meta.url)),
  ]),
);