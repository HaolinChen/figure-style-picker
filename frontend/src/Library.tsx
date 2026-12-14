import { useState, useEffect, useMemo, useRef } from "react";
import {
  Heart,
  Plus,
  Search,
  ChevronLeft,
  ChevronRight,
  ImagePlus,
  Star,
} from "lucide-react";
import {
  api,
  builtins,
  demo,
  uri,
  upstream,
  type Library,
  type Item,
} from "./data";
import { mapRoles, type Sheet } from "./editor/engine";
import {
  categoryName,
  iconItems,
  isInsertable,
  itemName,
  matchesItem,
  sourceName,
} from "./iconCatalog";
export type T = (a: string, b: string) => string;
const cache = new Map<string, string>();
const pending = new Map<string, Promise<string>>();
export async function fetchSVG(item: Item) {
  if (item.svg) return item.svg;
  const cached = cache.get(item.id);
  if (cached) return cached;
  if (!pending.has(item.id)) {
    pending.set(
      item.id,
      api("symbol", { id: item.id })
        .then(({ svg }) => {
          cache.set(item.id, svg);
          return svg;
        })
        .finally(() => pending.delete(item.id)),
    );
  }
  return pending.get(item.id)!;
}
export function Thumb({ item }: { item: Item }) {
  const placeholder = useRef<HTMLSpanElement>(null);
  const [s, set] = useState(item.svg || cache.get(item.id));
  useEffect(() => {
    if (!placeholder.current || s !== undefined) return;
    let alive = true;
    const load = () =>
      fetchSVG(item)
        .then((x) => alive && set(x))
        .catch(() => alive && set(""));
    let observer: IntersectionObserver | undefined;
    if (typeof IntersectionObserver === "undefined") load();
    else {
      observer = new IntersectionObserver(([entry]) => {
        if (!entry.isIntersecting || !alive) return;
        observer?.disconnect();
        load();
      });
      observer.observe(placeholder.current);
    }
    return () => {
      alive = false;
      observer?.disconnect();
    };
  }, [item, s]);
  return s ? (
    <img alt="" src={uri(s)} loading="lazy" />
  ) : (
    <span ref={placeholder} className="symbol-placeholder">
      {s === "" ? "—" : "…"}
    </span>
  );
}
type LProps = {
  lib: Library;
  sheet: Sheet;
  set: (data: Sheet) => void;
  selected: string;
  pptx?: boolean;
  insert: (item: Item) => void;
  t: T;
  busy: (p: () => Promise<void>) => void;
};
export function Elements({
  lib,
  sheet,
  set,
  insert,
  selected,
  pptx = false,
  t,
  busy,
}: LProps) {
  const [filter, filt] = useState(""),
    [src, source] = useState(selected ? "icons" : ""),
    [cat, category] = useState(""),
    [p, page] = useState(0);
  const [focus, look] = useState<Item>();
  const [user, upload] = useState<Item[]>(sheet.userIcons || []);
  const all = useMemo(
    () => [...user, ...builtins, ...lib.symbols],
    [user, lib],
  );
  const icons = useMemo(() => iconItems(lib, user), [lib, user]);
  const pool = src === "icons" ? icons : all;
  const fav = sheet.favorites || [],
    refs = sheet.references || [];
  const flip = (a: string[], id: string) =>
    a.includes(id) ? a.filter((x) => x !== id) : [...a, id];
  const result = pool.filter(
    (i) =>
      (!src ||
        src === "icons" ||
        src === i.provenance ||
        (src === "fav" && fav.includes(i.id)) ||
        (src === "refs" && refs.includes(i.id))) &&
      (!cat || i.category === cat) &&
      matchesItem(i, filter),
  );
  const size = 24,
    last = Math.max(0, Math.ceil(result.length / size) - 1),
    index = Math.min(last, p);
  return (
    <>
      <div className="tools">
        <label className="search">
          <Search size={16} />
          <input
            value={filter}
            placeholder={t("Search name or tag", "搜索图元名称或标签")}
            onChange={(e) => {
              filt(e.target.value);
              page(0);
            }}
          />
        </label>
        <select
          aria-label={t("Source", "来源")}
          value={src}
          onChange={(e) => {
            source(e.target.value);
            category("");
            page(0);
          }}
        >
          <option value="icons">
            {t("Insertable icons", "可插入图标")} ({icons.length})
          </option>
          <option value="">{t("All sources", "全部来源")}</option>
          <option value="fav">{t("Favorites", "我的收藏")}</option>
          <option value="refs">{t("References", "参考清单")}</option>
          {[...new Set(all.map((i) => i.provenance))].map((a) => (
            <option value={a} key={a}>
              {sourceName(a, t)}
            </option>
          ))}
        </select>
        <select
          aria-label={t("Category", "分类")}
          value={cat}
          onChange={(e) => {
            category(e.target.value);
            page(0);
          }}
        >
          <option value="">{t("All categories", "全部分类")}</option>
          {[...new Set(pool.map((i) => i.category))].sort().map((c) => (
            <option value={c} key={c}>
              {categoryName(c, t)}
            </option>
          ))}
        </select>
        {!demo && (
          <label className="button">
            <ImagePlus />
            {t("Own SVG", "自有 SVG")}
            <input
              hidden
              type="file"
              accept=".svg"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (!file) return;
                e.target.value = "";
                busy(async () => {
                  const { svg } = await api("icon", { svg: await file.text() });
                  const item = {
                    id: "user/" + crypto.randomUUID(),
                    name: file.name,
                    svg,
                    category: "custom",
                    kind: "icon",
                    tags: [],
                    provenance: "user",
                  };
                  upload([item, ...user]);
                  set({ ...sheet, userIcons: [item, ...user] });
                  look(item);
                  filt("");
                  source(selected ? "icons" : "");
                  category("");
                  page(0);
                });
              }}
            />
          </label>
        )}
      </div>
      <div className="line">
        <span>
          {result.length.toLocaleString()} {t("elements", "个图元")} ·{" "}
          {selected
            ? t("Target · ", "插入到 ") + selected
            : t(
                "Select a module on the canvas to insert an icon.",
                "在画布点选模块后即可插入图标。",
              )}
        </span>
        <div className="row">
          <button disabled={!index} onClick={() => page(index - 1)}>
            <ChevronLeft />
          </button>
          {index + 1} / {last + 1}
          <button disabled={index >= last} onClick={() => page(index + 1)}>
            <ChevronRight />
          </button>
        </div>
      </div>
      <div className="tiles">
        {result.slice(index * size, index * size + size).map((i) => (
          <div className="tile" key={i.id}>
            <button
              className="tile-content"
              onClick={() => look(i)}
              title={i.id}
            >
              <Thumb item={i} />
              <span>{itemName(i, t)}</span>
              <small>{sourceName(i.provenance, t)}</small>
            </button>
            <button
              className="pin"
              title={t("Favorite", "收藏")}
              onClick={() => set({ ...sheet, favorites: flip(fav, i.id) })}
            >
              <Heart fill={fav.includes(i.id) ? "currentColor" : "none"} />
            </button>
          </div>
        ))}
      </div>
      {focus && (
        <div className="subdialog" onClick={() => look(undefined)}>
          <div className="detail" onClick={(e) => e.stopPropagation()}>
            <Thumb item={focus} />
            <h3>{itemName(focus, t)}</h3>
            <small>{focus.id}</small>
            <p>
              {sourceName(focus.provenance, t)} ·{" "}
              {categoryName(focus.category, t)} · {focus.kind}
            </p>
            <div className="row">
              <button className="outline" onClick={() => look(undefined)}>
                {t("Back", "返回")}
              </button>
              {!isInsertable(focus) &&
              !(
                !pptx &&
                focus.provenance === "original" &&
                focus.kind === "motif"
              ) ? (
                <button
                  className="primary"
                  onClick={() => {
                    set({ ...sheet, references: flip(refs, focus.id) });
                    look(undefined);
                  }}
                >
                  <Star />
                  {refs.includes(focus.id)
                    ? t("Remove reference", "移出参考清单")
                    : t("Save reference", "加入参考清单")}
                </button>
              ) : (
                <button
                  className="primary"
                  disabled={!selected}
                  onClick={() => insert(focus)}
                >
                  <Plus />
                  {selected
                    ? t("Insert", "插入")
                    : t("Select a module first", "请先选择模块")}
                </button>
              )}
            </div>
          </div>
        </div>
      )}
      <p className="hint">
        {t(
          "Corpus items are visual references only.",
          "论文来源的图元仅供参考。",
        )}{" "}
        <a href={upstream} target="_blank" rel="noreferrer">
          FigGenie ↗
        </a>
      </p>
    </>
  );
}
export function Swatches({ colors }: { colors: string[] }) {
  return (
    <span className="swatches">
      {colors.map((c, i) => (
        <span key={i} title={c} style={{ background: c }} />
      ))}
    </span>
  );
}
export function Palettes({
  lib,
  apply,
}: {
  lib: Library;
  apply: (colors: string[]) => void;
}) {
  return (
    <div className="cards">
      {lib.palettes.map((p) => {
        const c = mapRoles(p.roles);
        return (
          <button className="card" key={p.id} onClick={() => apply(c)}>
            <Swatches colors={c} />
            <strong>{p.name || p.id}</strong>
            <small>{p.id}</small>
          </button>
        );
      })}
    </div>
  );
}
