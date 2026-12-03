#!/usr/bin/env node
/** Validate built bundles and packaged zips without launching GeoLibre. */

import { readFile, readdir } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { listZipEntries } from "./zip.mjs";

const root = dirname(dirname(fileURLToPath(import.meta.url)));
const distRoot = join(root, "dist");
const zipRoot = join(distRoot, "zips");
const EXPECTED_VERSION = "1.0.0";

const failures = [];
function check(condition, message) {
  if (!condition) failures.push(message);
}

const ids = (await readdir(distRoot, { withFileTypes: true }))
  .filter((entry) => entry.isDirectory() && entry.name !== "zips")
  .map((entry) => entry.name)
  .sort();

check(ids.length === 5, `expected 5 plugin bundles, found ${ids.length}`);

for (const id of ids) {
  const bundleDir = join(distRoot, id);
  const manifest = JSON.parse(await readFile(join(bundleDir, "plugin.json"), "utf8"));
  check(manifest.id === id, `${id}: manifest id is ${manifest.id}`);
  check(manifest.version === EXPECTED_VERSION, `${id}: version is ${manifest.version}`);
  check(manifest.entry === "dist/index.js", `${id}: unexpected entry ${manifest.entry}`);

  const code = await readFile(join(bundleDir, manifest.entry), "utf8");
  check(
    !/(?:from|import)\s*\(?\s*["']\.\.?\//.test(code),
    `${id}: bundle contains a relative import`,
  );
  check(/export\s*\{/.test(code), `${id}: bundle has no ESM export`);

  const zipPath = join(zipRoot, `${id}-${manifest.version}.zip`);
  const zip = await readFile(zipPath);
  const names = listZipEntries(zip);
  check(names.includes("plugin.json"), `${id}: zip is missing plugin.json at the root`);
  check(names.includes(manifest.entry), `${id}: zip is missing ${manifest.entry}`);
  check(!names.some((name) => name.includes("..")), `${id}: zip contains a parent path`);
  console.log(
    `ok ${id} ${manifest.version} — ${(code.length / 1024).toFixed(0)} KB bundle, ${(
      zip.length / 1024
    ).toFixed(0)} KB zip`,
  );
}

if (failures.length > 0) {
  console.error("\nSmoke test failed:");
  for (const failure of failures) console.error(`  - ${failure}`);
  process.exit(1);
}
console.log("\nSmoke test passed.");
