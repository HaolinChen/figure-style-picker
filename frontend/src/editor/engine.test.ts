// @vitest-environment jsdom
import { describe, expect, it } from "vitest";
import { render, parse, names, themes, effective } from "./engine";
import { builtins, sample } from "../data";

describe("Render a collection", () => {
  for (const fig of sample.figures)
    for (const preset of names) {
      it(fig.id + " / " + preset, () => {
        const dest = parse(render(fig.svg, { global: { preset } }, fig.id));
        const src = parse(fig.svg);
        const all = (d: Document) =>
          [...d.querySelectorAll("text")].map((t) => t.textContent);
        expect(all(dest)).toEqual(all(src));
        expect(dest.querySelectorAll("[marker-end]").length).toBe(
          src.querySelectorAll("[marker-end]").length,
        );
        expect(dest.querySelector("[data-pick]")).toBeNull();
        expect(dest.documentElement.getAttribute("width")).toBe("640pt");
      });
    }
  it("overrides only targeted scopes", () => {
    const state = {
      global: { preset: names[1] },
      figures: { f: { width: 2 } },
      nodes: { f: { "n:web": { fill: "#abcdef" } } },
    };
    expect(effective(state, "z").colors).toEqual(themes[names[1]].colors);
    expect(effective(state, "f", "n:web").width).toBe(2);
    const f = parse(render(sample.figures[0].svg, state, "f"));
    expect(
      f.getElementById("n:web")!.querySelector("rect")!.getAttribute("fill"),
    ).toBe("#abcdef");
    expect(
      f.getElementById("n:mobile")!.querySelector("rect")!.getAttribute("fill"),
    ).not.toBe("#abcdef");
  });
  it("keeps drag handles out of vector exports", () => {
    const icon = {
      id: "browser",
      svg: builtins[0].svg!,
      size: 12,
      x: 40,
      y: 160,
      color: "#aa4455",
    };
    const state = { nodes: { f: { "n:web": { icon } } } };
    const raw = sample.figures[0].svg;
    expect(render(raw, state, "f", true)).toContain("data-drag");
    const output = render(raw, state, "f");
    expect(output).toContain("#aa4455");
    expect(output).not.toContain("data-drag");
  });
  it("rejects active content", () => {
    expect(() =>
      parse('<svg xmlns="http://www.w3.org/2000/svg"><script/></svg>'),
    ).toThrow();
  });
});
