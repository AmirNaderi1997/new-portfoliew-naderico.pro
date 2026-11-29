# Redesign screenshots — "Live System" (November 2026)

Captured with Playwright from the live site, https://naderico.pro.

- `before/` was captured on 29 Nov 2026 from the previous release (`web-studio-verified-20261128`). Each page appears in
  EN and FA at desktop (1440 px) and mobile (390 px) widths.
- `after/` was captured on 30 Nov 2026 from the redesign (`web-live-system-20261130`). Home appears in light and dark
  themes; projects and playground appear in dark. Every page measured 0 px of horizontal overflow, and FA pages are
  `dir="rtl"`.
- `after/hero-live-dark.png` shows the hero once the lazy WebGL signal core has loaded. Full-page captures were taken
  2.5 s after load, before the 3D chunk arrived over a slow link, so they show the CSS orb fallback. That fallback is
  the intended low-end and slow-network behaviour.

The design rationale is in `docs/design-direction.md`.
