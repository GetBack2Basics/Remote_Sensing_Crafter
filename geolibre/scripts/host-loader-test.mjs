#!/usr/bin/env node
/**
 * Optional integration check: validate the packaged zips with GeoLibre's own
 * archive loader (`bundleFromZipBytes`), then import the extracted entry.
 *
 * Set GEOLIBRE_REPO when the checkout is not a sibling of this repository.
 * Skips with a message when the loader cannot be found, so `npm run verify`
 * stays usable without GeoLibre.
 */

import { access, readFile, readdir } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const root = dirname(dirname(fileURLToPath(import.meta.url)));
const repo = process.env.GEOLIBRE_REPO || resolve(root, "..", "..", "GeoLibre");
const loaderPath = join(
  repo,
  "apps",
  "geolibre-desktop",
  "src",
  "lib",
  "plugin-archive-unpack.ts",
);

try {
  await access(loaderPath);
} catch {
  console.log(`Skipped host loader test: no GeoLibre checkout at ${repo}.`);
  console.log("Set GEOLIBRE_REPO to a GeoLibre checkout to run it.");
  process.exit(0);
}

const { bundleFromZipBytes } = await import(pathToFileURL(loaderPath).href);
const zipRoot = join(root, "dist", "zips");
const zips = (await readdir(zipRoot)).filter((name) => name.endsWith(".zip")).sort();

if (zips.length === 0) {
  console.error("No zips found. Run `npm run package` first.");
  process.exit(1);
}

for (const name of zips) {
  const bytes = new Uint8Array(await readFile(join(zipRoot, name)));
  const bundle = await bundleFromZipBytes(name, bytes);
  // Node has no blob: module imports, so use the same source through a data URL;
  // the point is the loader extracted the exact self-contained entry.
  const source = `data:text/javascript;base64,${Buffer.from(
    bundle.entrySource,
    "utf8",
  ).toString("base64")}`;
  const module = await import(source);
  const plugin = module.default ?? module.plugin;

  if (!plugin) throw new Error(`${name}: entry did not export a plugin`);
  if (plugin.id !== bundle.manifest.id) throw new Error(`${name}: id mismatch`);
  if (plugin.name !== bundle.manifest.name) throw new Error(`${name}: name mismatch`);
  if (plugin.version !== bundle.manifest.version) throw new Error(`${name}: version mismatch`);

  console.log(
    `host loader ok ${name}: ${plugin.id} ${plugin.version}, ` +
      `${(bundle.entrySource.length / 1024).toFixed(0)} KB entry`,
  );
}
console.log("GeoLibre archive loader accepted every zip.");
