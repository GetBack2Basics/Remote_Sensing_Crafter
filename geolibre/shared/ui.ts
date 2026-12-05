/** Small DOM and styling helpers shared by every Craft GeoLibre plugin. */

const STYLE_ID = "craft-suite-styles";

const CSS = `
.craft-panel { display: flex; flex-direction: column; height: 100%; min-height: 0;
  font: 13px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; color: #1f2937; }
@media (prefers-color-scheme: dark) { .craft-panel { color: #e5e7eb; } }
.craft-head { padding: 14px 16px 10px; border-bottom: 1px solid rgba(128,128,128,.22); }
.craft-head-row { display: flex; align-items: center; gap: 8px; }
.craft-title { margin: 0; font-size: 15px; font-weight: 650; letter-spacing: -.01em; }
.craft-tag { margin: 5px 0 0; font-size: 11.5px; opacity: .68; }
.craft-badge { margin-left: auto; font-size: 10px; font-weight: 600; letter-spacing: .04em;
  text-transform: uppercase; padding: 2px 6px; border-radius: 999px;
  background: rgba(15,118,110,.14); color: #0f766e; }
@media (prefers-color-scheme: dark) { .craft-badge { color: #5eead4; } }
.craft-body { flex: 1; min-height: 0; overflow: auto; padding: 12px 16px 20px; }
.craft-section { margin: 0 0 16px; }
.craft-section > h3 { margin: 0 0 7px; font-size: 10.5px; font-weight: 700; letter-spacing: .07em;
  text-transform: uppercase; opacity: .55; }
.craft-row { display: flex; gap: 8px; align-items: center; }
.craft-row > * { min-width: 0; }
.craft-row.wrap { flex-wrap: wrap; }
.craft-grow { flex: 1; }
.craft-field { display: flex; flex-direction: column; gap: 3px; margin: 0 0 9px; }
.craft-field > label { font-size: 11.5px; opacity: .72; }
.craft-input, .craft-select, .craft-textarea {
  width: 100%; box-sizing: border-box; font: inherit; font-size: 12.5px; color: inherit;
  background: rgba(127,127,127,.08); border: 1px solid rgba(127,127,127,.35);
  border-radius: 6px; padding: 6px 8px; outline: none; }
.craft-input:focus, .craft-select:focus, .craft-textarea:focus {
  border-color: #0f766e; box-shadow: 0 0 0 2px rgba(15,118,110,.16); }
.craft-textarea { min-height: 110px; resize: vertical; font-family: ui-monospace, "Cascadia Code", monospace;
  font-size: 11.5px; line-height: 1.5; }
.craft-btn { font: inherit; font-size: 12px; font-weight: 550; color: inherit; cursor: pointer;
  background: rgba(127,127,127,.12); border: 1px solid rgba(127,127,127,.32);
  border-radius: 6px; padding: 6px 10px; white-space: nowrap; }
.craft-btn:hover { background: rgba(127,127,127,.2); }
.craft-btn:disabled { opacity: .45; cursor: not-allowed; }
.craft-btn.primary { background: #0f766e; border-color: #0f766e; color: #fff; }
.craft-btn.primary:hover { background: #115e59; }
.craft-btn.danger { color: #b91c1c; border-color: rgba(185,28,28,.4); }
.craft-icon-btn { font: inherit; font-size: 14px; line-height: 1; color: inherit; cursor: pointer;
  background: transparent; border: 1px solid rgba(127,127,127,.28); border-radius: 6px;
  padding: 3px 7px; }
.craft-icon-btn:hover { background: rgba(127,127,127,.14); }
.craft-icon-btn[aria-expanded="true"] { background: rgba(15,118,110,.14); border-color: #0f766e; color: #0f766e; }
.craft-settings-drawer { margin-bottom: 12px; padding: 10px; border-radius: 6px;
  border: 1px solid rgba(127,127,127,.26); background: rgba(127,127,127,.05); }
.craft-settings-drawer[hidden] { display: none; }
.craft-note { margin: 6px 0 0; font-size: 11.5px; line-height: 1.5; opacity: .7; }
.craft-status { margin-top: 8px; font-size: 11.5px; min-height: 16px; }
.craft-status.ok { color: #047857; }
.craft-status.err { color: #b91c1c; }
.craft-status.busy { opacity: .7; }
@media (prefers-color-scheme: dark) {
  .craft-status.ok { color: #6ee7b7; }
  .craft-status.err { color: #fca5a5; }
}
.craft-list { display: flex; flex-direction: column; gap: 1px; max-height: 190px; overflow: auto;
  border: 1px solid rgba(127,127,127,.28); border-radius: 6px; padding: 4px; }
.craft-list label { display: flex; align-items: center; gap: 7px; padding: 3px 5px;
  border-radius: 4px; font-size: 12px; cursor: pointer; }
.craft-list label:hover { background: rgba(127,127,127,.12); }
.craft-list .meta { margin-left: auto; font-size: 10px; opacity: .55; }
.craft-kv { display: grid; grid-template-columns: auto 1fr; gap: 2px 12px; margin: 0;
  font-size: 12px; }
.craft-kv dt { opacity: .62; }
.craft-kv dd { margin: 0; font-variant-numeric: tabular-nums; }
.craft-swatch { width: 9px; height: 9px; border-radius: 2px; background: #0f766e; flex: none; }
.craft-divider { height: 1px; background: rgba(128,128,128,.22); margin: 12px 0; }
`;

