#!/usr/bin/env node
/** Open a Craft project (or the default test project) in an installed GeoLibre Desktop app. */

import { access, constants } from "node:fs/promises";
import { spawn, spawnSync } from "node:child_process";
import { homedir, platform } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = dirname(dirname(fileURLToPath(import.meta.url)));
const defaultProject = join(root, "examples", "craft-test.geolibre");

async function exists(path) {
  try {
    await access(path, constants.F_OK);
    return true;
  } catch {
    return false;
  }
}

const args = process.argv.slice(2);
if (args.includes("-h") || args.includes("--help")) {
  console.log("Usage: node scripts/launch-desktop.mjs [project-file]");
  process.exit(0);
}

let project = defaultProject;
const projectArg = args[0];
if (projectArg) {
  const fromCwd = resolve(process.cwd(), projectArg);
  const fromRoot = resolve(root, projectArg);
  if (await exists(fromCwd)) {
    project = fromCwd;
  } else if (await exists(fromRoot)) {
    project = fromRoot;
  } else {
    console.error(`Project file not found: ${projectArg}`);
    process.exit(1);
  }
}

const candidates = [
  process.env.GEOLIBRE_EXE,
  process.env.LOCALAPPDATA && join(process.env.LOCALAPPDATA, "Programs", "GeoLibre", "GeoLibre.exe"),
  process.env.LOCALAPPDATA && join(process.env.LOCALAPPDATA, "Programs", "geolibre-desktop", "GeoLibre.exe"),
  process.env.LOCALAPPDATA && join(process.env.LOCALAPPDATA, "GeoLibre", "GeoLibre.exe"),
  process.env.PROGRAMFILES && join(process.env.PROGRAMFILES, "GeoLibre", "GeoLibre.exe"),
  process.env["PROGRAMFILES(X86)"] && join(process.env["PROGRAMFILES(X86)"], "GeoLibre", "GeoLibre.exe"),
  join(homedir(), "Applications", "GeoLibre.app"),
].filter(Boolean);

let executable = null;
for (const candidate of candidates) {
  if (await exists(candidate)) {
    executable = candidate;
    break;
  }
}

// Fall back to PATH, so a package-manager install outside the usual folders
// still works.
if (!executable) {
  const lookup = spawnSync(platform() === "win32" ? "where" : "which", ["geolibre"], {
    encoding: "utf8",
  });
  const first = lookup.status === 0 ? lookup.stdout.split(/\r?\n/).find(Boolean) : null;
  if (first && (await exists(first.trim()))) executable = first.trim();
}

if (!executable) {
  console.error("Could not find an installed GeoLibre Desktop app.");
  console.error("");
  console.error("Install GeoLibre Desktop, or set GEOLIBRE_EXE to the executable, then run:");
  console.error(`  node scripts/launch-desktop.mjs`);
  console.error("");
  console.error("To run from source instead:");
  console.error("  cd C:\\Projects\\GeoLibre && npm run tauri dev");
  console.error("");
  console.error(`The plugins are installed in ${join(process.env.APPDATA ?? "", "org.geolibre.desktop", "plugins")}.`);
  console.error(`Open the project manually: ${project}`);
  process.exit(1);
}

const isMacApp = platform() === "darwin" && executable.endsWith(".app");
const child = isMacApp
  ? spawn("open", ["-a", executable, project], { detached: true, stdio: "ignore" })
  : spawn(executable, [project], { detached: true, stdio: "ignore" });
child.unref();
console.log(`Launched ${executable}`);
console.log(`Opened ${project}`);
