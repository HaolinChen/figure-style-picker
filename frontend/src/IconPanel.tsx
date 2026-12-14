import { useLayoutEffect, useMemo, useRef, useState } from "react";
import { ArrowUpRight, Ban, Scan, Search, Trash2, X } from "lucide-react";
import { Thumb, type T } from "./Library";
import { demo, type Item, type Library } from "./data";
import type { Icon, Sheet } from "./editor/engine";
import { iconItems, itemName, matchesItem } from "./iconCatalog";
import "./icon-panel.css";

type Props = {
  t: T;
  lib: Library;
  sheet: Sheet;
  icon?: Icon;
  insert: (item: Item) => void;
  move: (icon: Icon) => void;
  remove: () => void;
  autoPlace: () => void;
  align: (col: number, row: number) => void;
  outside: boolean;
  collision: boolean;
  maxSize: number;
  browse: () => void;
  connect: () => void;
};

const positions = [
  ["Top left", "左上"],
  ["Top center", "顶部居中"],
  ["Top right", "右上"],
  ["Middle left", "左侧居中"],
  ["Center", "居中"],
  ["Middle right", "右侧居中"],
  ["Bottom left", "左下"],
  ["Bottom center", "底部居中"],
  ["Bottom right", "右下"],
];

export function IconPanel({
  t,
  lib,
  sheet,
  icon,
  insert,
  move,
  remove,
  autoPlace,
  align,
  outside,
  collision,
  maxSize,
  browse,
  connect,
}: Props) {
  const [search, setSearch] = useState("");
  const list = useRef<HTMLDivElement>(null);
  const embeddedLabel = t("Embedded", "内嵌图标");
  const items = useMemo(() => {
    const choices = iconItems(lib, sheet.userIcons);
    // A reopened slide can contain a user SVG or art from an offline library.
    // Retain the active thumbnail without fetching or guessing its source.
    if (icon && !choices.some((i) => i.id === icon.id)) {
      choices.unshift({
        id: icon.id,
        svg: icon.svg,
        name: embeddedLabel,
        category: "custom",
        kind: "icon",
        tags: [],
        provenance: "user",
      });
    }
    return choices;
  }, [lib, sheet.userIcons, icon?.id, icon?.svg, embeddedLabel]);
  const visible = items.filter((item) => matchesItem(item, search));
  const selected = items.find((item) => item.id === icon?.id);
  const recolor =
    icon &&
    /\s(?:fill|stroke)\s*=\s*["']\s*currentcolor\s*["']|\sstyle\s*=\s*["'][^"']*\b(?:fill|stroke)\s*:\s*currentcolor\b/i.test(
      icon.svg,
    );
  const none = t("None", "无图标");
  const title = t("Icons", "图标");
  const searchLabel = t("Search icons", "搜索图标");
  const size = t("Icon size", "图标大小");
  const color = t("Icon color", "图标颜色");

  useLayoutEffect(() => {
    const box = list.current;
    if (!box) return;
    const active = box.querySelector<HTMLButtonElement>(
      '[aria-pressed="true"]',
    );
    if (!active || search) {
      box.scrollTop = 0;
      return;
    }
    const top = active.offsetTop - 3;
    const bottom = active.offsetTop + active.offsetHeight + 3;
    if (top < box.scrollTop) box.scrollTop = top;
    else if (bottom > box.scrollTop + box.clientHeight)
      box.scrollTop = bottom - box.clientHeight;
  }, [icon?.id, search, items]);

  return (
    <div className="group icon-panel">
      <div className="icon-heading">
        <h3>
          {title}{" "}
          <small>
            {search ? visible.length + " / " : ""}
            {items.length}
          </small>
        </h3>
        <button className="link" data-action="insert" onClick={browse}>
          {t("All icons", "全部图标")} <ArrowUpRight />
        </button>
      </div>
      <div className="icon-search">
        <Search aria-hidden />
        <input
          type="search"
          aria-label={searchLabel}
          placeholder={searchLabel}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        {search && (
          <button
            onClick={() => setSearch("")}
            aria-label={t("Clear search", "清空搜索")}
          >
            <X />
          </button>
        )}
      </div>
      <div className="icon-gallery" ref={list} role="group" aria-label={title}>
        <button
          data-icon-id="none"
          aria-pressed={!icon}
          title={none}
          onClick={() => icon && remove()}
        >
          <Ban aria-hidden />
          <span>{none}</span>
        </button>
        {visible.map((item) => {
          const label = itemName(item, t);
          return (
            <button
              key={item.id}
              data-icon-id={item.id}
              aria-pressed={item.id === icon?.id}
              title={label === item.name ? label : label + " · " + item.name}
              aria-label={label}
              onClick={() => insert(item)}
            >
              <Thumb item={item} />
              <span>{label}</span>
            </button>
          );
        })}
        {!visible.length && (
          <small>{t("No matching icons", "未找到匹配的图标")}</small>
        )}
      </div>
      {!lib.connected && !demo && (
        <button className="link icon-connect" onClick={connect}>
          {t("Connect FigGenie", "接入 FigGenie")} <ArrowUpRight />
        </button>
      )}
      {icon && (
        <>
          <div className="icon-heading">
            <strong>
              {selected ? itemName(selected, t) : icon.id.split("/").at(-1)}
            </strong>
            <button data-action="remove-icon" onClick={remove}>
              <Trash2 />
              {t("Remove", "移除")}
            </button>
          </div>
          <div className="icon-size">
            <label>
              {t("Size", "大小")}
              <input
                type="range"
                data-icon-size=""
                aria-label={size}
                min={Math.min(3, icon.size)}
                max={Math.max(maxSize, icon.size)}
                step="0.5"
                value={icon.size}
                onChange={(event) =>
                  move({
                    ...icon,
                    size: +event.target.value,
                    width: undefined,
                    height: undefined,
                  })
                }
              />
              <output>{+icon.size.toFixed(1)}</output>
            </label>
            {recolor ? (
              <input
                type="color"
                data-icon-color=""
                aria-label={color}
                title={color}
                value={icon.color}
                onChange={(event) =>
                  move({ ...icon, color: event.target.value })
                }
              />
            ) : (
              <small
                title={t("This SVG uses fixed colors", "此 SVG 使用固定颜色")}
              >
                {t("Original colors", "保留原色")}
              </small>
            )}
          </div>
          <div className="icon-position">
            <div role="group" aria-label={t("Icon alignment", "图标对齐")}>
              {positions.map(([en, zh], index) => {
                const x = index % 3,
                  y = Math.floor(index / 3);
                return (
                  <button
                    key={index}
                    title={t(en, zh)}
                    aria-label={t(en, zh)}
                    data-align={x + "-" + y}
                    onClick={() => align(x, y)}
                  />
                );
              })}
            </div>
            <div>
              <button
                className="outline"
                data-action="icon-auto"
                onClick={autoPlace}
              >
                <Scan />
                {t("Auto place", "自动布局")}
              </button>
              <small>
                {t(
                  "Drag the icon on the canvas to fine-tune.",
                  "可在画布上拖动图标微调位置。",
                )}
              </small>
            </div>
          </div>
          {(outside || collision) && (
            <p className="warn" role="status">
              {outside && t("Icon outside element.", "图标超出元素范围。")}{" "}
              {collision &&
                t(
                  "Icon overlaps text or another shape.",
                  "图标与文字或其他图形重叠。",
                )}
            </p>
          )}
        </>
      )}
    </div>
  );
}
