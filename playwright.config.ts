import { defineConfig, devices } from '@playwright/test';

/**
 * Playwright runs against the production build served by `vite preview`, not the dev
 * server: the point of these tests is to prove the thing that actually ships renders,
 * which the jsdom suite cannot do — it never executes the bundled ES modules.
 *
 * `npm run build` must have run first. CI does that in an earlier step, and locally the
 * webServer below reuses whatever is already on the port.
 */
const PORT = 4173;

export default defineConfig({
  testDir: './e2e',
  // Screenshots are written into the repo, so a stray `.only` must not quietly reduce
  // the set CI produces.
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: process.env.CI ? 1 : undefined,
  reporter: process.env.CI ? [['github'], ['list']] : [['list']],
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    trace: 'on-first-retry',
  },
  projects: [
    {
      name: 'desktop',
      testIgnore: /screenshots\.spec\.ts/,
      use: { ...devices['Desktop Chrome'], viewport: { width: 1280, height: 900 } },
    },
    {
      // 360px is the narrowest width the design targets.
      name: 'mobile',
      testIgnore: /screenshots\.spec\.ts/,
      use: { ...devices['Desktop Chrome'], viewport: { width: 360, height: 760 } },
    },
    {
      name: 'screenshots',
      testMatch: /screenshots\.spec\.ts/,
      use: { ...devices['Desktop Chrome'] },
    },
  ],
  webServer: {
    // --host is pinned: `vite preview` otherwise binds "localhost", which can resolve
    // to IPv6 only, and Playwright's readiness probe at 127.0.0.1 then never connects.
    command: `npx vite preview --port ${PORT} --strictPort --host 127.0.0.1`,
    url: `http://127.0.0.1:${PORT}/`,
    reuseExistingServer: !process.env.CI,
    timeout: 60_000,
  },
});
