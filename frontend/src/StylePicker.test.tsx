// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { StylePicker } from "./StylePicker";
import { mapRoles, names, type Style } from "./editor/engine";

const roles = {
  text: "#142d3a",
  stroke: "#466575",
  module: "#edf2f4",
  accent: "#00786e",
  "arrow-accent": "#955600",
};
const palette = { id: "ocean", name: "Ocean blues and orange", roles };
const lib = { connected: true, symbols: [], palettes: [palette] };
const saved = { "My style": { corner: 3, width: 2 } };
const t = (_en: string, zh: string) => zh;
const update = vi.fn();
const usePreset = vi.fn();
const host = document.createElement("div");
let root: Root;

function draw(style: Style, connected = true) {
  act(() => {
    root.render(
      <StylePicker
        t={t}
        style={style}
        lib={{ ...lib, connected }}
        pptx
        saved={saved}
        usePreset={usePreset}
        update={update}
      />,
    );
  });
}
const button = (selector: string) =>
  host.querySelector<HTMLButtonElement>(selector)!;

describe("style list", () => {
  beforeEach(() => {
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    root = createRoot(host);
  });
  afterEach(() => {
    act(() => root.unmount());
    vi.unstubAllGlobals();
    vi.clearAllMocks();
  });
  it("shows all three sources and only applies a style on activation", () => {
    draw({});
    expect(
      Array.from(host.querySelectorAll("button[data-theme]"), (b) =>
        b.getAttribute("data-theme"),
      ),
    ).toEqual(names);
    expect(button("[data-theme=original]").textContent).toBe("原图");
    expect(host.querySelector(".style-heading small")?.textContent).toBe("8");
    expect(button("[data-palette]").title).toContain(palette.name);
    button(".style-scroll").dispatchEvent(new WheelEvent("wheel"));
    expect(usePreset).not.toHaveBeenCalled();
    expect(update).not.toHaveBeenCalled();
    act(() => button("[data-theme=monochrome]").click());
    expect(usePreset).toHaveBeenCalledWith("monochrome");
    act(() => button("[data-saved]").click());
    expect(update).toHaveBeenCalledWith(saved["My style"], true);
    act(() => button("[data-palette]").click());
    expect(update.mock.calls.at(-1)).toEqual([{ colors: mapRoles(roles) }]);
  });
  it("tracks native-compatible themes, personal styles and color-only changes", () => {
    draw({ preset: "terracotta", arrow: "open" });
    expect(button(".active").dataset.theme).toBe("terracotta");
    draw({ preset: "terracotta", colors: mapRoles(roles) });
    expect(button(".active").dataset.palette).toBe("ocean");
    expect(host.querySelectorAll('[aria-pressed="true"]')).toHaveLength(1);
    draw({ width: 2, corner: 3 });
    expect(button(".active").dataset.saved).toBe("My style");
    draw({ colors: mapRoles(roles) }, false);
    expect(host.querySelector("[data-palette]")).toBeNull();
    expect(host.querySelector(".active")).toBeNull();
    draw({}, false);
    expect(button(".active").dataset.theme).toBe("original");
  });
  it("brings the restored selection back above the fold after undo", () => {
    draw({});
    const list = host.querySelector<HTMLElement>(".style-scroll")!;
    Object.defineProperty(list, "clientHeight", { value: 200 });
    Object.defineProperty(button("[data-palette]"), "offsetTop", {
      value: 400,
    });
    Object.defineProperty(button("[data-theme=original]"), "offsetTop", {
      value: 28,
    });
    Object.defineProperty(host.querySelector(".style-source"), "offsetHeight", {
      value: 28,
    });
    draw({ colors: mapRoles(roles) });
    expect(list.scrollTop).toBeGreaterThan(0);
    draw({});
    expect(list.scrollTop).toBeLessThanOrEqual(0);
  });
});
