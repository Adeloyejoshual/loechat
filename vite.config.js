
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: 5173,
    allowedHosts: true,
    // Keep browser calls same-origin in dev; Vite forwards API calls server-side.
    // Override when the Express API runs on a different host/port.
    proxy: {
      "/api": {
        target: process.env.LOECHAT_BACKEND_URL || "http://127.0.0.1:3000",
        changeOrigin: true
      }
    }
  },
  build: {
    outDir: "dist",
    emptyOutDir: true
  }
});
