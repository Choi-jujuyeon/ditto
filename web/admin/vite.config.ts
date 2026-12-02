import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { localizeJsx } from "../shared/localize-jsx.mjs";

export default defineConfig({
  base: "/admin/",
  plugins: [localizeJsx(), react()],
  resolve: {
    alias: {
      "@shared": fileURLToPath(new URL("../shared", import.meta.url)),
    },
  },
  server: {
    port: 5174,
    strictPort: true,
    proxy: {
      "/api": "http://localhost:8080",
    },
  },
});
