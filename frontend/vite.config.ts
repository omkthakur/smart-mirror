import { defineConfig } from 'vitest/config';
import { loadEnv } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import basicSsl from '@vitejs/plugin-basic-ssl';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  const backend = env.VITE_BACKEND_URL || 'http://127.0.0.1:8000';
  const proxy = { target: backend, changeOrigin: false };
  // `vite --mode https` serves the same app over HTTPS on port 5174 with a self-signed certificate.
  // Browsers only allow the camera on https:// or localhost, so phones and other PCs on the Wi-Fi need this.
  const https = mode === 'https';
  return {
    plugins: [react(), tailwindcss(), ...(https ? [basicSsl({ name: 'smart-mirror' })] : [])],
    server: {
      port: https ? 5174 : 5173,
      strictPort: true,
      host: true,
      proxy: { '/api': proxy, '/media': proxy, '/s/': proxy, '/share-deleted': proxy },
    },
    build: {
      rolldownOptions: {
        output: {
          codeSplitting: {
            groups: [{ name: 'vendor', test: /node_modules[\\/](react|react-dom|react-router|framer-motion|motion-dom|motion-utils|scheduler)[\\/]/ }],
          },
        },
      },
    },
    test: { environment: 'jsdom', include: ['src/**/*.test.ts', 'src/**/*.test.tsx'] },
  };
});
