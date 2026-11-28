import { mkdir } from 'node:fs/promises';
import { resolve } from 'node:path';

import { chromium } from '@playwright/test';

const output = resolve(import.meta.dirname, '../public/playground');
const slugs = [
  'vazhle',
  'terminal',
  'github-stats',
  'object-detector',
  'audio-visualizer',
  // generative-art.png is a real image-model sample, kept as a static preview.
  'tech-globe',
  'neon-snake',
  'typing-race',
  'crypto-ticker',
];

await mkdir(output, { recursive: true });
const browser = await chromium.launch();
try {
  const page = await browser.newPage({
    viewport: { width: 1200, height: 675 },
    deviceScaleFactor: 1,
  });
  await page.setContent(
    '<body style="margin:0"><canvas width="1200" height="675"></canvas></body>',
  );
  for (const slug of slugs) {
    await page.evaluate((project) => {
      const canvas = document.querySelector('canvas');
      const ctx = canvas.getContext('2d');
      const W = canvas.width;
      const H = canvas.height;
      const palettes = {
        vazhle: ['#102a2b', '#7de1b1'],
        terminal: ['#0b1715', '#80efb3'],
        'github-stats': ['#16212c', '#77c7ed'],
        'object-detector': ['#1b2024', '#64e0d1'],
        'audio-visualizer': ['#211529', '#ef83c5'],
        'tech-globe': ['#10282d', '#84dfd4'],
        'neon-snake': ['#121722', '#98ff92'],
        'typing-race': ['#20212e', '#f1d57a'],
        'crypto-ticker': ['#142623', '#8fe3a5'],
      };
      const names = {
        vazhle: 'VAZHLE',
        terminal: 'TERMINAL',
        'github-stats': 'GITHUB STATS',
        'object-detector': 'OBJECT DETECTOR',
        'audio-visualizer': 'AUDIO VISUALIZER',
        'tech-globe': 'TECH GLOBE',
        'neon-snake': 'NEON SNAKE',
        'typing-race': 'TYPING RACE',
        'crypto-ticker': 'CRYPTO TICKER',
      };
      const [background, accent] = palettes[project];
      const font = 'Inter, system-ui, sans-serif';
      const rect = (x, y, width, height, color, radius = 0) => {
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.roundRect(x, y, width, height, radius);
        ctx.fill();
      };
      const stroke = (x, y, width, height, color, radius = 0, lineWidth = 2) => {
        ctx.strokeStyle = color;
        ctx.lineWidth = lineWidth;
        ctx.beginPath();
        ctx.roundRect(x, y, width, height, radius);
        ctx.stroke();
      };
      const text = (value, x, y, size, color, weight = 600, align = 'left') => {
        ctx.font = `${weight} ${size}px ${font}`;
        ctx.textAlign = align;
        ctx.textBaseline = 'middle';
        ctx.fillStyle = color;
        ctx.fillText(value, x, y);
      };
      const path = (points, color, width = 4) => {
        ctx.beginPath();
        points.forEach(([x, y], index) => (index ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
        ctx.strokeStyle = color;
        ctx.lineWidth = width;
        ctx.lineCap = 'round';
        ctx.lineJoin = 'round';
        ctx.stroke();
      };
      const grid = (step = 60) => {
        ctx.strokeStyle = '#ffffff0b';
        ctx.lineWidth = 1;
        for (let x = 0; x <= W; x += step) {
          ctx.beginPath();
          ctx.moveTo(x, 0);
          ctx.lineTo(x, H);
          ctx.stroke();
        }
        for (let y = 0; y <= H; y += step) {
          ctx.beginPath();
          ctx.moveTo(0, y);
          ctx.lineTo(W, y);
          ctx.stroke();
        }
      };
      rect(0, 0, W, H, background);
      grid();
      rect(0, 0, W, 98, `${background}ee`);
      text(names[project], 64, 53, 35, '#f4f8f7', 750);
      text(
        `${String(Object.keys(names).indexOf(project) + 1).padStart(2, '0')} / 10`,
        1136,
        53,
        26,
        accent,
        700,
        'right',
      );
      rect(64, 94, 130, 5, accent, 2);

      if (project === 'vazhle') {
        const rows = [
          [
            ['ب', '#4c9f85'],
            ['ا', '#536b69'],
            ['ر', '#d8ae63'],
            ['ا', '#536b69'],
            ['ن', '#536b69'],
          ],
          [
            ['ب', '#4c9f85'],
            ['ه', '#4c9f85'],
            ['ا', '#4c9f85'],
            ['ر', '#4c9f85'],
            ['ی', '#4c9f85'],
          ],
          [
            ['', '#1c3838'],
            ['', '#1c3838'],
            ['', '#1c3838'],
            ['', '#1c3838'],
            ['', '#1c3838'],
          ],
        ];
        rows.forEach((row, ry) =>
          row.forEach(([letter, fill], rx) => {
            const x = 315 + rx * 119;
            const y = 170 + ry * 125;
            rect(x, y, 104, 108, fill, 8);
            if (!letter) stroke(x, y, 104, 108, '#4e7471', 8, 3);
            text(letter, x + 52, y + 55, 65, '#f9fffb', 750, 'center');
          }),
        );
        text('۶ تلاش · یک واژه', 600, 601, 27, '#c4ded5', 500, 'center');
      } else if (project === 'terminal') {
        rect(135, 148, 930, 420, '#07110f', 12);
        stroke(135, 148, 930, 420, '#427862', 12);
        ['#e97472', '#edc86c', '#70c890'].forEach((color, i) =>
          rect(170 + i * 38, 179, 18, 18, color, 9),
        );
        text('amir@portfolew:~ $', 190, 273, 36, '#79eab2', 650);
        text('ls projects', 570, 273, 36, '#edf8ed', 550);
        text('ai-render   ai-app-builder   rag-platform', 190, 341, 30, '#a4bdb4', 450);
        text('amir@portfolew:~ $', 190, 438, 36, '#79eab2', 650);
        text('sudo hire-me', 570, 438, 36, '#edf8ed', 550);
        text('ACCESS GRANTED', 190, 509, 42, '#f5dc87', 750);
      } else if (project === 'github-stats') {
        text('AmirNaderi1997', 95, 164, 36, '#a9c8d8', 550);
        const bars = [
          ['Python', 750, '#7db8e7'],
          ['TypeScript', 630, '#7d99ea'],
          ['JavaScript', 460, '#f2d47f'],
          ['HTML', 315, '#ee9b77'],
        ];
        bars.forEach(([label, length, color], index) => {
          const y = 255 + index * 78;
          text(label, 95, y + 24, 29, '#eef5f8', 600);
          rect(330, y, 750, 45, '#253541', 7);
          rect(330, y, length, 45, color, 7);
        });
        text('★', 1035, 164, 58, '#f4cf71', 700);
      } else if (project === 'object-detector') {
        rect(155, 160, 890, 435, '#2c3537', 14);
        // A simple still life keeps the sample honest without requesting a visitor's camera.
        rect(323, 269, 420, 240, '#3e5254', 10);
        rect(337, 282, 392, 207, '#233d42', 5);
        path(
          [
            [291, 508],
            [782, 508],
            [813, 537],
            [259, 537],
            [291, 508],
          ],
          '#92b5ad',
          12,
        );
        rect(784, 340, 87, 159, '#b77964', 8);
        ctx.beginPath();
        ctx.arc(873, 412, 37, -Math.PI / 2, Math.PI / 2);
        ctx.strokeStyle = '#b77964';
        ctx.lineWidth = 15;
        ctx.stroke();
        stroke(285, 230, 503, 326, '#74edca', 6, 5);
        rect(285, 191, 198, 43, '#74edca', 4);
        text('laptop  98%', 301, 213, 25, '#123a32', 750);
        stroke(766, 313, 156, 213, '#f1bd82', 6, 5);
        rect(766, 274, 147, 42, '#f1bd82', 4);
        text('cup  92%', 782, 295, 25, '#493321', 750);
        rect(955, 174, 15, 15, '#e9898a', 8);
      } else if (project === 'audio-visualizer') {
        const cx = 600,
          cy = 345;
        for (let i = 0; i < 84; i++) {
          const a = (i / 84) * Math.PI * 2;
          const wave = Math.abs(Math.sin(i * 0.41) * Math.cos(i * 0.19));
          const inner = 125;
          const outer = 152 + wave * 82;
          const hue = 185 + i * 2.2;
          path(
            [
              [cx + Math.cos(a) * inner, cy + Math.sin(a) * inner],
              [cx + Math.cos(a) * outer, cy + Math.sin(a) * outer],
            ],
            `hsl(${hue} 88% 68%)`,
            9,
          );
        }
        ctx.beginPath();
        ctx.arc(cx, cy, 98, 0, Math.PI * 2);
        ctx.fillStyle = '#302439';
        ctx.fill();
        text('♪', cx, cy + 2, 116, '#ffc5dd', 650, 'center');
        text('BARS', 122, 610, 26, '#e7bed3', 700);
        text('WAVEFORM', 600, 610, 26, '#e7bed3', 700, 'center');
        text('RADIAL', 1076, 610, 26, '#e7bed3', 700, 'right');
      } else if (project === 'tech-globe') {
        const cx = 600,
          cy = 361,
          radius = 228;
        ctx.beginPath();
        ctx.arc(cx, cy, radius, 0, Math.PI * 2);
        ctx.strokeStyle = '#6bd5c477';
        ctx.lineWidth = 3;
        ctx.stroke();
        for (let i = -2; i <= 2; i++) {
          ctx.beginPath();
          ctx.ellipse(
            cx,
            cy + i * 72,
            Math.sqrt(Math.max(0, radius * radius - (i * 72) ** 2)),
            32,
            0,
            0,
            Math.PI * 2,
          );
          ctx.strokeStyle = '#63cbb844';
          ctx.stroke();
          ctx.beginPath();
          ctx.ellipse(cx, cy, 54 + Math.abs(i) * 70, radius, 0, 0, Math.PI * 2);
          ctx.stroke();
        }
        [
          ['Python', 395, 246],
          ['FastAPI', 725, 238],
          ['React', 522, 394],
          ['Docker', 764, 431],
          ['LLM', 316, 454],
        ].forEach(([label, x, y]) => {
          const width = ctx.measureText(label).width + 45;
          rect(x, y, Math.max(width, 130), 55, '#255652', 7);
          stroke(x, y, Math.max(width, 130), 55, '#80dfcd', 7, 2);
          text(label, x + Math.max(width, 130) / 2, y + 28, 27, '#effffb', 650, 'center');
        });
      } else if (project === 'neon-snake') {
        for (let x = 270; x <= 930; x += 75)
          for (let y = 166; y <= 573; y += 75) stroke(x, y, 70, 70, '#293a45', 5, 1);
        const cells = [
          [3, 3],
          [4, 3],
          [5, 3],
          [6, 3],
          [6, 4],
          [6, 5],
          [7, 5],
          [8, 5],
        ];
        cells.forEach(([gx, gy], index) => {
          const x = 276 + gx * 75,
            y = 172 + gy * 75;
          rect(x, y, 58, 58, index === cells.length - 1 ? '#c8ff8c' : '#68e6a0', 10);
        });
        rect(276 + 2 * 75, 172 + 5 * 75, 58, 58, '#f081be', 12);
        text('SCORE 08', 600, 137, 31, '#b1fb9c', 750, 'center');
      } else if (project === 'typing-race') {
        rect(108, 176, 985, 166, '#2e3242', 9);
        text('The quick brown fox', 142, 233, 50, '#8decbb', 650);
        text('jumps over the lazy dog.', 142, 297, 48, '#e0e5ee', 600);
        rect(108, 372, 985, 92, '#111722', 9);
        text('The quick brown fox jumps', 143, 420, 41, '#e6ebf2', 500);
        rect(678, 391, 4, 58, '#f1d57a', 1);
        text('68', 143, 561, 72, '#f5d982', 750);
        text('WPM', 251, 575, 30, '#d7d4c2', 650);
        text('97%', 1055, 547, 72, '#92e5be', 750, 'right');
        text('ACCURACY', 1055, 604, 27, '#d7d4c2', 650, 'right');
      } else if (project === 'crypto-ticker') {
        const rows = [
          ['₿', 'BTC', '#f2bc77', 0],
          ['Ξ', 'ETH', '#a8bbf4', 1],
          ['◎', 'SOL', '#b9e6c8', 2],
        ];
        rows.forEach(([icon, symbol, color, row], index) => {
          const y = 186 + index * 133;
          rect(108, y, 984, 108, '#1c3936', 8);
          rect(131, y + 21, 65, 65, color, 33);
          text(icon, 163, y + 54, 38, '#162826', 750, 'center');
          text(symbol, 228, y + 53, 37, '#f5fbf8', 700);
          const points = [];
          for (let j = 0; j < 45; j++)
            points.push([
              628 + j * 9,
              y +
                53 +
                Math.sin(j * 0.38 + row) * 15 +
                Math.sin(j * 0.13 + row * 2) * 23 -
                j * (row === 1 ? -0.3 : 0.3),
            ]);
          path(points, color, 5);
        });
        text('USD', 1068, 622, 28, '#8bb6a7', 650, 'right');
      }
    }, slug);
    await page.locator('canvas').screenshot({ path: resolve(output, `${slug}.png`) });
    console.log(`Generated ${slug}.png`);
  }
} finally {
  await browser.close();
}
