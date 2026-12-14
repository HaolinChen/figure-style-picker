type Attribute = "fill" | "stroke";
export const paintTargets =
  "rect,ellipse,path,polyline,polygon,circle,line,text,tspan";

// Inline CSS takes precedence over a presentation attribute. Both paint
// properties inherit, including an explicit "none" on a parent group.
export function declaredPaint(el: Element, attr: Attribute): string {
  for (let node: Element | null = el; node; node = node.parentElement) {
    const value = (
      (node as SVGElement).style?.getPropertyValue(attr) ||
      node.getAttribute(attr)
    )?.trim();
    if (value && value !== "inherit" && value !== "unset") return value;
  }
  return attr === "fill" ? "#000000" : "none";
}

type Pair = Record<Attribute, string>;

// A detached XML document has no CSS cascade. Resolve embedded stylesheet
// rules only when an SVG edit needs them, in the same isolation as the canvas.
export function stylesheetPaints(root: Element, shapes: Element[]) {
  const result = new Map<Element, Pair>();
  if (!root.querySelector("style") || !shapes.length) return result;
  const host = document.createElement("div");
  host.style.display = "none";
  const copy = document.importNode(root, true);
  host.attachShadow({ mode: "closed" }).append(copy);
  document.body.append(host);
  try {
    const nodes = copy.querySelectorAll(paintTargets);
    shapes.forEach((el, i) => {
      const css = getComputedStyle(nodes[i]);
      result.set(el, { fill: css.fill, stroke: css.stroke });
    });
  } finally {
    host.remove();
  }
  return result;
}

// Do not turn a transparent hit target into a painted region or flatten
// a paint server. Keep any alpha component carried by a literal color.
export function overridePaint(
  el: Element,
  attr: Attribute,
  hex: string,
  css?: Pair,
) {
  const old = css?.[attr] || declaredPaint(el, attr);
  if (/^(none$|transparent$|url\()/i.test(old)) return;
  const alpha =
    old.match(/^#[\da-f]{6}([\da-f]{2})$/i)?.[1] ??
    old.match(/^#[\da-f]{3}([\da-f])$/i)?.[1]?.repeat(2);
  const rgba = old.match(/^(?:rgb|hsl)a?\([^)]*[,/]\s*([\d.]+%?)\)$/i);
  let value = hex;
  if (alpha) value += alpha;
  else if (rgba && (old.includes("/") || old.split(",").length === 4)) {
    const a = parseFloat(rgba[1]) / (rgba[1].endsWith("%") ? 100 : 1);
    value += Math.round(Math.min(1, a) * 255)
      .toString(16)
      .padStart(2, "0");
  }
  const style = (el as SVGElement).style;
  if (css || style.getPropertyValue(attr))
    style.setProperty(
      attr,
      value,
      css ? "important" : style.getPropertyPriority(attr),
    );
  el.setAttribute(attr, value);
}
