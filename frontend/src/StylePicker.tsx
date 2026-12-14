import { useLayoutEffect, useRef, useState } from "react";
import { Check, Image, ArrowDownUp } from "lucide-react";
import { Swatches, type T } from "./Library";
import { presetZH, presets, type Library } from "./data";
import { base, mapRoles, names, themes, type Style } from "./editor/engine";
import { fileStyle } from "./editor/files";
import "./style-picker.css";

type Props = {
  t: T;
  style: Style;
  saved: Record<string, Style>;
  lib: Library;
  pptx: boolean;
  usePreset: (key: string) => void;
  update: (style: Style, replace?: boolean) => void;
};

type Choice = {
  id: string;
  name: string;
  title?: string;
  colors?: string[];
  matches: boolean;
  apply: () => void;
};

// Keep translated names short enough for the two-column inspector. The
// full upstream title is still available on hover and in the palette library.
const paletteZH: Record<string, string> = {
  "blue-orange": "蓝色模块与橙色强调",
  "green-red": "绿色模块与红色强调",
  "high-contrast": "高对比原色",
  "cream-pastel": "奶油柔彩",
  "grey-scaffold": "灰框与柔彩",
  greyscale: "灰度",
  "blue-mono": "单色蓝",
  "warm-bands": "暖色分区",
  "multi-hue-categorical": "多色分类",
  "amber-highlight": "琥珀色强调",
  "cool-grey-cyan": "冷灰与青色",
  "blue-outline": "蓝色模块与轮廓框",
  "ink-outline": "墨色轮廓与单色强调",
  "pastel-outline": "柔彩模块与轮廓框",
  "pastel-regions": "柔彩分区",
  "green-outline": "绿色模块与轮廓框",
  "blue-ground": "浅蓝底与暖色模块",
  "greyscale-outline": "灰度轮廓",
  "cream-ground": "奶油底与蓝色模块",
  "categorical-outline": "分类色与轮廓框",
  "green-ground": "浅绿底与蓝色模块",
  charon: "墨线与灰色标题",
  "office-pastel": "Office 柔彩",
  "tinted-regions": "浅色分区与白色模块",
  "role-colours": "按角色分色",
  "verdict-contrast": "灰蓝对照与红绿标记",
  "frozen-trainable": "训练蓝与冻结灰",
};

function signature(s: Style, pptx: boolean) {
  const projected = fileStyle({ ...themes[s.preset || ""], ...s }, pptx);
  return JSON.stringify(projected, Object.keys(projected).sort());
}

function swatches(s: Style) {
  const colors = s.colors || themes[s.preset || ""]?.colors;
  if (!colors && !s.fill && !s.stroke && !s.ink) return;
  const c = colors || base;
  return [s.ink || c[5], c[4], s.fill || c[6], s.stroke || c[3]];
}

export function StylePicker({
  t,
  style,
  saved,
  lib,
  pptx,
  usePreset,
  update,
}: Props) {
  const list = useRef<HTMLDivElement>(null);
  const [picked, setPicked] = useState<string>();
  const current = signature(style, pptx);
  const builtin: Choice[] = names.map((id, i) => ({
    id,
    name:
      id === "original" ? t("Original", "原图") : t(presets[i], presetZH[i]),
    colors: swatches(themes[id]),
    matches:
      current === signature({ preset: id }, pptx) ||
      (id === "original" &&
        (current === "{}" ||
          current ===
            signature(
              { preset: id, colors: base, corner: 4, width: 1, arrow: "solid" },
              pptx,
            ))),
    apply: () => usePreset(id),
  }));
  const personal: Choice[] = Object.entries(saved).map(([name, value]) => ({
    id: name,
    name,
    colors: swatches(value),
    matches: current === signature(value, pptx),
    apply: () => update(value, true),
  }));
  const palettes: Choice[] = [];
  if (lib.connected) {
    for (const { id, name, roles } of lib.palettes) {
      // An incomplete external palette must not prevent the editor from opening.
      if (
        ![
          roles.text,
          roles.stroke,
          roles.module,
          roles.accent,
          roles["arrow-accent"],
          roles.lane || roles.module,
        ].every((color) => /^#[a-f0-9]{6}$/i.test(color))
      )
        continue;
      const colors = mapRoles(roles);
      palettes.push({
        id,
        name: t(name || id, paletteZH[id] || name || id),
        title: name || id,
        colors: swatches({ colors }),
        matches:
          style.colors?.join().toLowerCase() === colors.join().toLowerCase(),
        apply: () => update({ colors }),
      });
    }
  }
  const groups = [
    { key: "theme", title: t("Built-in", "内置"), items: builtin },
    { key: "saved", title: t("My styles", "我的样式"), items: personal },
    {
      key: "palette",
      title: t("FigGenie · Colors only", "FigGenie · 仅配色"),
      items: palettes,
    },
  ].filter((group) => group.items.length);
  // Personal styles may be identical to a built-in. Keep the clicked card checked.
  const matches = groups.flatMap(({ key, items }) =>
    items.filter((item) => item.matches).map((item) => key + ":" + item.id),
  );
  const active = picked && matches.includes(picked) ? picked : matches[0];

  useLayoutEffect(() => {
    // Scroll just the list, without moving the properties panel or the canvas.
    const box = list.current;
    const button = box?.querySelector<HTMLButtonElement>(
      '[aria-pressed="true"]',
    );
    if (!box || !button) return;
    const heading = button
      .closest('[role="group"]')
      ?.querySelector<HTMLElement>(".style-source");
    const top = button.offsetTop - (heading?.offsetHeight || 0) - 3;
    const bottom = button.offsetTop + button.offsetHeight + 3;
    if (top < box.scrollTop) box.scrollTop = top;
    else if (bottom > box.scrollTop + box.clientHeight)
      box.scrollTop = bottom - box.clientHeight;
  }, [active]);

  const title = t("Style presets", "整套样式");
  return (
    <div className="style-picker">
      <div className="style-heading">
        <h3>{title}</h3>
        <div className="style-count">
          {groups.length > 1 && (
            <span>
              <ArrowDownUp aria-hidden />
              {t("Scroll to browse", "滚动浏览")}
            </span>
          )}
          <small>{builtin.length + personal.length + palettes.length}</small>
        </div>
      </div>
      <div ref={list} className="style-scroll" role="region" aria-label={title}>
        {groups.map(({ key, title, items }) => (
          <div key={key} role="group" aria-label={title}>
            <div className="style-source">
              {title} · {items.length}
            </div>
            <div className="themes">
              {items.map((item) => {
                const code = key + ":" + item.id;
                const checked = active === code;
                return (
                  <button
                    key={item.id}
                    data-theme={key === "theme" ? item.id : undefined}
                    data-saved={key === "saved" ? item.id : undefined}
                    data-palette={key === "palette" ? item.id : undefined}
                    title={item.title || item.name}
                    aria-pressed={checked}
                    className={checked ? "active" : ""}
                    onClick={() => {
                      setPicked(code);
                      item.apply();
                    }}
                  >
                    {item.colors ? (
                      <Swatches colors={item.colors} />
                    ) : (
                      <span className="source-swatch">
                        <Image aria-hidden />
                      </span>
                    )}
                    <span>
                      <span className="style-name">{item.name}</span>
                      {checked && <Check aria-hidden />}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
