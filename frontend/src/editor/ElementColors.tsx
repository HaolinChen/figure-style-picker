import type { Style } from "./engine";
import type { T } from "./files";
import { declaredPaint, paintTargets } from "./paints";
import "./elementColors.css";

type Channel = "fill" | "stroke" | "ink";
type Paint = {
  kind: "solid" | "mixed" | "none" | "transparent" | "complex";
  hex?: string;
  opacity?: number;
};
export type ElementPaints = Partial<Record<Channel, Paint>>;

// Only choose a starting color on insertion. Keep explicit colors on replacement.
export function initialIconColor(fill: Paint | undefined, ink: string) {
  if (fill?.kind !== "solid" || !fill.hex || (fill.opacity ?? 1) < 0.5)
    return ink;
  const luminance = (hex: string) => {
    const [r, g, b] = [1, 3, 5].map((i) => {
      const channel = parseInt(hex.slice(i, i + 2), 16) / 255;
      return channel <= 0.04045
        ? channel / 12.92
        : ((channel + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const bg = luminance(fill.hex),
    fg = luminance(ink);
  if ((Math.max(bg, fg) + 0.05) / (Math.min(bg, fg) + 0.05) >= 3) return ink;
  return bg < 0.18 ? "#ffffff" : "#142d3a";
}

// Computed SVG paints in Chromium use sRGB rgb()/rgba(). Direct attributes
// also occur when inspecting an SVG in a detached document.
function swatch(raw: string, opacity: number): Paint {
  const color = raw.toLowerCase().trim();
  if (color === "none") return { kind: "none" };
  if (opacity === 0 || color === "transparent") return { kind: "transparent" };
  const solid = (hex: string, alpha = 1): Paint => {
    const value = alpha * opacity;
    if (!value) return { kind: "transparent" };
    return { kind: "solid", hex, opacity: value < 1 ? value : undefined };
  };
  if (/^#[\da-f]{6}$/.test(color)) return solid(color);
  if (/^#[\da-f]{3}$/.test(color))
    return solid("#" + [...color.slice(1)].map((c) => c + c).join(""));
  const rgb = color.match(
    /^rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([\d.]+))?\)$/,
  );
  if (!rgb) return { kind: "complex" };
  return solid(
    "#" +
      rgb
        .slice(1, 4)
        .map((n) => Number(n).toString(16).padStart(2, "0"))
        .join(""),
    Number(rgb[4] || 1),
  );
}

export function readPaints(group: Element): ElementPaints | null {
  const paints: ElementPaints = {};
  const add = (key: Channel, paint: Paint) => {
    const old = paints[key];
    if (!old) paints[key] = paint;
    else if (
      old.kind !== paint.kind ||
      old.hex !== paint.hex ||
      old.opacity !== paint.opacity
    )
      paints[key] = { kind: "mixed", hex: old.hex ?? paint.hex };
  };
  for (const el of group.querySelectorAll(paintTargets)) {
    if (
      el.closest("[data-pick]") !== group ||
      el.closest(
        '[data-drag],[data-readonly="true"],defs,marker,mask,clipPath,symbol,pattern',
      )
    )
      continue;
    const css = getComputedStyle(el);
    if (css.display === "none" || css.visibility === "hidden") continue;
    const text = el.matches("text,tspan");
    if (
      text &&
      !Array.from(el.childNodes).some(
        (n) =>
          (n.nodeType === Node.TEXT_NODE || n.nodeName === "textPath") &&
          n.textContent?.trim(),
      )
    )
      continue;
    let opacity = Number(css.opacity || 1);
    for (let parent = el.parentElement; parent; parent = parent.parentElement) {
      const style = getComputedStyle(parent);
      if (style.display === "none") {
        opacity = -1;
        break;
      }
      opacity *= Number(style.opacity || 1);
    }
    if (opacity < 0) continue;
    const fill = css.fill || declaredPaint(el, "fill");
    const stroke = css.stroke || declaredPaint(el, "stroke");
    const line =
      el.matches("line") || (el.matches("polyline,path") && fill === "none");
    if (!line)
      add(
        text ? "ink" : "fill",
        swatch(fill, opacity * Number(css.fillOpacity || 1)),
      );
    if (line || stroke !== "none")
      add("stroke", swatch(stroke, opacity * Number(css.strokeOpacity || 1)));
  }
  return Object.keys(paints).length ? paints : null;
}

type Props = {
  paints: ElementPaints | null;
  t: T;
  update: (s: Style) => void;
};

export function ElementColors({ paints, t, update }: Props) {
  if (!paints) return null;
  const labels = {
    fill: t("Fill", "填充"),
    stroke: t("Stroke", "边框"),
    ink: t("Text", "文字"),
  };
  const states = {
    solid: "",
    mixed: t("Mixed", "混合颜色"),
    none: t("None", "无"),
    transparent: t("Transparent", "透明"),
    complex: t("Complex", "复杂"),
  };
  return (
    <div className="positions element-colors">
      {(["fill", "stroke", "ink"] as const).map((key) => {
        const paint = paints[key];
        if (!paint) return null;
        const state = paint.opacity
          ? Math.round(paint.opacity * 100) + "%"
          : states[paint.kind];
        const title = [labels[key], paint.kind === "solid" && paint.hex, state]
          .filter(Boolean)
          .join(" ");
        return (
          <label key={key} title={title}>
            <span
              className="paint-chip"
              data-state={paint.kind}
              data-translucent={!!paint.opacity}
            >
              {paint.hex ? (
                <input
                  type="color"
                  data-paint={key}
                  aria-label={labels[key]}
                  style={{ opacity: paint.opacity }}
                  value={paint.hex}
                  onChange={(e) => update({ [key]: e.target.value })}
                />
              ) : (
                <span data-paint={key} role="img" aria-label={title} />
              )}
            </span>
            {labels[key]}
            {state && <small>{state}</small>}
          </label>
        );
      })}
    </div>
  );
}
