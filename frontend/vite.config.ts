import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Build straight into the Python package so the backend serves it.
export default defineConfig({
  plugins: [react()],
  build: { outDir: "../backend/shroudstock/web", emptyOutDir: true },
  server: { proxy: { "/api": "http://localhost:47120" } },
});
