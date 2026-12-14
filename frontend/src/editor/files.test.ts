// @vitest-environment jsdom
import { describe, expect, it } from "vitest";
import {
  capabilities,
  diagramRatio,
  validDpi,
  dirtyPages,
  fileStyle,
  originalSheet,
  orderBySlide,
  outputTypes,
  pageOf,
  readDiagram,
  reorder,
  type Workspace,
} from "./files";
import { parse, render, type Sheet } from "./engine";

const figures = ["left", "center", "right"].map((id, i) => ({
  id,
  order: i + 1,
  title: id,
  svg: "",
}));
const slides: Workspace = {
  mode: "pptx",
  title: "Example.pptx",
  version: 1,
  warnings: [],
  figures,
  state: {},
};
const input =
  '<svg xmlns="http://www.w3.org/2000/svg"><defs><marker id="tip"><path d="M0 0L4 2L0 4" fill="none" stroke="#142D3A"/></marker></defs><g id="c:10" data-shape-id="10"><g id="n:2" data-shape-id="2"><rect data-pptx-id="2" width="40" height="20" stroke="none" stroke-width="2" fill="#007B78"/><text data-pptx-id="2" data-pptx-run="1" fill="#142D3A">New</text></g><g id="e:3" data-shape-id="3"><path data-pptx-id="3" stroke="#142D3A" fill="none" marker-end="url(#tip)" d="M0 0L40 2"/></g><g id="n:4" data-shape-id="4" data-readonly="true"><text fill="#142D3A">Original</text></g></g></svg>';
const first = (style: Sheet) => parse(render(input, style, "left", true));

describe("file sessions", () => {
  it("fits portrait pages and respects viewBox dimensions", () => {
    expect(
      diagramRatio('<svg viewBox="12 12 300 600" width="50%" height="25%"/>'),
    ).toBe(0.5);
    expect(diagramRatio('<svg width="640pt" height="360pt"/>')).toBeCloseTo(
      16 / 9,
    );
    expect(diagramRatio("<svg/>")).toBe(0);
  });
  it("bounds raster output to whole DPI values accepted by the exporter", () => {
    expect([36, 300, 2400].every(validDpi)).toBe(true);
    expect([0, 35, 80.5, 2401].some(validDpi)).toBe(false);
  });
  it("compares all slides with the last full save, including undo", () => {
    const edits = {
      figures: { left: { preset: "terracotta" } },
      nodes: { center: { "n:2": { fill: "#125599" } } },
    };
    const saved = { figures: edits.figures };
    expect(dirtyPages(edits, {}, figures)).toEqual(["left", "center"]);
    expect(dirtyPages(edits, saved, figures)).toEqual(["center"]);
    expect(dirtyPages({}, saved, figures)).toEqual(["left"]);
    expect(dirtyPages(edits, edits, figures)).toEqual([]);
    expect(dirtyPages(saved, edits, figures)).toEqual(["center"]);
    expect(
      dirtyPages(
        {
          figures: { left: {} },
          nodes: { center: { "n:2": { icon: undefined } } },
        },
        {},
        figures,
      ),
    ).toEqual([]);
    expect(pageOf({ ...slides, page: 2 })).toBe(1);
    expect(pageOf({ ...slides, page: 99 })).toBe(2);
  });
  it("offers only supported output formats", () => {
    expect(outputTypes(slides, true)).toEqual(["pptx"]);
    expect(outputTypes({ ...slides, powerpoint: true }, false)).toEqual([
      "pptx",
      "pdf",
      "png",
    ]);
    expect(outputTypes({ ...slides, mode: "svg" }, false)).toEqual([
      "svg",
      "pdf",
      "png",
    ]);
    expect(outputTypes({ ...slides, mode: "svg" }, true)).toContain("pptx");
  });
  it("orders a batch without changing the current figure or source list", () => {
    const moved = reorder(figures, "left", "right");
    expect(moved[0].id).toBe("left");
    expect(orderBySlide(moved).map((f) => f.id)).toEqual([
      "center",
      "right",
      "left",
    ]);
    expect(figures[0].order).toEqual(1);
    expect(reorder(figures, "missing", "right")).toBe(figures);
  });
  it("accepts just a bounded document and gives the server raw base64", async () => {
    const en = (s: string) => s;
    await expect(
      readDiagram(new File(["<svg/>"], "图.SVG"), en),
    ).resolves.toEqual({ name: "图.SVG", content: btoa("<svg/>") });
    await expect(
      readDiagram(new File(["not a slide"], "bad.pptm"), en),
    ).rejects.toThrow(/PPTX/);
    await expect(readDiagram(new File([], "empty.pptx"), en)).rejects.toThrow(
      /24 MiB/,
    );
    await expect(
      readDiagram({ name: "big.svg", size: 8 * 1024 * 1024 + 1 } as File, en),
    ).rejects.toThrow(/8 MiB/);
  });
});

