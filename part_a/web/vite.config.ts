import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

export default defineConfig(({ mode }) => {
  const { API_URL = "http://localhost:8000" } = loadEnv(mode, ".", "API_");

  return {
    plugins: [react()],
    server: {
      // The browser only ever talks to this server. The API refuses admin changes that come
      // from another website, and it sends no CORS headers.
      proxy: {
        "/api": { target: API_URL, rewrite: (path) => path.replace(/^\/api/, "") },
      },
    },
  };
});
