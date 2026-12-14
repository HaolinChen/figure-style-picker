// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { builtins, type Item } from "./data";
import { IconPanel } from "./IconPanel";
import { Elements, Thumb } from "./Library";
import { iconItems, isInsertable, matchesItem } from "./iconCatalog";

const t = (_: string, zh: string) => zh;
const svg = builtins[0].svg!;
const symbols: Item[] = [
  "cpu-chip",
  "antenna-wireless",
  "battery-power",
  "client-laptop",
].map((name) => ({
  ...builtins[0],
  name,
  id: "icon/" + name + ".svg",
  provenance: "original",
}));
const reference = {
  ...symbols[0],
  id: "icon/ref.svg",
  name: "reference",
  provenance: "corpus",
};
const motif = {
  ...symbols[0],
  id: "motif/example.svg",
  name: "pattern",
  kind: "motif",
};
const own = {
  ...builtins[0],
  id: "user/1",
  name: "自有.svg",
  provenance: "user",
};
const lib = {
  connected: true,
  symbols: [reference, ...symbols, motif],
  palettes: [],
};
const sheet = { userIcons: [own] };
const icon = {
  id: symbols[0].id,
  size: 12,
  x: 8,
  y: 10,
  width: 8,
  height: 12,
  color: "#445566",
  svg,
};
const props = {
  t,
  lib,
  sheet,
  insert: vi.fn(),
  move: vi.fn(),
  remove: vi.fn(),
  autoPlace: vi.fn(),
  align: vi.fn(),
  outside: false,
  collision: false,
  maxSize: 40,
  browse: vi.fn(),
  connect: vi.fn(),
};

describe("icon catalog", () => {
  it("offers only icon sources that can be inserted, with local icons available offline", () => {
    const items = iconItems(lib, sheet.userIcons);
    expect(items).toHaveLength(17);
    expect(items.at(-1)).toBe(own);
    expect(isInsertable(reference)).toBe(false);
    expect(isInsertable(motif)).toBe(false);
    expect(iconItems({ ...lib, connected: false }, [own])).toEqual([
      ...builtins,
      own,
    ]);
    expect(matchesItem(symbols[1], "蓝牙")).toBe(true);
    expect(matchesItem(symbols[2], "battery POWER")).toBe(true);
    expect(matchesItem(symbols[3], "主机")).toBe(true);
    expect(matchesItem(own, "自有")).toBe(true);
  });
});

