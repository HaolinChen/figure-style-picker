import { defineConfig } from "vite";
export default defineConfig(({ mode }) => ({
  base: "./",
  server: { fs: { allow: [".", "../examples"] } },
  build:
    mode === "engine"
      ? {
          lib: {
            entry: "src/editor/engine.ts",
            name: "FSP",
            formats: ["iife"],
            fileName: () => "renderer.js",
          },
          outDir: "dist/engine",
          emptyOutDir: true,
        }
      : {},
}));
