import { copyFileSync, existsSync } from 'node:fs';
import { resolve } from 'node:path';

import { defineConfig } from 'vite';
import type { Plugin } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

/**
 * `base` matters for GitHub Pages: a project site is served from /<repo>/, so assets
 * must be requested from there rather than from the root.
 *
 * The deploy workflow passes PORTFOLEW_BASE from actions/configure-pages, whose
 * `base_path` output has no trailing slash — Vite wants one — so it is normalised here
 * rather than depending on the shape of a CI variable. Unset means the root, which is
 * what local dev, a user site, and a custom domain all need.
 */
const normalizeBase = (value: string | undefined): string => {
  if (!value || value === '/') return '/';
  const withLeading = value.startsWith('/') ? value : `/${value}`;
  return withLeading.endsWith('/') ? withLeading : `${withLeading}/`;
};

/**
 * GitHub Pages has no server-side rewrite, so a deep link like /projects/ai-render is a
 * 404 as far as Pages is concerned. Pages does serve 404.html for unknown paths, and a
 * copy of index.html there boots the SPA, which then routes client-side. This is why the
 * app uses BrowserRouter rather than hash URLs: the URLs stay clean and indexable.
 */
const spaFallback = (): Plugin => ({
  name: 'portfolew-spa-fallback',
  apply: 'build',
  closeBundle() {
    const index = resolve(import.meta.dirname, 'dist/index.html');
    if (existsSync(index)) {
      copyFileSync(index, resolve(import.meta.dirname, 'dist/404.html'));
    }
  },
});

export default defineConfig({
  base: normalizeBase(process.env.PORTFOLEW_BASE),
  plugins: [react(), tailwindcss(), spaFallback()],
});
