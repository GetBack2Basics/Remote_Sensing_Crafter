#!/usr/bin/env node
/** Install the packaged plugins into the GeoLibre desktop app-data folder. */

import { copyFile, mkdir, readdir } from "node:fs/promises";
import { homedir, platform } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = dirname(dirname(fileURLToPath(import.meta.url)));
const zipRoot = join(root, "dist", "zips");

function pluginsDir() {
  if (process.env.GEOLIBRE_PLUGINS_DIR) return process.env.GEOLIBRE_PLUGINS_DIR;
  if (platform() === "win32") {
    if (!process.env.APPDATA) throw new Error("APPDATA is not set");
    return join(process.env.APPDATA, "org.geolibre.desktop", "plugins");
  }
  if (platform() === "darwin") {
    return join(homedir(), "Library", "Application Support", "org.geolibre.desktop", "plugins");
  }
  const dataHome = process.env.XDG_DATA_HOME || join(homedir(), ".local", "share");
  return join(dataHome, "org.geolibre.desktop", "plugins");
}

const target = pluginsDir();
await mkdir(target, { recursive: true });

const zips = (await readdir(zipRoot)).filter((name) => name.endsWith(".zip")).sort();
if (zips.length === 0) {
  console.error("No zips found. Run `npm run package` first.");
  process.exit(1);
}

for (const zip of zips) {
  const id = zip.replace(/-\d+\.\d+\.\d+\.zip$/, "");
  await copyFile(join(zipRoot, zip), join(target, `${id}.zip`));
  console.log(`installed ${id} → ${join(target, `${id}.zip`)}`);
}

console.log(`\nRestart GeoLibre Desktop, then open Plugins → Installed.`);
console.log(`Test project: ${join(root, "examples", "craft-test.geolibre")}`);
