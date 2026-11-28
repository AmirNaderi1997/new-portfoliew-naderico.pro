#!/usr/bin/env node
/**
 * Downloads the COCO-SSD lite_mobilenet_v2 model (model.json + weight shards)
 * into public/models/coco-ssd/ so the object detector works without fetching
 * from storage.googleapis.com at runtime.
 *
 * Usage:  node scripts/fetch-models.mjs
 */

import { existsSync, mkdirSync, writeFileSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const OUT_DIR = resolve(__dirname, '..', 'public', 'models', 'coco-ssd');

const MODEL_BASE =
  'https://storage.googleapis.com/tfjs-models/savedmodel/ssdlite_mobilenet_v2';

async function fetchFile(url, dest) {
  if (existsSync(dest)) {
    console.log(`  skip ${dest} (exists)`);
    return;
  }
  console.log(`  GET  ${url}`);
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}: ${url}`);
  const buffer = Buffer.from(await res.arrayBuffer());
  writeFileSync(dest, buffer);
  console.log(`  =>   ${dest} (${(buffer.length / 1024).toFixed(1)} KB)`);
}

async function main() {
  mkdirSync(OUT_DIR, { recursive: true });

  // 1. Fetch model.json to discover weight shard filenames
  const modelJsonUrl = `${MODEL_BASE}/model.json`;
  const modelJsonPath = resolve(OUT_DIR, 'model.json');
  const res = await fetch(modelJsonUrl);
  if (!res.ok) throw new Error(`${res.status} fetching model.json`);
  const modelJson = await res.json();
  writeFileSync(modelJsonPath, JSON.stringify(modelJson));
  console.log(`  =>   ${modelJsonPath}`);

  // 2. Collect weight shard filenames from weightsManifest
  const shards = new Set();
  for (const group of modelJson.weightsManifest || []) {
    for (const path of group.paths || []) {
      shards.add(path);
    }
  }

  // 3. Download each shard
  for (const shard of shards) {
    await fetchFile(`${MODEL_BASE}/${shard}`, resolve(OUT_DIR, shard));
  }

  console.log(`\nDone — ${1 + shards.size} files in ${OUT_DIR}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
