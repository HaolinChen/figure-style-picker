import {
  parse,
  themes,
  type Project,
  type Figure,
  type Style,
  type Sheet,
} from "./engine";

export type Workspace = Project & {
  project?: string;
  mode?: "home" | "project" | "svg" | "pptx";
  bound?: boolean;
  page?: number;
  powerpoint?: boolean;
};
export type T = (en: string, zh: string) => string;
export type Format = "svg" | "pptx" | "pdf" | "png";
// The native preview and SVG share the same intrinsic aspect ratio. Use the
// original dimensions only when no valid viewBox is available.
export function diagramRatio(svg: string) {
  const root = new DOMParser().parseFromString(
    svg,
    "image/svg+xml",
  ).documentElement;
  const box = (root.getAttribute("viewBox") || "")
    .trim()
    .split(/[\s,]+/)
    .map(Number);
  const width = box[2] || parseFloat(root.getAttribute("width") || "");
  const height = box[3] || parseFloat(root.getAttribute("height") || "");
  return width > 0 && height > 0 && Number.isFinite(width / height)
    ? width / height
    : 0;
}
export function validDpi(dpi: number) {
  return Number.isInteger(dpi) && dpi >= 36 && dpi <= 2400;
}
export function pageOf(doc: Workspace) {
  return Math.max(0, Math.min(doc.figures.length - 1, (doc.page || 1) - 1));
}

// Match explicit source IDs only. The renderer also assigns positional keys
// to anonymous groups and top-level primitives, which can shift on reload.
const generated = /^(?:group|item)-\d+$/;
const independentGroup = /^[necals]:/;
const primitives = "rect,circle,ellipse,path,line,polyline,polygon,text";
const excluded =
  'defs,marker,mask,clipPath,symbol,pattern,[data-readonly="true"],[data-drag],[display="none"],[visibility="hidden"]';
