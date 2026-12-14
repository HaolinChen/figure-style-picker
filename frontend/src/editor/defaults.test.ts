import { describe, expect, it } from "vitest";
import { effective, type Sheet } from "./engine";
import { hasOverrides, resetOverrides } from "./defaults";

const icon = {
  id: "box",
  x: 7,
  y: 5,
  size: 12,
  svg: "<svg/>",
  color: "#556677",
};
const state: Sheet = {
  global: { width: 1.2 },
  figures: { left: { preset: "monochrome" } },
  nodes: {
    left: {
      host: { fill: "#cf7412", corner: 0, icon },
      line: { stroke: "#ffff00", dash: "5 3" },
      label: { ink: "#123456", font: "Arial" },
    },
    right: { host: { preset: "indigo" } },
  },
};

describe("restore element defaults", () => {
  it("lets only the selected shape follow the present and future page style", () => {
    const restored = resetOverrides(state, "left", "host");
    expect(restored.nodes?.left.host).toEqual({ icon });
    expect(hasOverrides(restored, "left", "host")).toBe(false);
    expect(hasOverrides(restored, "left")).toBe(true);
    expect(restored.nodes?.left.line).toBe(state.nodes?.left.line);
    expect(effective(restored, "left", "host").width).toBe(0.82);
    const next = { ...restored, figures: { left: { preset: "terracotta" } } };
    expect(effective(next, "left", "host").corner).toBe(12);
    expect(state.nodes?.left.host.fill).toBe("#cf7412");
  });

  it("clears a page in one immutable change, preserving icons and other pages", () => {
    const restored = resetOverrides(state, "left");
    expect(restored.nodes?.left).toEqual({ host: { icon } });
    expect(restored.nodes?.right).toBe(state.nodes?.right);
    expect(restored.figures).toBe(state.figures);
    expect(restored.global).toBe(state.global);
    expect(hasOverrides(restored, "left")).toBe(false);
    expect(hasOverrides(restored, "right")).toBe(true);
    expect(resetOverrides(restored, "left")).toBe(restored);
    expect(state.nodes?.left.line.stroke).toBe("#ffff00");
  });

  it("ignores absent, empty, and icon-only entries without discarding zeroes", () => {
    const s: Sheet = { nodes: { f: { a: {}, b: { icon }, c: { corner: 0 } } } };
    expect(hasOverrides(s, "f", "c")).toBe(true);
    for (const k of ["a", "b", "missing"]) {
      expect(hasOverrides(s, "f", k)).toBe(false);
      expect(resetOverrides(s, "f", k)).toBe(s);
    }
    expect(resetOverrides(s, "missing")).toBe(s);
    expect(resetOverrides(s, "f", "c").nodes?.f.c).toBeUndefined();
  });
});
