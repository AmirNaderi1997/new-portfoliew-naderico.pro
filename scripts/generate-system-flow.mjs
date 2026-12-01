import { readFile, writeFile, mkdir, unlink } from 'node:fs/promises';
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
  ...css.matchAll(/(?:\:root\[data-theme='dark'\] )?\.pipeline-[\w-]+\s*\{[^}]*\}/g),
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
      viewport: { width: 480, height: 260 },
      deviceScaleFactor: 1,
    });
    await page.setContent(
      `<html data-theme="${theme}"><style>body{margin:0;background:transparent}svg{display:block;width:480px;height:260px} :root{--accent:#8b6aad;--border-strong:#b0a6bd}${rules}</style>${svg}</html>`,
    );
    for (let frame = 0; frame < 120; frame++) {
      await page.evaluate(
        ({ frame }) => {
          const svg = document.querySelector('svg');
          const p = frame / 120;
          const clamp = (value) => Math.max(0, Math.min(1, value));
          const ease = (value) => value * value * (3 - 2 * value);
          svg.querySelectorAll('.pipeline-datum').forEach((node, index) => {
            const travel = ease(clamp((p - 0.04 - index * 0.07) / 0.3));
            const x = 34 + index * 9 + travel * (170 - index * 9);
            const y = 71 + index * 34 + travel * (47 - index * 34);
            node.setAttribute(
              'transform',
              `translate(${x} ${y}) scale(${1 - travel * 0.35})`,
            );
            node.style.opacity = String(
              p > 0.94 ? clamp((p - 0.94) / 0.06) : 1 - clamp((travel - 0.8) * 5),
            );
          });
          const processing = ease(clamp((p - 0.27) / 0.38));
          svg
            .querySelector('.pipeline-gear')
            .setAttribute('transform', `rotate(${processing * 360})`);
          const service = svg.querySelector('.pipeline-service');
          const energy =
            p > 0.25 && p < 0.7 ? Math.sin(((p - 0.25) / 0.45) * Math.PI) : 0;
          service.style.strokeWidth = String(1 + energy * 3);
          const packets = svg.querySelector('.pipeline-packets');
          packets.replaceChildren();
          for (let index = 0; index < 3; index++) {
            const travel = clamp((p - 0.55 - index * 0.035) / 0.19);
            if (travel > 0 && travel < 1) {
              const packet = document.createElementNS(
                'http://www.w3.org/2000/svg',
                'rect',
              );
              packet.setAttribute('x', String(286 + travel * 57));
              packet.setAttribute('y', String(125 - index * 2));
              packet.setAttribute('width', '10');
              packet.setAttribute('height', '10');
              packet.setAttribute('rx', '3');
              packet.setAttribute('fill', '#a28ac0');
              packets.append(packet);
            }
          }
          const endFade = 1 - clamp((p - 0.96) / 0.04);
          svg.querySelectorAll('.pipeline-output rect').forEach((node, index) => {
            const reveal = ease(clamp((p - 0.65 - index * 0.065) / 0.12));
            node.style.opacity = String(reveal * endFade);
            node.setAttribute('transform', `translate(0 ${12 * (1 - reveal)})`);
          });
          const success = svg.querySelector('.pipeline-success');
          const finished = ease(clamp((p - 0.86) / 0.08));
          success.style.opacity = String(finished * endFade);
          success.setAttribute('transform', `translate(0 ${-6 * (1 - finished)})`);
        },
        { frame },
      );
      await page.screenshot({
        path: join(frames, `${String(frame).padStart(3, '0')}.png`),
        omitBackground: true,
      });
    }
    await page.evaluate(() => {
      document.querySelectorAll('.pipeline-datum').forEach((node, index) => {
        node.setAttribute('transform', `translate(${34 + index * 9} ${71 + index * 34})`);
        node.style.opacity = '1';
      });
      document.querySelector('.pipeline-packets').replaceChildren();
      document.querySelector('.pipeline-service').style.strokeWidth = '1';
      document.querySelector('.pipeline-gear').removeAttribute('transform');
      document
        .querySelectorAll('.pipeline-output rect, .pipeline-success')
        .forEach((node) => {
          node.style.opacity = '1';
          node.removeAttribute('transform');
        });
    });
    await page.screenshot({
      path: `${output}/system-flow-${theme}.png`,
      omitBackground: true,
    });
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
