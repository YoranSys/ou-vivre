import { defineConfig } from 'vite';

// Relative base: the built site works under any sub-path (GitHub Pages serves it at /<repo>/) and locally.
export default defineConfig({
  base: './',
  build: { target: 'es2022', chunkSizeWarningLimit: 1500 }, // top-level await in main.ts; MapLibre alone is ~1 MB
});
