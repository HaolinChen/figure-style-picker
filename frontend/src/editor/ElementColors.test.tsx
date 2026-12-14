// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Canvas } from "./Canvas";
import {
  readPaints,
  ElementColors,
  initialIconColor,
  type ElementPaints,
} from "./ElementColors";
import { parse, render, type Sheet } from "./engine";

const svg = (content: string) =>
  '<svg xmlns="http://www.w3.org/2000/svg">' + content + "</svg>";
const host = svg(`<g id="n:145" data-shape-id="145">
    <rect data-pptx-id="145" fill="#FFFFFF" stroke="#204466" width="40" height="20"/>
    <text fill="#142D3A" data-pptx-id="145" data-pptx-run="1">Host</text>
  </g>`);
const theme: Sheet = { figures: { f: { preset: "ocean-amber" } } };
const local: Sheet = {
  ...theme,
  nodes: { f: { "n:145": { fill: "#bb0011" } } },
};
const display = (content: string) => {
  document.body.innerHTML = svg('<g data-pick="shape">' + content + "</g>");
  return readPaints(document.querySelector("g")!);
};

afterEach(() => {
  document.body.replaceChildren();
  vi.unstubAllGlobals();
});

describe("element paint inspector", () => {
  it("keeps the theme ink when legible and uses light ink on a dark title bar", () => {
    expect(initialIconColor({ kind: "solid", hex: "#ffffff" }, "#142d3a")).toBe(
      "#142d3a",
    );
    expect(initialIconColor({ kind: "solid", hex: "#005e60" }, "#142d3a")).toBe(
      "#ffffff",
    );
    expect(initialIconColor({ kind: "mixed" }, "#142d3a")).toBe("#142d3a");
  });
  it("reads white and role-mapped colors, and tracks edits, undo and comparison", () => {
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    const mount = document.createElement("div");
    document.body.append(mount);
    const root = createRoot(mount);
    let paints: ElementPaints | null = null;
    const changed = vi.fn((p: ElementPaints | null) => {
      paints = p;
    });
    function draw(state: Sheet, compare = false) {
      act(() =>
        root.render(
          <Canvas
            source={compare ? host : render(host, state, "f", true)}
            selected={compare ? "" : "n:145"}
            choose={vi.fn()}
            move={vi.fn()}
            onPaints={changed}
          />,
        ),
      );
    }
    try {
      draw(theme);
      expect(paints).toEqual({
        fill: { kind: "solid", hex: "#ffffff" },
        stroke: { kind: "solid", hex: "#bc5900" },
        ink: { kind: "solid", hex: "#102f44" },
      });
      draw(local);
      draw(local, true);
      draw(local);
      expect(changed).toHaveBeenCalledTimes(2);
      expect(changed.mock.lastCall?.[0]?.fill?.hex).toBe("#bb0011");
      draw(theme);
      expect(changed.mock.lastCall?.[0]?.fill?.hex).toBe("#ffffff");
      const update = vi.fn();
      act(() =>
        root.render(
          <ElementColors paints={paints} t={(en) => en} update={update} />,
        ),
      );
      expect(
        mount.querySelector<HTMLInputElement>('[data-paint="fill"]')?.value,
      ).toBe("#ffffff");
      expect(update).not.toHaveBeenCalled();
    } finally {
      act(() => root.unmount());
    }
  });

  it("excludes independent child selections, overlays, marker geometry and read-only nodes", () => {
    expect(
      display(`
      <defs><marker><path fill="#010203"/></marker></defs>
      <g data-readonly="true"><rect fill="#ff0000"/></g>
      <g data-drag="icon"><path fill="#ff0000"/><rect fill="transparent"/></g>
      <g data-pick="child"><text fill="#000000">hidden</text></g>
      <path stroke="#f80" fill="none" d="M0 0l5 5"/>
    `),
    ).toEqual({ stroke: { kind: "solid", hex: "#ff8800" } });
    expect(
      display('<g data-readonly="true"><rect fill="#ff0000"/></g>'),
    ).toBeNull();
  });

  it("identifies multiple colors, text runs and non-solid surfaces", () => {
    expect(
      display(`
      <rect fill="#001122"/>
      <circle fill="#223344"/>
      <text fill="#ffffff"><tspan fill="#223344">A</tspan><tspan fill="#223344">B</tspan></text>
    `),
    ).toEqual({
      fill: { kind: "mixed", hex: "#001122" },
      ink: { kind: "solid", hex: "#223344" },
    });
    expect(display('<rect fill="none"/>')?.fill?.kind).toBe("none");
    expect(display('<rect fill="transparent"/>')?.fill?.kind).toBe(
      "transparent",
    );
    expect(
      display('<rect style="fill:#fff;fill-opacity:0"/>')?.fill?.kind,
    ).toBe("transparent");
    expect(
      display('<g style="opacity:0.5"><rect fill="#fff"/></g>')?.fill?.opacity,
    ).toBe(0.5);
    expect(display('<rect fill="url(#gradient)"/>')?.fill?.kind).toBe(
      "complex",
    );
  });

  it("updates inherited and inline paints equally in preview and saved SVG", () => {
    const input = svg(`<g id="box" fill="#234567" style="stroke:#6789ab">
      <rect width="30" height="40" style="fill:#ffaabb;stroke-width:3"/>
      <circle r="8"/>
      <path fill="none" d="M0 0l5 5"/>
      <text><tspan style="fill:#135790">Value</tspan></text>
      <ellipse fill="url(#gradient)"/>
      <polygon fill="rgba(100,50,120,0.5)"/>
    </g>`);
    const state = {
      nodes: {
        f: { box: { fill: "#aa4411", stroke: "#448844", ink: "#bb5566" } },
      },
    };
    for (const interactive of [true, false]) {
      const doc = parse(render(input, state, "f", interactive));
      expect(doc.querySelector("rect")!.style.fill).toBe("#aa4411");
      expect(doc.querySelector("rect")!.style.strokeWidth).toBe("3");
      expect(doc.querySelector("circle")!.getAttribute("fill")).toBe("#aa4411");
      expect(doc.querySelector("path")!.getAttribute("fill")).toBe("none");
      expect(doc.querySelector("path")!.getAttribute("stroke")).toBe("#448844");
      expect(doc.querySelector("tspan")!.style.fill).toBe("#bb5566");
      expect(doc.querySelector("ellipse")!.getAttribute("fill")).toBe(
        "url(#gradient)",
      );
      expect(doc.querySelector("polygon")!.getAttribute("fill")).toBe(
        "#aa441180",
      );
    }
  });
});
