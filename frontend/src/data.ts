import type { Project, Style } from "./editor/engine";
import architecture from "../../examples/architecture.svg?raw";
import pipeline from "../../examples/pipeline.svg?raw";
import lifecycle from "../../examples/lifecycle.svg?raw";
import timeline from "../../examples/timeline.svg?raw";

export const demo = import.meta.env.MODE === "demo";
export const repo = "https://github.com/HaolinChen/figure-style-picker";
export const upstream =
  "https://github.com/Sleepy-Avacado/FigGenie-paper-diagram-skill";
export const sample: Project = {
  version: 1,
  title: "Sample workspace",
  warnings: [],
  state: {},
  figures: Object.entries({ architecture, pipeline, lifecycle, timeline }).map(
    ([id, svg], i) => ({
      id,
      svg,
      order: i + 1,
      title: [
        "System architecture",
        "Data pipeline",
        "Task lifecycle",
        "Request timeline",
      ][i],
    }),
  ),
};
export const uri = (s: string) =>
  "data:image/svg+xml;charset=utf-8," + encodeURIComponent(s);
const fileErrorsZH: Record<string, string> = {
  changed:
    "磁盘上的文件已被修改，未覆盖。请用「另存为」保留当前改动，或重新打开文件。",
  missing: "找不到文件。请检查路径，或用「另存为」保留当前改动。",
  locked: "无法写入文件。请关闭占用它的程序后重试，或选择「另存为」。",
  "read-only": "文件为只读，请用「另存为」选择其他文件。",
  backup: "原文件备份失败，未覆盖。请检查备份目录，或选择「另存为」。",
  stale: "当前文件会话已变更，请重新打开文件。",
  invalid: "无法读取最新版本，已保留当前画面。",
  unstable: "文件正在变化，请稍后重试。",
};
export class ApiError extends Error {
  constructor(
    public code: string,
    message: string,
  ) {
    super(message);
  }
}
export async function api(action: string, payload: unknown = {}) {
  if (demo) throw Error("Local mode only");
  const r = await fetch("./api/" + action, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-FSP": "1" },
    body: JSON.stringify(payload),
  });
  if (!r.ok) {
    const error = await r.json().catch(() => ({}));
    throw new ApiError(
      error.code || "unknown",
      (document.documentElement.lang === "zh-CN" && fileErrorsZH[error.code]) ||
        error.detail ||
        r.statusText ||
        "Local service error",
    );
  }
  return r.json();
}
export type Item = {
  id: string;
  name: string;
  kind: string;
  category: string;
  provenance: string;
  tags: string[];
  svg?: string;
};
export type Library = {
  connected: boolean;
  symbols: Item[];
  palettes: { id: string; name: string; roles: Record<string, string> }[];
};
const lines: Record<string, string> = {
  Browser: "M2 4H22V20H2ZM2 9H22M6 6.5h.5M9 6.5h.5M8 15l3 2 5-5",
  Mobile: "M6 2h12v20H6zM10 5h4M11 19h2",
  Inbox: "M3 6h18v13H3ZM3 7l9 7 9-7",
  Database:
    "M4 6C4 1 20 1 20 6V18C20 23 4 23 4 18ZM4 6C4 11 20 11 20 6M4 12C4 17 20 17 20 12",
  Queue: "M2 6h5v12H2ZM10 6h5v12h-5ZM18 6h4v12h-4Z",
  Tasks: "M9 5h12M9 12h12M9 19h12M2 5l1.5 2 3-4M2 12l1.5 2 3-4M2 19l1.5 2 3-4",
  Cloud: "M6 19C0 19 0 9 6 9C8 1 19 3 19 11C24 11 24 19 18 19Z",
  Route: "M3 5h6v5H3ZM15 14h6v5h-6ZM6 10v6h9M9 7h9v7",
  Server: "M3 3h18v7H3ZM3 14h18v7H3ZM6 6.5h1M6 17.5h1M12 6.5h5M12 17.5h5",
  Package: "M2 7l10-5 10 5v10l-10 5-10-5ZM2 7l10 5 10-5M12 12v10M7 4.5l10 5",
  Document: "M5 2h9l5 5v15H5ZM14 2v6h5M9 12h6M9 16h6",
  Clock: "M12 2A10 10 0 1 0 12 22A10 10 0 1 0 12 2M12 6v6l4 3",
};
export const builtins: Item[] = Object.entries(lines).map(([name, d]) => ({
  id: "built-in/" + name,
  name,
  category: "diagram",
  kind: "icon",
  tags: [],
  provenance: "built-in",
  svg:
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="' +
    d +
    '" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"/></svg>',
}));
export function download(style: Style) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(style, null, 2)], { type: "application/json" }),
  );
  a.download = "style.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1500);
}
export function styleOnly(style: Style) {
  const entries = Object.entries(style).filter(
    ([k, v]) =>
      [
        "width",
        "corner",
        "arrow",
        "dash",
        "preset",
        "font",
        "scale",
        "colors",
        "ink",
        "stroke",
        "fill",
      ].includes(k) &&
      (typeof v === "number" ||
        (typeof v === "string" && /^[\w .,#+-]{1,64}$/.test(v)) ||
        (k === "colors" &&
          Array.isArray(v) &&
          v.length === 8 &&
          v.every((x) => /^#[a-f\d]{6}$/i.test(x)))),
  );
  return Object.fromEntries(entries) as Style;
}
export const presets = [
  "Original",
  "Engineering blue",
  "Monochrome",
  "Terracotta",
  "Indigo",
  "Ocean & amber",
];
export const presetZH = [
  "青绿原图",
  "仪表蓝",
  "黑白线稿",
  "暖陶橙",
  "靛紫",
  "海蓝与琥珀",
];
export function remember<T>(key: string, value: T): T {
  try {
    return JSON.parse(localStorage.getItem("fsp." + key) || "null") ?? value;
  } catch {
    return value;
  }
}
export function put(key: string, val: unknown) {
  try {
    localStorage.setItem("fsp." + key, JSON.stringify(val));
  } catch {
    throw Error("Local storage is full");
  }
}
