import { defineConfig } from 'vite';

export default defineConfig({
  base: '/tesla-model-3-2020-3d/',
  build: {
    outDir: 'dist',
    assetsDir: 'assets',
    chunkSizeWarningLimit: 1200,
  },
});
