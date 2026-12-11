import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// /api istekleri FastAPI backend'ine (8000) yönlendirilir.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    // Uzaktan test: Cloudflare/ngrok tünel adreslerinden gelen isteklere izin ver.
    allowedHosts: [".trycloudflare.com", ".ngrok-free.app", ".ngrok.app"],
    proxy: {
      // 127.0.0.1: uvicorn bu adrese bağlanır; "localhost" bazı Windows makinelerde ::1'e çözülebilir.
      "/api": { target: "http://127.0.0.1:8000", changeOrigin: true },
    },
  },
});
