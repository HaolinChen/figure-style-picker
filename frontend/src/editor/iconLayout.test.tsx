// @vitest-environment jsdom
import { act, useState } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Canvas, type Target } from "./Canvas";
import {
  alignIcon,
  autoPlace,
  iconWarnings,
  measureIconHost,
} from "./iconLayout";
import type { Icon } from "./engine";

const target: Target = {
  canHostIcon: true,
  key: "n:1",
  label: "Host",
  x: 10,
  y: 10,
  width: 64,
  height: 46,
  capabilities: {
    text: false,
    stroke: true,
    fill: true,
    dashed: false,
    arrow: false,
    corners: true,
  },
};
const icon: Icon = {
  id: "a",
  svg: "<svg/>",
  x: 12,
  y: 13,
  size: 12,
  color: "#112233",
};

describe("icon placement in group units", () => {
  it("tries left centre first and avoids label rows without unnecessary shrinking", () => {
    const first = autoPlace(target);
    expect(first).toEqual({ x: 13, y: 25, size: 16 });
    const busy = {
      ...target,
      obstacles: [{ x: 11, y: 29, width: 61, height: 9 }],
    };
    const next = autoPlace(busy);
    expect(next.size).toBeGreaterThanOrEqual(12);
    expect(next.y).toBeLessThan(first.y);
    expect(iconWarnings(busy, { ...icon, ...next })).toEqual({
      outside: false,
      collision: false,
    });
  });
  it("warns about a crowded module, and uses stretched dimensions for alignment and warnings", () => {
    const full = { ...target, obstacles: [target] };
    const best = autoPlace(full);
    expect(best.size).toBe(6);
    expect(iconWarnings(full, { ...icon, ...best }).collision).toBe(true);
    const wide = { ...icon, width: 29, height: 8 };
    expect(alignIcon(target, wide, 2, 2)).toEqual({ x: 42, y: 45 });
    expect(iconWarnings(target, { ...wide, x: 50 }).outside).toBe(true);
    const tall = { ...icon, width: 6, height: 12 };
    const auto = autoPlace(target, tall);
    expect(auto).toEqual({ x: 13, y: 25, size: 16 });
    const lower = {
      ...target,
      obstacles: [{ x: 23, y: 10, width: 42, height: 46 }],
    };
    const narrow = autoPlace(lower, tall);
    expect(narrow.size).toBe(16);
    expect(
      iconWarnings(lower, { ...tall, ...narrow, width: 8, height: 16 })
        .collision,
    ).toBe(false);
  });
  it("moves the alignment box inside a nonrectangular boundary", () => {
    const diamond = {
      ...target,
      outline: [
        { x: 42, y: 10 },
        { x: 74, y: 33 },
        { x: 42, y: 56 },
        { x: 10, y: 33 },
      ],
    };
    expect(iconWarnings(diamond, icon).outside).toBe(true);
    expect(
      iconWarnings(diamond, { ...icon, ...autoPlace(diamond) }).outside,
    ).toBe(false);
  });
});

const source = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 90">
  <rect id="paper" x="0" y="0" width="100" height="90"/>
  <g id="c:5" data-shape-id="5" data-pick="c:5">
    <g id="n:1" data-shape-id="1" data-pick="n:1">
      <rect fill="#ffffff" x="10" y="10" width="64" height="46"/>
      <g data-drag="icon" transform="translate(12 13)"><svg><g><path d="M0 0L4 5Z"/></g></svg>
        <rect x="12" y="13" width="12" height="12" fill="transparent"/>
      </g>
    </g>
    <g id="n:2" data-shape-id="2" data-pick="n:2">
      <rect fill="none" stroke="none" x="10" y="10" width="64" height="46"/>
      <text x="25" y="24" width="34" height="12">Sibling</text>
    </g>
    <g id="e:3" data-shape-id="3" data-pick="e:3">
      <path fill="none" stroke="#222" x="10" y="16" width="35" height="0"/>
    </g>
  </g>
