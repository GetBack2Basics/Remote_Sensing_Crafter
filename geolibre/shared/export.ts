/** Save plugin output through the host dialog, with a browser fallback. */

import type { AppAPI } from "./host-api";

export function exportJson(app: AppAPI, filename: string, data: unknown): void {
  const content = JSON.stringify(data, null, 2);
  if (app.exportTextFile) {
    app.exportTextFile(filename, content, { mimeType: "application/json" });
    return;
  }
  const blob = new Blob([content], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function safeFilename(name: string): string {
  return name.replace(/[^a-z0-9._-]+/gi, "-").replace(/^-+|-+$/g, "") || "craft-output";
}
