#!/usr/bin/env node
/** Package each built plugin as an installable GeoLibre zip. */

import { createHash } from "node:crypto";
import { mkdir, readFile, readdir, writeFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { createZip } from "./zip.mjs";

const root = dirname(dirname(fileURLToPath(import.meta.url)));
const distRoot = join(root, "dist");
const zipRoot = join(distRoot, "zips");

await mkdir(zipRoot, { recursive: true });

const ids = (await readdir(distRoot, { withFileTypes: true }))
  .filter((entry) => entry.isDirectory() && entry.name !== "zips")
  .map((entry) => entry.name)
  .sort();

const checksums = [];
for (const id of ids) {
  const bundleDir = join(distRoot, id);
  const manifestPath = join(bundleDir, "plugin.json");
  const manifest = JSON.parse(await readFile(manifestPath, "utf8"));

  const entries = [["plugin.json", manifestPath]];
  for (const field of ["entry", "style"]) {
    if (manifest[field]) entries.push([manifest[field], join(bundleDir, manifest[field])]);
  }

  const zip = await createZip(entries);
  const output = join(zipRoot, `${manifest.id}-${manifest.version}.zip`);
  await writeFile(output, zip);
  const sha = createHash("sha256").update(zip).digest("hex");
  checksums.push(`${sha}  ${manifest.id}-${manifest.version}.zip`);
  console.log(`packaged ${manifest.id} ${manifest.version} (${(zip.length / 1024).toFixed(0)} KB)`);
}

await writeFile(join(zipRoot, "SHA256SUMS.txt"), checksums.join("\n") + "\n", "utf8");
console.log(`\n${ids.length} zip(s) in ${zipRoot}`);
