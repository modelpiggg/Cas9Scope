import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const apiPort = process.env.CAS9SCOPE_API_PORT ?? '8000';
const apiTarget = process.env.CAS9SCOPE_API_TARGET ?? `http://127.0.0.1:${apiPort}`;

export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': apiTarget } },
  preview: { proxy: { '/api': apiTarget } },
  build: { sourcemap: true },
});
