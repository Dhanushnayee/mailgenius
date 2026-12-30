import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

function resolveBasePath(rawBase) {
  const value = String(rawBase ?? '/').trim();
  if (!value || value === '/') {
    return '/';
  }
  const withLeading = value.startsWith('/') ? value : `/${value}`;
  return withLeading.endsWith('/') ? withLeading : `${withLeading}/`;
}

function buildGitHubPages404Html(basePath) {
  const safeBase = JSON.stringify(basePath);
  return `<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <title>MailGenius AI</title>
    <script>
      (function () {
        var base = ${safeBase};
        try {
          var target = window.location.pathname + window.location.search + window.location.hash;
          if (target && target.charAt(0) === '/' && target.indexOf('//') !== 0) {
            window.sessionStorage.setItem('mg_spa_redirect', target);
          }
        } catch (_err) {
          /* Ignore storage restrictions */
        }
        window.location.replace(window.location.origin + base);
      })();
    </script>
  </head>
  <body></body>
</html>
`;
}

export default defineConfig(() => {
  const basePath = resolveBasePath(process.env.VITE_BASE_PATH);

  return {
    base: basePath,
    plugins: [
      react(),
      tailwindcss(),
      // Copies unbundled src/assets and generates GitHub Pages SPA 404.html fallback in dist/.
      {
        name: 'copy-unbundled-src-assets-and-spa-fallback',
        apply: 'build',
        closeBundle(error) {
          if (error) {
            return;
          }
          const distDir = path.resolve(__dirname, 'dist');
          const srcAssets = path.resolve(__dirname, 'src/assets');
          const distAssets = path.resolve(distDir, 'src/assets');
          if (fs.existsSync(distDir) && fs.existsSync(srcAssets)) {
            fs.cpSync(srcAssets, distAssets, { recursive: true, force: true });
          }
          if (fs.existsSync(distDir)) {
            fs.writeFileSync(
              path.resolve(distDir, '404.html'),
              buildGitHubPages404Html(basePath),
              'utf8',
            );
          }
        },
      },
    ],
    resolve: {
      alias: {
        '@': path.resolve(__dirname, 'src'),
      },
    },
    build: {
      rolldownOptions: {
        output: {
          codeSplitting: {
            groups: [
              {
                name: 'vendor-router',
                test: /node_modules[\\/](react-router|react-router-dom)[\\/]/,
                priority: 35,
              },
              {
                name: 'vendor-react',
                test: /node_modules[\\/](react|react-dom|scheduler)[\\/]/,
                priority: 30,
              },
              {
                name: 'vendor-query',
                test: /node_modules[\\/]@tanstack[\\/]/,
                priority: 25,
              },
              {
                name: 'vendor-icons',
                test: /node_modules[\\/]lucide-react[\\/]/,
                priority: 20,
              },
              {
                name: 'ai-shared',
                test: /src[\\/]components[\\/]ai[\\/]/,
                priority: 15,
              },
            ],
          },
        },
      },
    },
    server: {
      // HMR is disabled when DISABLE_HMR=true in hosted preview environments.
      hmr: process.env.DISABLE_HMR !== 'true',
      watch: process.env.DISABLE_HMR === 'true' ? null : {},
      proxy: {
        '/api': {
          target: process.env.VITE_DEV_PROXY_TARGET || 'http://127.0.0.1:8000',
          changeOrigin: true,
        },
        '/health': {
          target: process.env.VITE_DEV_PROXY_TARGET || 'http://127.0.0.1:8000',
          changeOrigin: true,
        },
      },
    },
    preview: {
      proxy: {
        '/api': {
          target: process.env.VITE_DEV_PROXY_TARGET || 'http://127.0.0.1:8000',
          changeOrigin: true,
        },
        '/health': {
          target: process.env.VITE_DEV_PROXY_TARGET || 'http://127.0.0.1:8000',
          changeOrigin: true,
        },
      },
    },
    test: {
      environment: 'jsdom',
      globals: true,
      maxWorkers: 1,
      setupFiles: ['./src/test/setup.js'],
      exclude: ['node_modules/**', 'dist/**', 'e2e/**'],
      css: false,
    },
  };
});
