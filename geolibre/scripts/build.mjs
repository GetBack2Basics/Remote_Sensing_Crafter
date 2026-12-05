#!/usr/bin/env node
/** Build each Craft plugin into a self-contained GeoLibre bundle. */

import { cp, mkdir, readFile, readdir, rm, writeFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";

const root = dirname(dirname(fileURLToPath(import.meta.url)));
const srcRoot = root;
const outRoot = join(root, "dist");
const EXPECTED_VERSION = "1.0.0";

const SKIP = new Set(["dist", "docs", "node_modules", "scripts", "shared", "test", "examples"]);

const pluginIds = (await readdir(srcRoot, { withFileTypes: true }))
  .filter((entry) => entry.isDirectory() && !SKIP.has(entry.name))
  .map((entry) => entry.name)
  .sort();

if (pluginIds.length === 0) {
  console.error("No plugins found.");
  process.exit(1);
}

await rm(outRoot, { recursive: true, force: true });

for (const id of pluginIds) {
  const pluginDir = join(srcRoot, id);
  const manifestPath = join(pluginDir, "plugin.json");
  const manifest = JSON.parse(await readFile(manifestPath, "utf8"));

  if (manifest.id !== id) {
    throw new Error(`${id}: plugin.json id "${manifest.id}" does not match the folder name`);
  }
  if (manifest.version !== EXPECTED_VERSION) {
    throw new Error(`${id}: expected version ${EXPECTED_VERSION}, found ${manifest.version}`);
  }
  if (manifest.entry !== "dist/index.js") {
    throw new Error(`${id}: entry must be dist/index.js`);
  }

  const outDir = join(outRoot, id);
  await mkdir(join(outDir, "dist"), { recursive: true });

  await build({
    entryPoints: [join(pluginDir, "index.ts")],
    outfile: join(outDir, "dist", "index.js"),
    bundle: true,
    format: "esm",
    platform: "browser",
    target: "es2020",
    minify: false,
    sourcemap: false,
    legalComments: "none",
    logLevel: "warning",
  });

  await cp(manifestPath, join(outDir, "plugin.json"));
  await writeFile(
    join(outDir, "BUILD.txt"),
    `${manifest.name} ${manifest.version}\nBuilt ${new Date().toISOString()}\n`,
    "utf8",
  );

  const size = (await readFile(join(outDir, "dist", "index.js"))).length;
  console.log(`built ${id} → dist/${id}/dist/index.js (${(size / 1024).toFixed(0)} KB)`);
}

console.log(`\n${pluginIds.length} plugin bundle(s) in ${outRoot}`);
