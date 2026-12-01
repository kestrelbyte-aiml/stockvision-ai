import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const backendHttpTarget =
  process.env.VITE_BACKEND_URL || "http://127.0.0.1:8000";
const backendWsTarget = backendHttpTarget.replace(/^http/, "ws");

export default defineConfig({
  plugins: [react()],
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          "vendor-react": ["react", "react-dom", "react-router-dom"],
          "vendor-charts": ["lightweight-charts"],
          "vendor-icons": ["lucide-react"],
          "vendor-http": ["axios"],
        },
      },
    },
  },
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: backendHttpTarget,
        changeOrigin: true,
      },
      "/ws": {
        target: backendWsTarget,
        ws: true,
      },
    },
  },
});
