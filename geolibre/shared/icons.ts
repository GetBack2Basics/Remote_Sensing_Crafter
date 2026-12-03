/** Inline SVG icons so a bundle needs no external asset fetches. */

function svgDataUri(body: string, stroke = "#0f766e"): string {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="${stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${body}</svg>`;
  return `data:image/svg+xml,${encodeURIComponent(svg)}`;
}

export const ICON_PIXEL = svgDataUri(
  '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><path d="M17.5 14v7M14 17.5h7"/>',
);

export const ICON_GRID = svgDataUri(
  '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M3 15h18M9 3v18M15 3v18"/>',
);

export const ICON_FLICKER = svgDataUri(
  '<path d="M4 7h9l-2-2m2 2-2 2"/><path d="M20 17h-9l2-2m-2 2 2 2"/><rect x="3" y="10" width="18" height="4" rx="1"/>',
);

export const ICON_MARKER = svgDataUri(
  '<path d="M12 21s7-5.4 7-11a7 7 0 1 0-14 0c0 5.6 7 11 7 11Z"/><circle cx="12" cy="10" r="2.5"/>',
);

export const ICON_PROJECT = svgDataUri(
  '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/><path d="M3 11h18"/>',
);
