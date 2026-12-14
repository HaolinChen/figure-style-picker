import type { Icon } from "./engine";
import type { Target } from "./Canvas";

type Point = { x: number; y: number };
type Box = Point & { width: number; height: number };
export type IconLayout = Box & {
  canHostIcon: boolean;
  obstacles?: Box[];
  outline?: Point[];
};
const round = (n: number) => +n.toFixed(3);
const corners = ({ x, y, width, height }: Box) => [
  { x, y },
  { x: x + width, y },
  { x: x + width, y: y + height },
  { x, y: y + height },
];
function bounds(points: Point[], pad = 0): Box {
  const xs = points.map((p) => p.x);
  const ys = points.map((p) => p.y);
  const x = Math.min(...xs),
    y = Math.min(...ys);
  return {
    x: round(x - pad),
    y: round(y - pad),
    width: round(Math.max(...xs) - x + 2 * pad),
    height: round(Math.max(...ys) - y + 2 * pad),
  };
}
function covers(a: Box, b: Box) {
  return (
    a.x <= b.x + 0.001 &&
    a.y <= b.y + 0.001 &&
    a.x + a.width >= b.x + b.width - 0.001 &&
    a.y + a.height >= b.y + b.height - 0.001
  );
}
function overlap(a: Box, b: Box) {
  // Allow a small gap from lettering and connector strokes.
  const w = Math.min(a.x + a.width, b.x + b.width + 1) - Math.max(a.x, b.x - 1);
  const h =
    Math.min(a.y + a.height, b.y + b.height + 1) - Math.max(a.y, b.y - 1);
  return Math.max(0, w) * Math.max(0, h);
}
function project(m: DOMMatrix, p: Point) {
  return {
    x: round(m.a * p.x + m.c * p.y + m.e),
    y: round(m.b * p.x + m.d * p.y + m.f),
  };
}
function screenBox(node: SVGGraphicsElement, inverse: DOMMatrix, rect?: Box) {
  const matrix = node.getScreenCTM();
  if (!matrix) return;
  const local = inverse.multiply(matrix);
  const box = bounds(
    corners(rect || node.getBBox()).map((p) => project(local, p)),
  );
  return { box, local };
}
function visible(value: string) {
  return !/^(none|transparent|rgba\(.*?,\s*0\))$/i.test(value);
}
function appearance(el: SVGGraphicsElement) {
  const css = getComputedStyle(el);
  if (
    css.display === "none" ||
    css.visibility === "hidden" ||
    css.opacity === "0"
  )
    return;
  const fill =
    !el.matches("line,polyline") &&
    visible(css.fill || el.getAttribute("fill") || "black") &&
    css.fillOpacity !== "0";
  const weight =
    visible(css.stroke || el.getAttribute("stroke") || "none") &&
    css.strokeOpacity !== "0"
      ? parseFloat(css.strokeWidth || el.getAttribute("stroke-width") || "1")
      : 0;
  if (fill || weight || el.matches("image,use,[data-drag]"))
    return { fill, weight };
}
function sample(shape: SVGGeometryElement, matrix: DOMMatrix, steps: number) {
  const length = shape.getTotalLength();
  return Array.from({ length: steps + 1 }, (_, i) =>
    project(matrix, shape.getPointAtLength((length * i) / steps)),
  );
}
const ignored = "defs,marker,mask,clipPath,symbol,pattern";