describe("icon controls", () => {
  let host: HTMLDivElement;
  let root: Root;
  const query = (selector: string) =>
    host.querySelector<HTMLElement>(selector)!;
  const click = (selector: string) => act(() => query(selector).click());
  function input(selector: string, value: string) {
    const control = query(selector);
    const change = control instanceof HTMLSelectElement;
    const proto = change
      ? HTMLSelectElement.prototype
      : HTMLInputElement.prototype;
    act(() => {
      Object.getOwnPropertyDescriptor(proto, "value")!.set!.call(
        control,
        value,
      );
      control.dispatchEvent(
        new Event(change ? "change" : "input", { bubbles: true }),
      );
    });
  }
  beforeEach(() => {
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    host = document.createElement("div");
    root = createRoot(host);
  });
  afterEach(() => {
    act(() => root.unmount());
    vi.unstubAllGlobals();
    vi.clearAllMocks();
  });

  it("prioritizes common electronics and supports direct insertion and search", () => {
    act(() => root.render(<IconPanel {...props} />));
    const cards = () =>
      Array.from(host.querySelectorAll("[data-icon-id]"), (n) => n.textContent);
    expect(cards().slice(0, 5)).toEqual([
      "无图标",
      "电脑",
      "电池",
      "芯片",
      "无线",
    ]);
    expect(query("[aria-pressed=true]").dataset.iconId).toBe("none");
    input("input[type=search]", "电池");
    expect(cards()).toEqual(["无图标", "电池"]);
    click('[data-icon-id="icon/battery-power.svg"]');
    expect(props.insert).toHaveBeenCalledWith(symbols[2]);
    click("[data-action=insert]");
    expect(props.browse).toHaveBeenCalledOnce();
  });
  it("forwards resize, color, alignment, automatic placement and removal", () => {
    act(() =>
      root.render(<IconPanel {...props} icon={icon} outside collision />),
    );
    expect(query("[aria-pressed=true]").dataset.iconId).toBe(icon.id);
    input("[data-icon-size]", "14");
    expect(props.move).toHaveBeenCalledWith({
      ...icon,
      size: 14,
      width: undefined,
      height: undefined,
    });
    input("[data-icon-color]", "#aa7733");
    expect(props.move).toHaveBeenLastCalledWith({ ...icon, color: "#aa7733" });
    expect(host.querySelectorAll("[data-align]")).toHaveLength(9);
    click('[data-align="0-2"]');
    expect(props.align).toHaveBeenCalledWith(0, 2);
    click("[data-action=icon-auto]");
    expect(props.autoPlace).toHaveBeenCalledOnce();
    expect(query("[role=status]").textContent).toMatch(/超出.*重叠/);
    click("[data-icon-id=none]");
    click("[data-action=remove-icon]");
    expect(props.remove).toHaveBeenCalledTimes(2);
  });
  it("shows the embedded picture even when its original library is offline", () => {
    act(() =>
      root.render(
        <IconPanel {...props} icon={icon} lib={{ ...lib, connected: false }} />,
      ),
    );
    const selected = query(".icon-gallery [aria-pressed=true]");
    expect(selected.dataset.iconId).toBe(icon.id);
    expect(selected.textContent).toBe("内嵌图标");
    expect(selected.querySelector("img")?.getAttribute("src")).toContain(
      encodeURIComponent(icon.svg),
    );
  });
  it("keeps fixed colors and offers a connection when offline", () => {
    const custom = {
      ...icon,
      id: own.id,
      svg: '<svg><path style="fill:none; stroke: currentColor"/></svg>',
    };
    act(() => root.render(<IconPanel {...props} icon={custom} />));
    expect(query("[data-icon-color]")).not.toBeNull();
    const fixed = {
      ...icon,
      id: own.id,
      svg: svg.replace("currentColor", "#abcdef"),
    };
    act(() =>
      root.render(
        <IconPanel
          {...props}
          lib={{ ...lib, connected: false }}
          icon={fixed}
        />,
      ),
    );
    expect(query("[data-icon-color]")).toBeNull();
    expect(host.textContent).toContain("保留原色");
    click(".icon-connect");
    expect(props.connect).toHaveBeenCalledOnce();
  });
  it("defaults the library to insertable icons and keeps reference-only items available", () => {
    const set = vi.fn();
    act(() =>
      root.render(
        <Elements
          t={t}
          selected="Host"
          lib={lib}
          sheet={sheet}
          set={set}
          pptx
          insert={props.insert}
          busy={vi.fn()}
        />,
      ),
    );
    expect(host.querySelectorAll(".tile")).toHaveLength(17);
    expect(query(".tile-content").textContent).toContain("电脑");
    input(".tools input", "无线");
    expect(host.querySelectorAll(".tile")).toHaveLength(1);
    click(".tile-content");
    click(".detail .primary");
    expect(props.insert).toHaveBeenCalledWith(symbols[1]);
    click(".detail .outline");
    input(".tools input", "");
    input("select", "corpus");
    click(".tile-content");
    click(".detail .primary");
    expect(set).toHaveBeenCalledWith({ ...sheet, references: [reference.id] });
    expect(props.insert).toHaveBeenCalledOnce();
    input("select", "original");
    click('[title="motif/example.svg"]');
    expect(query(".detail .primary").textContent).toContain("参考");
  });
  it("requests a remote thumbnail only when visible and shares simultaneous requests", async () => {
    const item = { ...symbols[0], svg: undefined };
    const observers: Array<(entries: { isIntersecting: boolean }[]) => void> =
      [];
    vi.stubGlobal(
      "IntersectionObserver",
      class {
        constructor(fn: (typeof observers)[number]) {
          observers.push(fn);
        }
        observe() {}
        disconnect() {}
      },
    );
    const fetch = vi.fn(async () => ({
      ok: true,
      json: async () => ({ svg }),
    }));
    vi.stubGlobal("fetch", fetch);
    act(() =>
      root.render(
        <>
          <Thumb item={item} />
          <Thumb item={item} />
        </>,
      ),
    );
    expect(fetch).not.toHaveBeenCalled();
    await act(async () => {
      for (const notify of observers) notify([{ isIntersecting: true }]);
    });
    expect(fetch).toHaveBeenCalledTimes(1);
    expect(host.querySelectorAll("img")).toHaveLength(2);
  });
});