export function ensureStyles(): void {
  if (typeof document === "undefined" || document.getElementById(STYLE_ID)) return;
  const style = document.createElement("style");
  style.id = STYLE_ID;
  style.textContent = CSS;
  document.head.appendChild(style);
}

type Child = Node | string | null | undefined | false;

interface ElProps {
  class?: string;
  text?: string;
  title?: string;
  type?: string;
  value?: string;
  placeholder?: string;
  checked?: boolean;
  disabled?: boolean;
  rows?: number;
  step?: string;
  min?: string;
  max?: string;
  htmlFor?: string;
  onclick?: (event: MouseEvent) => void;
  onchange?: (event: Event) => void;
  oninput?: (event: Event) => void;
  [key: string]: unknown;
}

export function el<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  props: ElProps = {},
  children: Child[] = [],
): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "class") node.className = String(value);
    else if (key === "text") node.textContent = String(value);
    else if (key === "htmlFor") node.setAttribute("for", String(value));
    else if (key === "checked") (node as HTMLInputElement).checked = Boolean(value);
    else if (key === "value") (node as HTMLInputElement).value = String(value);
    else if (key === "disabled") (node as HTMLButtonElement).disabled = Boolean(value);
    else if (key === "onclick") node.addEventListener("click", value as EventListener);
    else if (key === "onchange") node.addEventListener("change", value as EventListener);
    else if (key === "oninput") node.addEventListener("input", value as EventListener);
    else if (key === "rows") node.setAttribute("rows", String(value));
    else if (key === "title") node.setAttribute("title", String(value));
    else node.setAttribute(key, String(value));
  }
  for (const child of children) {
    if (child === null || child === undefined || child === false) continue;
    node.append(typeof child === "string" ? document.createTextNode(child) : child);
  }
  return node;
}

export interface PanelParts {
  body: HTMLElement;
  setStatus: (message: string, kind?: "ok" | "err" | "busy") => void;
}

