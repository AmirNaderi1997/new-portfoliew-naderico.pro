import { readFile, writeFile, mkdir, unlink, copyFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { execFileSync } from 'node:child_process';
import ts from 'typescript';
import { renderToStaticMarkup } from 'react-dom/server';
import { createElement } from 'react';
import { chromium } from '@playwright/test';

const source = (await readFile('src/components/SystemSculpture.tsx', 'utf8'))
  .split('export const SystemSculpture =')[0]
  .replace(/^import .*;\n/gm, '');
const temporaryModule = new URL('./.system-flow-render.mjs', import.meta.url);
await writeFile(
  temporaryModule,
  ts.transpileModule(source, {
    compilerOptions: { jsx: ts.JsxEmit.ReactJSX, module: ts.ModuleKind.ESNext },
  }).outputText,
);
const { SystemLayersVector } = await import(pathToFileURL(temporaryModule.pathname));
await unlink(temporaryModule);
const svg = renderToStaticMarkup(createElement(SystemLayersVector));
const css = await readFile('src/index.css', 'utf8');
const rules = [
  ...css.matchAll(/(?:\:root\[data-theme='dark'\] )?\.(?:layers?-)[\w-]+\s*\{[^}]*\}/g),
]
  .map((match) => match[0])
  .join('\n');
const output = 'public/illustrations';
await mkdir(output, { recursive: true });
const browser = await chromium.launch();
try {
  for (const theme of ['light', 'dark']) {
    const frames = join(tmpdir(), `portfolio-system-flow-${theme}`);
    await mkdir(frames, { recursive: true });
    const page = await browser.newPage({
      viewport: { width: 360, height: 320 },
      deviceScaleFactor: 1,
    });
    await page.setContent(
      `<html data-theme="${theme}"><style>body{margin:0;background:transparent}svg{display:block;width:360px;height:320px} :root{--accent:#8b6aad;--border-strong:#b0a6bd}${rules}</style>${svg}</html>`,
    );
    for (let frame = 0; frame < 60; frame++) {
      await page.evaluate(
        ({ frame }) => {
          const svg = document.querySelector('svg');
          svg.querySelectorAll('.flow-packet').forEach((node) => node.remove());
          const progress = frame / 60;
          const phase = progress * 3;
          for (let trail = 0; trail < 3; trail++) {
            const dot = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
            const p = (progress + trail * 0.025) % 1;
            dot.setAttribute('cx', String(180 + Math.sin(p * Math.PI * 2) * 45));
            dot.setAttribute('cy', String(254 - p * 222));
            dot.setAttribute('r', String(4 - trail));
            dot.setAttribute('fill', '#9271b7');
            dot.setAttribute('opacity', String(0.9 - trail * 0.25));
            dot.setAttribute('class', 'flow-packet');
            svg.append(dot);
          }
          ['data', 'service', 'app'].forEach((name, index) => {
            const face = svg.querySelector(`.layer-${name}`);
            const strength = Math.max(0, 1 - Math.abs(phase - index - 0.5) * 2);
            face.style.stroke = '#9271b7';
            face.style.strokeWidth = String(1 + strength * 3);
          });
        },
        { frame },
      );
      await page.screenshot({
        path: join(frames, `${String(frame).padStart(3, '0')}.png`),
        omitBackground: true,
      });
    }
    await copyFile(join(frames, '000.png'), `${output}/system-flow-${theme}.png`);
    execFileSync('ffmpeg', [
      '-y',
      '-loglevel',
      'error',
      '-framerate',
      '20',
      '-i',
      join(frames, '%03d.png'),
      '-filter_complex',
      '[0:v]split[a][b];[a]palettegen=reserve_transparent=1[p];[b][p]paletteuse=alpha_threshold=128',
      '-loop',
      '0',
      `${output}/system-flow-${theme}.gif`,
    ]);
    await page.close();
  }
} finally {
  await browser.close();
}