</svg>`;

// jsdom does not implement these SVG geometry and capture methods. Use a
// 90° rotation with 2x zoom for pointer mapping, identity for relative boxes.
function geometry(svg: SVGSVGElement) {
  Object.defineProperty(svg, "viewBox", {
    value: { baseVal: { x: 0, y: 0, width: 100, height: 90 } },
  });
  for (const node of [svg, ...svg.querySelectorAll<SVGGraphicsElement>("*")]) {
    Object.defineProperties(node, {
      getBBox: {
        value: () =>
          Object.fromEntries(
            ["x", "y", "width", "height"].map((k) => [
              k,
              Number(node.getAttribute(k)),
            ]),
          ),
      },
      getScreenCTM: {
        value: () => ({
          inverse: () => ({
            a: 0,
            b: -0.5,
            c: 0.5,
            d: 0,
            multiply: () => ({ a: 1, b: 0, c: 0, d: 1, e: 0, f: 0 }),
          }),
        }),
      },
      setPointerCapture: { value: vi.fn() },
    });
  }
}

afterEach(() => {
  document.body.replaceChildren();
  vi.unstubAllGlobals();
});
describe("canvas host detection and pointer capture", () => {
  it("reserves sibling lettering and connectors but ignores the paper and own icon", () => {
    document.body.innerHTML = source;
    const svg = document.querySelector("svg")!;
    geometry(svg);
    const measure = (key: string) =>
      measureIconHost(
        svg.querySelector<SVGGElement>('[data-pick="' + key + '"]')!,
      );
    const host = measure("n:1");
    expect(host.canHostIcon).toBe(true);
    expect(host.obstacles).toHaveLength(2);
    expect(host.obstacles?.[0]).toEqual({
      x: 25,
      y: 24,
      width: 34,
      height: 12,
    });
    for (const key of ["n:2", "c:5", "e:3"])
      expect(measure(key).canHostIcon).toBe(false);
    const shape = svg.querySelector<SVGRectElement>(
      'g[data-pick="n:1"] > rect',
    )!;
    for (const kind of ["circle", "polygon", "image"]) {
      const g = svg.querySelector<SVGGElement>('g[data-pick="n:1"]')!;
      const node = document.createElementNS(svg.namespaceURI, kind);
      Object.defineProperties(node, {
        getBBox: { value: shape.getBBox },
        getScreenCTM: { value: shape.getScreenCTM },
      });
      g.replaceChildren(node);
      expect(measure("n:1").canHostIcon).toBe(kind !== "image");
    }
  });
  it("selects an unselected icon via its nested content, commits one local drag, and cancels cleanly", () => {
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    const mount = document.body.appendChild(document.createElement("div"));
    const root = createRoot(mount);
    const moved = vi.fn(),
      changed = vi.fn();
    function Test() {
      const [active, pick] = useState<Target | null>(null);
      return (
        <Canvas
          source={source}
          selected={active?.key || ""}
          icon={active ? icon : undefined}
          choose={pick}
          move={moved}
          onTargetChange={changed}
        />
      );
    }
    try {
      act(() => root.render(<Test />));
      const svg = mount
        .querySelector("#drawing")!
        .shadowRoot!.querySelector("svg")!;
      geometry(svg);
      const drag = svg.querySelector<SVGGElement>("[data-drag]")!;
      const event = (clientX: number, clientY: number) =>
        ({
          clientX,
          clientY,
          target: drag.querySelector("path"),
          button: 0,
          isPrimary: true,
          pointerId: 1,
          preventDefault: vi.fn(),
        }) as unknown as PointerEvent;
      act(() => svg.onpointerdown!(event(24, 26)));
      expect(svg.querySelector("[data-selected]")?.id).toBe("n:1");
      expect(drag.isConnected).toBe(true);
      expect(changed).not.toHaveBeenCalled();
      drag.onpointermove!(event(28, 34));
      expect(drag.getAttribute("transform")).toBe("translate(16 11)");
      drag.onpointercancel!(event(28, 34));
      expect(drag.getAttribute("transform")).toBe("translate(12 13)");
      expect(moved).not.toHaveBeenCalled();
      act(() => svg.onpointerdown!(event(24, 26)));
      drag.onpointerup!(event(28, 34));
      expect(moved).toHaveBeenCalledExactlyOnceWith({ ...icon, x: 16, y: 11 });
      act(() =>
        svg.onclick!({
          ...event(28, 34),
          target: svg.querySelector("text"),
        } as unknown as PointerEvent),
      );
      expect(svg.querySelector("[data-selected]")?.id).toBe("n:1");
    } finally {
      act(() => root.unmount());
    }
  });
});