export function mountPanel(
  container: HTMLElement,
  opts: { title: string; tagline: string; badge?: string; actions?: HTMLElement[] },
): PanelParts {
  ensureStyles();
  container.replaceChildren();
  const root = el("div", { class: "craft-panel" });
  const head = el("div", { class: "craft-head" }, [
    el("div", { class: "craft-head-row" }, [
      el("h2", { class: "craft-title", text: opts.title }),
      opts.badge ? el("span", { class: "craft-badge", text: opts.badge }) : null,
      ...(opts.actions ?? []),
    ]),
    el("p", { class: "craft-tag", text: opts.tagline }),
  ]);
  const body = el("div", { class: "craft-body" });
  root.append(head, body);
  container.append(root);

  let statusEl: HTMLElement | null = null;
  const setStatus = (message: string, kind?: "ok" | "err" | "busy"): void => {
    if (!statusEl) {
      statusEl = el("div", { class: "craft-status" });
      body.append(statusEl);
    }
    statusEl.textContent = message;
    statusEl.className = `craft-status${kind ? ` ${kind}` : ""}`;
  };
  return { body, setStatus };
}

export function section(title: string, children: Child[]): HTMLElement {
  return el("section", { class: "craft-section" }, [
    el("h3", { text: title }),
    ...children,
  ]);
}

export function field(label: string, control: HTMLElement, hint?: string): HTMLElement {
  return el("div", { class: "craft-field" }, [
    el("label", { text: label }),
    control,
    hint ? el("span", { class: "craft-note", text: hint }) : null,
  ]);
}

export function row(children: Child[], wrap = false): HTMLElement {
  return el("div", { class: wrap ? "craft-row wrap" : "craft-row" }, children);
}

export function button(
  label: string,
  onClick: (event: MouseEvent) => void,
  variant?: "primary" | "danger",
): HTMLButtonElement {
  return el("button", {
    class: `craft-btn${variant ? ` ${variant}` : ""}`,
    type: "button",
    text: label,
    onclick: onClick,
  });
}

export function input(
  value = "",
  placeholder = "",
  type = "text",
): HTMLInputElement {
  return el("input", { class: "craft-input", type, value, placeholder });
}

export function numberInput(value: number, step = "1"): HTMLInputElement {
  return el("input", {
    class: "craft-input",
    type: "number",
    value: String(value),
    step,
  });
}

export function textarea(value = "", rows = 7): HTMLTextAreaElement {
  return el("textarea", { class: "craft-textarea", rows }, [value]);
}

export function select(
  options: Array<{ value: string; label: string }>,
  value?: string,
): HTMLSelectElement {
  const node = el("select", { class: "craft-select" });
  for (const option of options) {
    const opt = el("option", { value: option.value, text: option.label });
    if (option.value === value) opt.selected = true;
    node.append(opt);
  }
  return node;
}

export function checkbox(
  label: string,
  checked: boolean,
  onChange: (checked: boolean) => void,
  meta?: string,
): HTMLLabelElement {
  const box = el("input", { type: "checkbox", checked });
  box.addEventListener("change", () => onChange(box.checked));
  return el("label", {}, [
    box,
    el("span", { text: label }),
    meta ? el("span", { class: "meta", text: meta }) : null,
  ]);
}

export function kv(entries: Array<[string, string]>): HTMLElement {
  const list = el("dl", { class: "craft-kv" });
  for (const [key, value] of entries) {
    list.append(el("dt", { text: key }), el("dd", { text: value }));
  }
  return list;
}

export function note(text: string): HTMLElement {
  return el("p", { class: "craft-note", text });
}

export function divider(): HTMLElement {
  return el("div", { class: "craft-divider" });
}

export function formatNumber(value: number, digits = 2): string {
  if (!Number.isFinite(value)) return "n/a";
  if (Number.isInteger(value)) return String(value);
  return value.toFixed(digits);
}

export function formatBounds(bounds: [number, number, number, number]): string {
  return bounds.map((value) => value.toFixed(3)).join(", ");
}

export function panelStillMounted(
  container: HTMLElement | undefined,
  expectedTitle: string,
  activePanelId?: string | null,
  panelId?: string,
): boolean {
  if (!container || !container.isConnected) return false;
  if (
    activePanelId !== undefined &&
    activePanelId !== null &&
    panelId &&
    activePanelId !== panelId
  ) {
    return false;
  }
  return container.querySelector(".craft-title")?.textContent?.trim() === expectedTitle;
}
