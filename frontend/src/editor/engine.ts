// The workbench, the static gallery and the CLI run this same transformation.
import { overridePaint, paintTargets, stylesheetPaints } from "./paints";

export type Icon = {
  id: string;
  svg: string;
  x: number;
  y: number;
  size: number;
  // PowerPoint can stretch an inserted picture independently on each axis.
  width?: number;
  height?: number;
  color: string;
};
export type Style = {
  preset?: string;
  colors?: string[];
  width?: number;
  corner?: number;
  dash?: string;
  arrow?: string;
  font?: string;
  scale?: number;
  fill?: string;
  stroke?: string;
  ink?: string;
  icon?: Icon;
};
export type Sheet = {
  global?: Style;
  figures?: Record<string, Style>;
  nodes?: Record<string, Record<string, Style>>;
  userIcons?: import("../data").Item[];
  favorites?: string[];
  references?: string[];
  custom?: Record<string, Style>;
};
export type Figure = {
  id: string;
  slideId?: number;
  title: string;
  svg: string;
  order: number;
  sha256?: string;
  originalIcons?: Record<string, Icon>;
};
export type Project = {
  version: number;
  title: string;
  figures: Figure[];
  state: Sheet;
  warnings: string[];
};
export const themes: Record<string, Style> = {
  original: {},
  "engineering-blue": {
    colors: [
      "#122A4D",
      "#375881",
      "#9DBAD8",
      "#F0F6FE",
      "#195DC5",
      "#124789",
      "#D8EBFF",
      "#F0F6FE",
    ],
    corner: 0,
    width: 1,
    arrow: "solid",
  },
  monochrome: {
    colors: [
      "#121212",
      "#232323",
      "#878787",
      "#FFFFFF",
      "#191919",
      "#141414",
      "#E9E9E9",
      "#F4F4F4",
    ],
    corner: 0,
    width: 0.82,
    arrow: "open",
  },
  terracotta: {
    colors: [
      "#492E29",
      "#785D50",
      "#D2B295",
      "#FEF6E8",
      "#B74F26",
      "#903312",
      "#FFE0BD",
      "#FFF8EF",
    ],
    corner: 12,
    width: 1,
    arrow: "hollow",
  },
  indigo: {
    colors: [
      "#2E2342",
      "#574772",
      "#C4B3DE",
      "#F6F2FC",
      "#6E42B1",
      "#513092",
      "#E7DCFE",
      "#F9F6FD",
    ],
    corner: -1,
    width: 1,
    arrow: "open",
  },
  "ocean-amber": {
    colors: [
      "#102F44",
      "#214E69",
      "#9AB7C4",
      "#EAF5FA",
      "#BC5900",
      "#103B54",
      "#FFE3AA",
      "#FFF8E9",
    ],
    corner: 4,
    width: 1.25,
    arrow: "solid",
  },
};
export const base = [
  "#142D3A",
  "#486272",
  "#ADC1CA",
  "#F5F8FA",
  "#007B78",
  "#005E60",
  "#D6F1ED",
  "#F1F8F7",
];
export const names = Object.keys(themes);
const ns = "http://www.w3.org/2000/svg";
const paint = /^#[a-f0-9]{6}$/i;
const palette = (s: Style) => ({ ...themes[s.preset || ""], ...s });
export function effective(state: Sheet, id: string, key?: string) {
  return {
    ...palette(state.global || {}),
    ...palette(state.figures?.[id] || {}),
    ...palette(state.nodes?.[id]?.[key || ""] || {}),
  };
}
export function mix(hex: string, bg: string, part: number) {
  return (
    "#" +
    [1, 3, 5]
      .map((i) =>
        Math.round(
          parseInt(hex.slice(i, i + 2), 16) * part +
            parseInt(bg.slice(i, i + 2), 16) * (1 - part),
        )
          .toString(16)
          .padStart(2, "0"),
      )
      .join("")
  );
}
export function mapRoles(r: Record<string, string>) {
  const w = "#ffffff";
  return [
    r.text,
    r.stroke,
    mix(r.stroke, w, 0.42),
    mix(r.lane || r.module, w, 0.45),
    mix(r["arrow-accent"], r.text, 0.82),
    mix(r.accent, r.text, 0.51),
    mix(r.module, w, 0.9),
    mix(r.accent, w, 0.075),
  ];
}
export function parse(svg: string) {
  const doc = new DOMParser().parseFromString(svg, "image/svg+xml");
  if (
    doc.documentElement.localName !== "svg" ||
    doc.querySelector("parsererror")
  )
    throw new Error("Invalid SVG");
  for (const n of doc.querySelectorAll("*")) {
    if (
      n.namespaceURI !== ns ||
      /^(script|foreignObject|animate.*|set|discard|a|iframe|audio|video|handler)$/i.test(
        n.localName,
      )
    )
      throw new Error("Unsupported element");
    for (const a of n.attributes) {
      if (
        /^on/i.test(a.name) ||
        (a.localName === "href" &&
          !a.value.startsWith("#") &&
          !/^data:image\/(png|jpeg|webp|gif);base64,/i.test(a.value))
      )
        throw new Error("Unsupported reference");
    }
  }
  return doc;
}
function role(value: string, attr: string, tag: string) {
  const n = base.indexOf(value.toUpperCase());
  if (n >= 0) return n;
  if (!paint.test(value) || value.toLowerCase() === "#ffffff") return -1;
  if (tag === "text" || tag === "tspan") return 0;
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(value.slice(i, i + 2), 16));
  const light = (r + g + b) / 3;
  if (Math.max(r, g, b) - Math.min(r, g, b) < 25)
    return light < 140 ? 1 : light < 210 ? 2 : 3;
  return attr === "stroke" ? 4 : light < 115 ? 5 : light < 178 ? 4 : 6;
}
function set(el: Element, k: string, v: string | number) {
  el.setAttribute(k, String(v));
}
function tag(el: Element, name: string, props: Record<string, string>) {
  const p = el.ownerDocument.createElementNS(ns, name);
  for (const a of el.attributes)
    if (
      !["x", "y", "width", "height", "rx", "ry", "points", "d"].includes(a.name)
    )
      set(p, a.name, a.value);
  for (const [k, v] of Object.entries(props)) set(p, k, v);
  el.replaceWith(p);
  return p;
}
function decorate(
  el: Element,
  s: Style,
  css?: Record<"fill" | "stroke", string>,
) {
  const kind = el.localName;
  const text = kind === "text" || kind === "tspan";
  const line = el.matches("line,polyline,path") && !el.closest("marker");
  for (const attr of ["fill", "stroke"] as const) {
    const alt =
      attr === "stroke"
        ? s.stroke
        : text
          ? s.ink
          : kind !== "line"
            ? s.fill
            : undefined;
    if (
      alt &&
      paint.test(alt) &&
      !el.closest("defs,marker,mask,clipPath,symbol,pattern")
    ) {
      overridePaint(el, attr, alt, css);
      continue;
    }
    const old = el.getAttribute(attr);
    if (!old || old === "none") continue;
    const color = s.colors?.[role(old, attr, kind)];
    if (color && paint.test(color)) set(el, attr, color);
  }
  if (kind === "text") {
    if (s.font) set(el, "font-family", s.font);
    if (s.scale)
      set(
        el,
        "font-size",
        Number(
          (
            parseFloat(
              el.getAttribute("font-size") ||
                el.parentElement
                  ?.closest("[font-size]")
                  ?.getAttribute("font-size") ||
                "12",
            ) * s.scale
          ).toFixed(3),
        ),
      );
  }
  if (
    el.hasAttribute("stroke-width") &&
    el.getAttribute("stroke") !== "none" &&
    s.width
  )
    set(
      el,
      "stroke-width",
      +(parseFloat(el.getAttribute("stroke-width")!) * s.width).toFixed(3),
    );
  if (line && el.getAttribute("stroke") !== "none" && s.dash)
    set(el, "stroke-dasharray", s.dash);
  if (
    kind === "rect" &&
    s.corner != null &&
    (el.getAttribute("stroke") !== "none" ||
      (el.hasAttribute("data-pptx-id") && el.getAttribute("fill") !== "none"))
  ) {
    const [x, y, w, h] = ["x", "y", "width", "height"].map((k) =>
      Number(el.getAttribute(k)),
    );
    if (w > 12 && h > 10) {
      if (s.corner < 0) {
        const d = Math.min(w / 5, h / 5, 7);
        tag(el, "path", {
          d:
            "M" +
            [x + d, y] +
            "h" +
            (w - 2 * d) +
            "l" +
            [d, d] +
            "v" +
            (h - 2 * d) +
            "l" +
            [-d, d] +
            "h-" +
            (w - 2 * d) +
            "l" +
            [-d, -d] +
            "v-" +
            (h - 2 * d) +
            "Z",
        });
      } else {
        set(el, "rx", Math.min(s.corner, w / 2, h / 2));
        el.removeAttribute("ry");
      }
    }
  }
}
function arrow(marker: Element, style: Style) {
  const path = marker.querySelector("polygon,path,polyline");
  if (!path || !style.arrow) return;
  const fill = path.getAttribute("fill");
  const color =
    style.stroke ||
    (fill && fill !== "none" ? fill : path.getAttribute("stroke") || "#344957");
  const [, , w, h] = (marker.getAttribute("viewBox") || "")
    .split(/[\s,]+/)
    .map(Number);
  const x = w || Number(marker.getAttribute("markerWidth")) || 6,
    y = h || Number(marker.getAttribute("markerHeight")) || 6;
  const rev = Number(marker.getAttribute("refX")) === 0;
  const first = rev ? x : 0;
  tag(path, "path", {
    d:
      "M" +
      first +
      " 0L" +
      (x - first) +
      " " +
      y / 2 +
      "L" +
      first +
      " " +
      y +
      (style.arrow === "open" ? "" : "Z"),
    fill:
      style.arrow === "solid"
        ? color
        : style.arrow === "open"
          ? "none"
          : "#ffffff",
    stroke: color,
    "stroke-width": style.arrow === "solid" ? "0" : "1",
  });
}
// The icon box uses its parent group's local SVG units, including when nested.
function insert(g: Element, icon: Icon, interactive: boolean, native: boolean) {
  const d = parse(icon.svg).documentElement;
  const dimension = (name: string) => {
    const raw = d.getAttribute(name)?.trim() || "";
    const value = parseFloat(raw);
    return !raw.endsWith("%") && Number.isFinite(value) && value > 0
      ? value
      : 24;
  };
  const [x, y, w, h] = d.hasAttribute("viewBox")
    ? d
        .getAttribute("viewBox")!
        .trim()
        .split(/[\s,]+/)
        .map(Number)
    : [0, 0, dimension("width"), dimension("height")];
  const width = icon.width ?? icon.size,
    height = icon.height ?? icon.size;
  if (
    ![x, y, w, h, width, height, icon.x, icon.y].every(Number.isFinite) ||
    Math.min(w, h, width, height) <= 0
  )
    return;
  const box = g.ownerDocument.createElementNS(ns, "g");
  if (interactive) set(box, "data-drag", "icon");
  set(box, "transform", "translate(" + [icon.x, icon.y] + ")");
  const color = paint.test(icon.color) ? icon.color : "#142d3a";
  const side = Math.max(w, h);
  const left = (side - w) / 2 - x,
    top = (side - h) / 2 - y;
  // Isolate uploaded artwork's styles and IDs from native slide shapes.
  if (native && d.querySelector("style,defs,[id],use")) {
    set(
      d,
      "viewBox",
      [x - (side - w) / 2, y - (side - h) / 2, side, side].join(" "),
    );
    set(d, "width", side);
    set(d, "height", side);
    const src = new XMLSerializer()
      .serializeToString(d)
      .replace(/currentColor/gi, color);
    const img = g.ownerDocument.createElementNS(ns, "image");
    set(
      img,
      "href",
      "data:image/svg+xml;charset=utf-8," + encodeURIComponent(src),
    );
    set(img, "width", width);
    set(img, "height", height);
    set(img, "preserveAspectRatio", "none");
    box.appendChild(img);
  } else {
    const art = g.ownerDocument.createElementNS(ns, "g");
    set(
      art,
      "transform",
      "scale(" +
        (width === height ? width / side : [width / side, height / side]) +
        ") translate(" +
        [left, top] +
        ")",
    );
    for (const attr of [
      "fill",
      "stroke",
      "stroke-width",
      "stroke-linecap",
      "stroke-linejoin",
      "opacity",
      "fill-rule",
      "fill-opacity",
      "stroke-opacity",
      "style",
    ]) {
      if (d.hasAttribute(attr))
        set(art, attr, d.getAttribute(attr)!.replace(/currentColor/gi, color));
    }
    for (const node of [...d.children]) {
      if (!["desc", "title", "style"].includes(node.localName))
        art.appendChild(g.ownerDocument.importNode(node, true));
    }
    for (const n of art.querySelectorAll("*")) {
      for (const a of ["fill", "stroke", "style", "stop-color"]) {
        const v = n.getAttribute(a);
        if (v && /currentColor/i.test(v))
          set(n, a, v.replace(/currentColor/gi, color));
      }
      for (const a of [
        "data-drag",
        "data-pick",
        "data-selected",
        "data-shape-id",
        "data-pptx-id",
        "data-readonly",
      ])
        n.removeAttribute(a);
    }
    box.appendChild(art);
  }
  if (interactive) {
    const target = g.ownerDocument.createElementNS(ns, "rect");
    for (const [k, v] of Object.entries({
      width,
      height,
      fill: "transparent",
    }))
      set(target, k, v);
    box.appendChild(target);
  }
  g.appendChild(box);
}
export function render(
  svg: string,
  state: Sheet,
  id: string,
  interactive = false,
) {
  const doc = parse(svg),
    root = doc.documentElement;
  if (interactive && !root.hasAttribute("viewBox")) {
    root.setAttribute(
      "viewBox",
      "0 0 " +
        (parseFloat(root.getAttribute("width") || "") || 300) +
        " " +
        (parseFloat(root.getAttribute("height") || "") || 150),
    );
  }
  const groups = new Map<Element, string>();
  let seq = 0;
  for (const el of root.querySelectorAll(
    "g, rect, circle, ellipse, path, line, polyline, polygon, text",
  )) {
    if (el.closest('defs,marker,mask,clipPath,symbol,[data-readonly="true"]'))
      continue;
    if (
      el.localName === "g" &&
      (!el.parentElement?.closest("g") || /^[necals]:/.test(el.id))
    ) {
      groups.set(el, el.id || "group-" + ++seq);
    } else if (el.parentElement === root && el.localName !== "g") {
      const g = doc.createElementNS(ns, "g");
      el.replaceWith(g);
      g.appendChild(el);
      groups.set(g, el.id || "item-" + ++seq);
    }
  }
  const native = !!root.querySelector("[data-shape-id]");
  const styleFor = (key?: string) => {
    const style = effective(state, id, key);
    if (native) {
      if ((style.corner ?? 0) < 0) delete style.corner;
      if (style.arrow === "hollow") style.arrow = "open";
    }
    return style;
  };
  const general = styleFor();
  const entries = [...groups].map(([el, key]) => ({
    el,
    key,
    s: styleFor(key),
  }));
  for (const { el, key } of entries) if (interactive) set(el, "data-pick", key);
  const shapes = Array.from(root.querySelectorAll(paintTargets));
  const css =
    !native && entries.some(({ s }) => s.fill || s.stroke || s.ink)
      ? stylesheetPaints(root, shapes)
      : undefined;
  for (const el of shapes) {
    if (
      el.closest('[data-readonly="true"]') ||
      (native && el.closest("defs,marker,clipPath,mask"))
    )
      continue;
    let parent = el.parentElement;
    while (parent && !groups.has(parent)) parent = parent.parentElement;
    decorate(el, parent ? styleFor(groups.get(parent)) : general, css?.get(el));
  }
  if (!native)
    for (const m of root.querySelectorAll("marker")) arrow(m, general);
  for (const { el, key, s } of entries) {
    const local = state.nodes?.[id]?.[key];
    if (
      native ||
      local?.stroke ||
      local?.arrow ||
      local?.preset ||
      local?.colors
    ) {
      for (const e of el.querySelectorAll("[marker-end],[marker-start]")) {
        if (e.closest('[data-readonly="true"]')) continue;
        for (const a of ["marker-end", "marker-start"]) {
          const match = e.getAttribute(a)?.match(/^url\(#(.+)\)$/);
          const src = match && doc.getElementById(match[1]);
          if (!src || (native && !s.arrow && !s.stroke && !s.colors)) continue;
          const clone = src.cloneNode(true) as Element;
          clone.id = "fsp-arrow-" + ++seq;
          const stroke = s.stroke || e.getAttribute("stroke");
          if (s.arrow) arrow(clone, { ...s, stroke: stroke || undefined });
          else if (stroke && paint.test(stroke)) {
            for (const p of clone.querySelectorAll(
              "path,polygon,polyline,ellipse",
            )) {
              for (const a of ["fill", "stroke"])
                if (p.hasAttribute(a) && p.getAttribute(a) !== "none")
                  set(p, a, stroke);
            }
          }
          src.after(clone);
          set(e, a, "url(#" + clone.id + ")");
        }
      }
    }
    if (local?.icon && (!native || key.startsWith("n:")))
      insert(el, local.icon, interactive, native);
  }
  return new XMLSerializer().serializeToString(root);
}