describe("native slide preview", () => {
  it("renders only the owner's picture and compares against the reopened baseline", () => {
    const icon = {
      id: "mine",
      color: "#86abcd",
      x: 3,
      y: 4,
      size: 12,
      width: 12,
      height: 6,
      svg: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="2 1 24 12" stroke="currentColor"><path data-pptx-id="99" d="M2 1h24"/></svg>',
    };
    const original = originalSheet({
      ...figures[0],
      svg: input,
      originalIcons: { "n:2": icon },
    });
    const doc = first({
      ...original,
      figures: { left: fileStyle({ preset: "monochrome", icon }, true) },
    });
    const pics = doc.querySelectorAll("[data-drag]");
    expect(pics.length).toBe(1);
    expect(pics[0].parentElement?.id).toBe("n:2");
    expect(pics[0].getAttribute("transform")).toBe("translate(3,4)");
    expect(pics[0].firstElementChild?.getAttribute("transform")).toBe(
      "scale(0.5,0.25) translate(-2,5)",
    );
    expect(pics[0].firstElementChild?.getAttribute("stroke")).toBe(icon.color);
    expect(pics[0].querySelector("[data-pptx-id]")).toBeNull();
    expect(doc.querySelector("text")?.textContent).toBe("New");
    expect(render(input, original, "left")).not.toContain("data-drag");
    expect(fileStyle({ icon }, true).icon).toEqual(icon);
    expect(dirtyPages({}, original, figures)).toEqual(["left"]);
    expect(dirtyPages(original, original, figures)).toEqual([]);
  });
  it("isolates uploaded SVG rules and duplicate IDs from the slide", () => {
    const icon = {
      id: "user/test",
      color: "#124789",
      x: 0,
      y: 0,
      size: 10,
      svg: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"><style>path{fill:red}</style><path id="tip" d="M0 0h5"/></svg>',
    };
    // The canvas imports this generated preview. Input validation still
    // rejects data:image/svg+xml supplied by an untrusted source.
    const out = render(
      input,
      { nodes: { left: { "n:2": { icon } } } },
      "left",
      true,
    );
    const doc = new DOMParser().parseFromString(out, "image/svg+xml");
    expect(() => parse(out)).toThrow("Unsupported reference");
    expect(doc.querySelectorAll("#tip").length).toBe(1);
    expect(doc.querySelector("style")).toBeNull();
    expect(
      doc.querySelector("[data-drag] image")?.getAttribute("href"),
    ).toMatch(/^data:image\/svg\+xml/);
  });
  it("keeps unsupported features out of native changes", () => {
    expect(fileStyle({ preset: "terracotta" }, true)).toMatchObject({
      arrow: "open",
      corner: 12,
    });
    expect(fileStyle({ preset: "indigo" }, true)).not.toHaveProperty("corner");
    expect(fileStyle({ width: 2 }, true)).toEqual({ width: 2 });
    expect(fileStyle({ preset: "terracotta" }, false)).toEqual({
      preset: "terracotta",
    });
    const doc = first({ figures: { left: { preset: "indigo", width: 2 } } });
    expect(doc.querySelector("rect")?.getAttribute("stroke-width")).toBe("2");
    expect(doc.querySelector("rect")?.hasAttribute("rx")).toBe(false);
    expect(doc.querySelector("text")?.getAttribute("data-pptx-run")).toBe("1");
    expect(doc.getElementById("n:4")?.hasAttribute("data-pick")).toBe(false);
    expect(
      doc.getElementById("n:4")?.querySelector("text")?.getAttribute("fill"),
    ).toBe("#142D3A");
  });
  it("applies native positive radii and local color changes independently", () => {
    const doc = first({
      nodes: { left: { "n:2": { corner: 6 }, "e:3": { stroke: "#122A4D" } } },
    });
    expect(doc.querySelector("rect")?.getAttribute("rx")).toBe("6");
    const line = doc.getElementById("e:3")!;
    const marker = line
      .querySelector("path")!
      .getAttribute("marker-end")!
      .slice(5, -1);
    expect(
      doc.getElementById(marker)?.querySelector("path")?.getAttribute("fill"),
    ).toBe("none");
    expect(
      doc.getElementById(marker)?.querySelector("path")?.getAttribute("stroke"),
    ).toBe("#122A4D");
    expect(capabilities(line)).toEqual({
      stroke: true,
      arrow: true,
      dashed: true,
      text: false,
      corners: false,
      fill: false,
    });
    expect(capabilities(doc.getElementById("n:2")!)).toEqual({
      stroke: false,
      arrow: false,
      dashed: false,
      text: true,
      corners: true,
      fill: true,
    });
  });
});
