import {
  themes,
  type Project,
  type Figure,
  type Style,
  type Sheet,
} from "./engine";

export type Workspace = Project & {
  project?: string;
  mode?: "home" | "project" | "svg" | "pptx";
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
export function fileStyle(style: Style, pptx: boolean): Style {
  if (!pptx) return style;
  const { icon, corner, ...allowed }: Style = {
    ...themes[style.preset || ""],
    ...style,
  };
  // A preset has implicit shape settings. Neutralize those when projecting to native slides.
  if (allowed.arrow === "hollow") allowed.arrow = "open";
  if (corner != null && corner >= 0) return { ...allowed, corner };
  return allowed;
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
      Object.entries(s.nodes?.[id] || {}).filter(
        ([, style]) => Object.keys(style).length,
      ),
    ]);
  return figures
    .filter(({ id }) => signature(sheet, id) !== signature(saved, id))
    .map((f) => f.id);
}
export function savedPage(saved: Sheet, current: Sheet, id: string): Sheet {
  return {
    ...saved,
    figures: { ...saved.figures, [id]: current.figures?.[id] || {} },
    nodes: { ...saved.nodes, [id]: current.nodes?.[id] || {} },
  };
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
