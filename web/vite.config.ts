import path from "path"
import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import { defineConfig } from "vite"

// Builds into ../docs, which GitHub Pages serves. data.json, version.json and
// logos are written there by build_dashboard.py and fetched at runtime, so a
// daily data update does not need a JS rebuild.
export default defineConfig({
  base: "./",
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": path.resolve(__dirname, "./src") } },
  build: { outDir: "../docs", emptyOutDir: false },
})