function selectionIdentity(figure: Figure, key: string) {
  const doc = parse(figure.svg);
  const root = doc.documentElement;
  const native = figure.slideId !== undefined;
  if (native !== !!root.querySelector("[data-shape-id]")) return;
  const ids = new Map<string, Element | null>();
  for (const el of doc.querySelectorAll("[id]"))
    ids.set(el.id, ids.has(el.id) ? null : el);
  const node = ids.get(key);
  if (!node || node.closest(excluded)) return;
  for (const el of root.querySelectorAll("[data-pick]"))
    if (el !== node && el.getAttribute("data-pick") === key) return;
  if (
    native &&
    (!node.matches("g") ||
      !/^[ne]:\d+$/.test(key) ||
      node.getAttribute("data-shape-id") !== key.slice(2))
  )
    return;
  if (!node.matches("g"))
    return node.parentElement === root && node.matches(primitives)
      ? node.localName
      : undefined;
  if (node.parentElement?.closest("g") && !independentGroup.test(key)) return;
  const parents: string[] = [];
  for (
    let g = node.parentElement?.closest("g");
    g;
    g = g.parentElement?.closest("g")
  ) {
    if (!g.id || generated.test(g.id) || ids.get(g.id) !== g) return;
    if (native && g.id !== "c:" + g.getAttribute("data-shape-id")) return;
    parents.push(g.id);
  }
  // Labels and positions may change. Check the geometry owned by this
  // selection, excluding independently selectable child groups.
  const own = Array.from(node.querySelectorAll(primitives)).filter((el) => {
    if (el.closest(excluded)) return false;
    for (
      let g = el.closest("g");
      g && g !== node;
      g = g.parentElement?.closest("g") ?? null
    )
      if (independentGroup.test(g.id)) return false;
    return true;
  });
  const shape = own.find((el) => el.localName !== "text") ?? own[0];
  if (shape) return JSON.stringify([parents, shape.localName]);
}
export function restoredSelection(
  before: Figure,
  after: Figure,
  key?: string,
): string | undefined {
  if (
    !key?.trim() ||
    key === "a:paper" ||
    generated.test(key) ||
    before.slideId !== after.slideId
  )
    return;
  try {
    const previous = selectionIdentity(before, key);
    if (previous && previous === selectionIdentity(after, key)) return key;
  } catch {
    // A missing or invalid preview must not prevent loading the new file.
    return;
  }
}
export function fileStyle(style: Style, pptx: boolean): Style {
  if (!pptx) return style;
  const { corner, ...allowed }: Style = {
    ...themes[style.preset || ""],
    ...style,
  };
  // Shape presets can contain SVG-only corners or arrowheads.
  if (allowed.arrow === "hollow") allowed.arrow = "open";
  if (corner != null && corner >= 0) return { ...allowed, corner };
  return allowed;
}
export function originalSheet(figure: Figure): Sheet {
  const icons = Object.entries(figure.originalIcons || {});
  return icons.length
    ? {
        nodes: {
          [figure.id]: Object.fromEntries(
            icons.map(([key, icon]) => [key, { icon }]),
          ),
        },
      }
    : {};
}
export function outputTypes(doc: Workspace, connected: boolean): Format[] {
  if (doc.mode === "pptx")
    return doc.powerpoint ? ["pptx", "pdf", "png"] : ["pptx"];
  return connected ? ["svg", "pdf", "png", "pptx"] : ["svg", "pdf", "png"];
}
export function orderBySlide(figures: Figure[]) {
  return [...figures].sort((a, b) => a.order - b.order);
}
export function reorder(
  figures: Figure[],
  source: string,
  destination: string,
) {
  const ordered = orderBySlide(figures);
  const start = ordered.findIndex((f) => f.id === source);
  const end = ordered.findIndex((f) => f.id === destination);
  if (start === end || start === -1 || end === -1) return figures;
  ordered.splice(end, 0, ...ordered.splice(start, 1));
  const positions = new Map(ordered.map((f, i) => [f.id, i + 1]));
  return figures.map((f) => ({ ...f, order: positions.get(f.id)! }));
}
export function dirtyPages(sheet: Sheet, saved: Sheet, figures: Figure[]) {
  const signature = (s: Sheet, id: string) =>
    JSON.stringify([
      s.figures?.[id] || {},
      Object.entries(s.nodes?.[id] || {}).filter(([, style]) =>
        Object.values(style).some((value) => value !== undefined),
      ),
    ]);
  return figures
    .filter(({ id }) => signature(sheet, id) !== signature(saved, id))
    .map((f) => f.id);
}
export async function readDiagram(file: File, t: T) {
  const extension = file.name.split(".").at(-1)?.toLowerCase();
  if (extension !== "svg" && extension !== "pptx")
    throw Error(
      t("Choose an SVG or a PPTX file.", "请选择 SVG 或 PPTX 文件。"),
    );
  const limit = extension === "pptx" ? 24 : 8;
  if (!file.size || file.size > limit * 1024 * 1024)
    throw Error(
      t("Choose a nonempty file up to ", "文件不能为空，且不能超过 ") +
        limit +
        " MiB.",
    );
  const content = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(reader.error);
    reader.onload = () => resolve(String(reader.result).split(",")[1]);
    reader.readAsDataURL(file);
  });
  return { name: file.name, content };
}
export function capabilities(group: Element) {
  const contains = (s: string) =>
    Array.from(group.querySelectorAll(s)).some(
      (el) => !el.closest('[data-readonly="true"],[data-drag],defs,marker'),
    );
  const stroke = contains('[stroke]:not([stroke="none"])');
  const text = contains("text");
  const fill = contains(
    'rect:not([fill="none"]),ellipse:not([fill="none"]),circle:not([fill="none"]),polygon:not([fill="none"]),path[fill]:not([fill="none"])',
  );
  const dashed = contains(
    'line[stroke]:not([stroke="none"]),polyline[stroke]:not([stroke="none"]),path[stroke]:not([stroke="none"])',
  );
  const arrow = contains("[marker-start],[marker-end]");
  const corners = contains(
    'rect:not([stroke="none"]),rect[fill]:not([fill="none"])[data-pptx-id]',
  );
  return { text, stroke, fill, dashed, arrow, corners };
}
