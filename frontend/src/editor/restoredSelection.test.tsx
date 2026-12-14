// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { describe, expect, it, vi } from "vitest";
import { Canvas } from "./Canvas";
import { restoredSelection } from "./files";
import { render, type Figure } from "./engine";

// jsdom has no SVG geometry. Read the fixture's native width to check which
// mounted group was measured without re-testing the layout algorithm.
vi.mock("./iconLayout", () => ({
  measureIconHost: (group: Element) => ({
    x: 0,
    y: 0,
    width: Number(group.querySelector("rect")?.getAttribute("width")),
    height: 20,
    canHostIcon: true,
  }),
}));

const figure = (content: string, slideId?: number): Figure => ({
  id: "slide-1",
  order: 1,
  title: "Example",
  slideId,
  svg: '<svg xmlns="http://www.w3.org/2000/svg">' + content + "</svg>",
});
const contents = `<g id="c:5" data-shape-id="5">
  <g id="n:1" data-shape-id="1">
    <rect data-pptx-id="1" width="64" height="20" fill="#ffffff"/>
    <text data-pptx-id="1">Host</text>
  </g>
  <g id="e:3" data-shape-id="3"><line data-pptx-id="3" stroke="#123456"/></g>
</g>`;
const slide = figure(contents, 256);
const revised = figure(
  contents.replace("Host", "Client").replace("64", "88"),
  256,
);

describe("selection identity after external edits", () => {
  it("follows the native slide even when its order and labels change", () => {
    const moved = { ...revised, id: "slide-3", order: 3 };
    for (const key of ["n:1", "e:3"])
      expect(restoredSelection(slide, moved, key)).toBe(key);
    expect(
      restoredSelection(slide, { ...revised, slideId: 257 }, "n:1"),
    ).toBeUndefined();
    expect(restoredSelection(slide, figure(contents), "n:1")).toBeUndefined();
    expect(
      restoredSelection(figure(contents), figure(contents), "n:1"),
    ).toBeUndefined();
  });
  it("rejects native replacements, regrouping, duplicate IDs and read-only elements", () => {
    for (const after of [
      contents.replace("<rect", "<ellipse"),
      contents.replace(
        'id="c:5" data-shape-id="5"',
        'id="c:7" data-shape-id="7"',
      ),
      contents.replace('data-shape-id="1"', 'data-shape-id="2"'),
      contents.replace('id="n:1"', 'id="e:1"'),
      contents.replace('id="n:1"', 'id="n:1" data-readonly="true"'),
      contents + '<g id="n:1"><rect/></g>',
      "",
    ])
      expect(
        restoredSelection(slide, figure(after, 256), "n:1"),
      ).toBeUndefined();
    expect(restoredSelection(slide, slide, "c:5")).toBeUndefined();
  });
  it("preserves explicit SVG targets and never guesses a generated or ambiguous key", () => {
    const stable = figure(
      '<g id="module"><rect/></g><text id="caption">A</text>',
    );
    const reordered = figure(
      '<text id="caption">B</text><g/><g id="module"><rect/></g>',
    );
    for (const key of ["module", "caption"])
      expect(restoredSelection(stable, reordered, key)).toBe(key);
    const nested = figure('<g id="outer"><g id="n:12"><rect/></g></g>');
    expect(restoredSelection(nested, nested, "n:12")).toBe("n:12");
    expect(
      restoredSelection(
        nested,
        { ...nested, svg: nested.svg.replace("outer", "other") },
        "n:12",
      ),
    ).toBeUndefined();
    for (const [markup, key] of [
      ["<rect/>", "item-1"],
      ["<g><rect/></g>", "group-1"],
      ['<g id="group-1"><rect/></g><g/>', "group-1"],
      ['<rect id="a"/><rect id="a"/>', "a"],
      ['<rect id="a"/><g data-pick="a"><rect/></g>', "a"],
      ['<rect id="a" display="none"/>', "a"],
      ['<g id="outer"><rect id="inner"/></g>', "inner"],
      ['<g id="outer"><g id="other"><rect/></g></g>', "other"],
      ['<defs><rect id="a"/></defs>', "a"],
      ['<g id="a:paper"><rect/></g>', "a:paper"],
      ['<g id="outer"><g id="n:12"><rect/></g></g>', "outer"],
    ])
      expect(
        restoredSelection(figure(markup), figure(markup), key),
      ).toBeUndefined();
    expect(
      restoredSelection(stable, figure("<broken"), "module"),
    ).toBeUndefined();
    expect(restoredSelection(stable, reordered)).toBeUndefined();
  });
});

it("remeasures and republishes selection and paint after reload without a user click or focus change", () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const input = document.body.appendChild(document.createElement("input"));
  const host = document.body.appendChild(document.createElement("div"));
  const root = createRoot(host);
  const choose = vi.fn(),
    paints = vi.fn(),
    measured = vi.fn();
  const draw = (doc: Figure, restoring = false) =>
    act(() =>
      root.render(
        <Canvas
          source={render(doc.svg, {}, doc.id, true)}
          selected={restoring ? "" : "n:1"}
          restoreKey={restoring ? "n:1" : undefined}
          choose={choose}
          onPaints={paints}
          onTargetChange={measured}
          move={vi.fn()}
        />,
      ),
    );
  try {
    input.focus();
    draw(slide);
    measured.mockClear();
    paints.mockClear();
    draw(slide, true);
    draw(slide);
    expect(measured).toHaveBeenCalledTimes(1);
    expect(paints).toHaveBeenCalledTimes(1);
    expect(paints.mock.lastCall?.[0].fill.hex).toBe("#ffffff");
    const recolored = {
      ...revised,
      svg: revised.svg.replace("#ffffff", "#22cc44"),
    };
    draw(recolored, true);
    draw(recolored);
    expect(measured).toHaveBeenCalledTimes(2);
    expect(measured.mock.lastCall?.[0]).toMatchObject({
      key: "n:1",
      label: "Client",
      width: 88,
    });
    expect(paints.mock.lastCall?.[0].fill.hex).toBe("#22cc44");
    draw(
      {
        ...recolored,
        svg: recolored.svg.replace(
          '<text data-pptx-id="1">Client</text>',
          '<text data-pptx-id="1" data-paragraph="0">Host</text>' +
            '<text data-pptx-id="1" data-paragraph="0"> WPS</text>' +
            '<text data-pptx-id="1" data-paragraph="1">USB</text>',
        ),
      },
      true,
    );
    expect(measured.mock.lastCall?.[0].label).toBe("Host WPS");
    expect(
      host
        .querySelector("#drawing")!
        .shadowRoot!.querySelector("[data-selected]")?.id,
    ).toBe("n:1");
    expect(choose).not.toHaveBeenCalled();
    expect(document.activeElement).toBe(input);
  } finally {
    act(() => root.unmount());
    input.remove();
    host.remove();
    vi.unstubAllGlobals();
  }
});
