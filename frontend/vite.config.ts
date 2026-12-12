import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    allowedHosts: ["localhost", "web"],
    proxy: { "/api": { target: process.env.API_URL ?? "http://localhost:8010", changeOrigin: true } },
  },
});