// Icon coordinates are in the picked group's own units, before its transform.
// Project all visible objects, including siblings, into that same coordinate space.
export function measureIconHost(group: SVGGElement): IconLayout {
  const svg = group.ownerSVGElement;
  const inverse = group.getScreenCTM()?.inverse();
  const unavailable = { x: 0, y: 0, width: 0, height: 0, canHostIcon: false };
  if (
    !svg ||
    !inverse ||
    !Number.isFinite(inverse.a) ||
    group.id === "a:paper" ||
    (group.hasAttribute("data-shape-id") && !group.id.startsWith("n:")) ||
    group.id.startsWith("e:")
  )
    return unavailable;
  const page = svg.viewBox.baseVal.width
    ? screenBox(svg, inverse, svg.viewBox.baseVal)?.box
    : undefined;
  let host:
    | { node: SVGGeometryElement; box: Box; local: DOMMatrix }
    | undefined;
  for (const node of group.querySelectorAll<SVGGeometryElement>(
    "rect,circle,ellipse,polygon,path",
  )) {
    if (
      node.closest("[data-pick]") !== group ||
      node.closest(ignored + ',[data-drag],[data-readonly="true"]') ||
      node.matches("[marker-start],[marker-end]")
    )
      continue;
    const paint = appearance(node);
    if (!paint) continue;
    if (
      node.matches("path") &&
      !/z/i.test(node.getAttribute("d") || "") &&
      !(paint.fill && node.hasAttribute("fill"))
    )
      continue;
    const mapped = screenBox(node, inverse);
    if (!mapped) continue;
    const { box } = mapped;
    if (
      Math.min(box.width, box.height) < 3 ||
      (node.matches("rect") && page && covers(box, page))
    )
      continue;
    if (!host || box.width * box.height > host.box.width * host.box.height)
      host = { node, ...mapped };
  }
  if (!host) return unavailable;
  const { box, node, local } = host;
  const obstacles: Box[] = [];
  const outline =
    "getTotalLength" in node &&
    (!node.matches("rect") ||
      node.hasAttribute("rx") ||
      Math.abs(local.b) + Math.abs(local.c) > 0.001)
      ? sample(node, local, 64)
      : undefined;
  for (const el of svg.querySelectorAll<SVGGraphicsElement>(
    "text,image,use,rect,ellipse,circle,line,polyline,polygon,path,[data-drag]",
  )) {
    if (el === node || el.closest(ignored) || el.closest('[id="a:paper"]'))
      continue;
    const drag = el.closest("[data-drag]");
    if (drag && (drag !== el || drag.closest("[data-pick]") === group))
      continue;
    const paint = appearance(el);
    if (!paint) continue;
    const mapped = screenBox(el, inverse);
    if (!mapped) continue;
    const { box: region, local: matrix } = mapped;
    if (!overlap(box, region)) continue;
    // The page and large background panels behind a module are not obstacles.
    if (
      el.matches("rect") &&
      covers(region, box) &&
      ((page && covers(region, page)) ||
        el.compareDocumentPosition(node) & Node.DOCUMENT_POSITION_FOLLOWING)
    )
      continue;
    const scale = Math.max(
      Math.hypot(matrix.a, matrix.b),
      Math.hypot(matrix.c, matrix.d),
    );
    const pad = (paint.weight * scale) / 2;
    if (
      !paint.fill &&
      el.matches("line,polyline,path") &&
      region.width &&
      region.height &&
      "getTotalLength" in el
    ) {
      // A bent connector's bounding box can span an entire diagram. Reserve
      // only the intervals along the stroke that intersect this module.
      const shape = el as SVGGeometryElement;
      const points = sample(
        shape,
        matrix,
        Math.min(
          256,
          Math.max(2, Math.ceil((shape.getTotalLength() * scale) / 3)),
        ),
      );
      for (let i = 1; i < points.length; i++) {
        const segment = bounds([points[i - 1], points[i]], pad);
        if (overlap(box, segment)) obstacles.push(segment);
      }
    } else obstacles.push(bounds(corners(region), pad));
  }
  return { ...box, canHostIcon: true, obstacles, outline };
}

function inside({ x, y }: Point, outline: Point[]) {
  let hit = false;
  for (let i = 0, j = outline.length - 1; i < outline.length; j = i++) {
    const a = outline[i],
      b = outline[j];
    if (
      a.y > y !== b.y > y &&
      x < a.x + ((y - a.y) * (b.x - a.x)) / (b.y - a.y)
    )
      hit = !hit;
  }
  return hit;
}
function fits(target: Target, box: Box) {
  return (
    covers(target, box) &&
    (!target.outline || corners(box).every((p) => inside(p, target.outline!)))
  );
}
function position(
  target: Target,
  width: number,
  height: number,
  col: number,
  row: number,
) {
  const dx = target.width - width,
    dy = target.height - height;
  const inset = Math.max(0, Math.min(3, dx / 4, dy / 4));
  const midX = target.x + dx / 2,
    midY = target.y + dy / 2;
  for (let i = 10; i >= 0; i--) {
    const x = round(midX + ((col - 1) * (dx / 2 - inset) * i) / 10);
    const y = round(midY + ((row - 1) * (dy / 2 - inset) * i) / 10);
    if (!i || !target.outline || fits(target, { x, y, width, height }))
      return { x, y };
  }
  return { x: midX, y: midY };
}
export function alignIcon(
  target: Target,
  icon: Icon,
  col: number,
  row: number,
) {
  return position(
    target,
    icon.width ?? icon.size,
    icon.height ?? icon.size,
    col,
    row,
  );
}
export function iconWarnings(target: Target, icon: Icon) {
  const box = {
    x: icon.x,
    y: icon.y,
    width: icon.width ?? icon.size,
    height: icon.height ?? icon.size,
  };
  return {
    outside: !fits(target, box),
    collision: !!target.obstacles?.some((b) => overlap(box, b) > 0),
  };
}

const places = [
  [0, 1],
  [0, 0],
  [2, 1],
  [2, 0],
  [0, 2],
  [2, 2],
  [1, 0],
  [1, 2],
  [1, 1],
];
export function autoPlace(target: Target, icon?: Icon) {
  if (!target.canHostIcon)
    return {
      x: icon?.x ?? target.x,
      y: icon?.y ?? target.y,
      size: icon?.size ?? 6,
    };
  const sx = icon?.width ? icon.width / icon.size : 1,
    sy = icon?.height ? icon.height / icon.size : 1;
  const short = Math.min(target.width / sx, target.height / sy);
  const minimum = Math.min(6, short);
  const preferred = Math.max(
    minimum,
    Math.floor(
      Math.min(24, short * 0.45, Math.max(target.width, target.height) * 0.25),
    ),
  );
  let best = { x: target.x, y: target.y, size: minimum };
  let score = Infinity;
  for (
    let size = preferred;
    size >= minimum;
    size = Math.max(minimum, size - 1)
  ) {
    for (const [col, row] of places) {
      const width = size * sx,
        height = size * sy;
      const { x, y } = position(target, width, height, col, row);
      const box = { x, y, width, height };
      const cost =
        (fits(target, box) ? 0 : 1e9) +
        (target.obstacles || []).reduce((sum, b) => sum + overlap(box, b), 0);
      if (cost < score) {
        best = { x, y, size };
        score = cost;
        if (!score) return best;
      }
    }
    if (size === minimum) break;
  }
  return best;
}
