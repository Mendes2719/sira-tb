import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// No desenvolvimento o front chama /api/... e o Vite repassa para a API
// em http://localhost:8000, tirando o /api do caminho. Assim front e API
// parecem estar no mesmo endereco e o navegador nao barra por CORS.
export default defineConfig({
  plugins: [react()],
  // o Recharts sozinho passa de 500 kB; para um sistema interno, um arquivo
  // so carregado uma vez e guardado pelo navegador nao vale a complexidade
  // de dividir o pacote
  build: { chunkSizeWarningLimit: 900 },
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        rewrite: (caminho) => caminho.replace(/^\/api/, ""),
      },
    },
  },
});
