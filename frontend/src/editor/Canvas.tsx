import { useLayoutEffect, useRef } from "react";
import type { Icon } from "./engine";
import { capabilities } from "./files";
export type Target = {
  capabilities: ReturnType<typeof capabilities>;
  key: string;
  label: string;
  x: number;
  y: number;
  width: number;
  height: number;
};
type Props = {
  source: string;
  selected: string;
  choose: (v: Target | null) => void;
  icon?: Icon;
  move: (v: Icon) => void;
};
export function Canvas({ source, selected, choose, icon, move }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const shadow =
      ref.current!.shadowRoot || ref.current!.attachShadow({ mode: "open" });
    const parsed = new DOMParser().parseFromString(source, "image/svg+xml");
    const svg = document.importNode(
      parsed.documentElement,
      true,
    ) as unknown as SVGSVGElement;
    const css = document.createElement("style");
    css.textContent =
      "svg{display:block;width:100%;height:auto;user-select:none} [data-pick]{cursor:pointer} [data-pick]:hover,[data-selected]{outline:1.5px dashed #008b80;outline-offset:3px} [data-drag]{cursor:move;touch-action:none}";
    shadow.replaceChildren(css, svg);
    svg.querySelectorAll<SVGGElement>("[data-pick]").forEach((group) => {
      if (group.dataset.pick === selected)
        group.setAttribute("data-selected", "");
    });
    svg.onclick = (e) => {
      const group = (e.target as Element).closest<SVGGElement>("[data-pick]");
      if (
        !group ||
        group.id === "a:paper" ||
        (e.target as Element).closest('[data-readonly="true"]')
      ) {
        choose(null);
        return;
      }
      if ((e.target as Element).closest("[data-drag]")) return;
      const b = (
        group.querySelector<SVGRectElement>("rect:not([data-drag] *)") || group
      ).getBBox();
      const key = group.dataset.pick!;
      choose({
        key,
        label: group.querySelector("text")?.textContent || key,
        capabilities: capabilities(group),
        x: b.x,
        y: b.y,
        width: b.width,
        height: b.height,
      });
    };
    svg.onpointerdown = (e) => {
      const el = (e.target as Element).closest<SVGGElement>("[data-drag]");
      if (
        !el ||
        !icon ||
        el.closest("[data-pick]")?.getAttribute("data-pick") !== selected
      )
        return;
      const tr = (el.parentElement as unknown as SVGGElement)
        .getScreenCTM()!
        .inverse();
      const start = new DOMPoint(e.clientX, e.clientY).matrixTransform(tr);
      const original = el.getAttribute("transform");
      let dx = 0,
        dy = 0;
      el.setPointerCapture(e.pointerId);
      el.onpointermove = (ev) => {
        const end = new DOMPoint(ev.clientX, ev.clientY).matrixTransform(tr);
        dx = end.x - start.x;
        dy = end.y - start.y;
        el.setAttribute(
          "transform",
          "translate(" + dx + "," + dy + ") " + original,
        );
      };
      el.onpointerup = () => {
        el.onpointermove = el.onpointerup = null;
        if (dx || dy)
          move({
            ...icon,
            x: +(icon.x + dx).toFixed(2),
            y: +(icon.y + dy).toFixed(2),
          });
      };
      el.onpointercancel = () => {
        el.onpointermove = null;
        el.setAttribute("transform", original!);
      };
    };
  }, [source, selected, icon, move, choose]);
  return <div ref={ref} id="drawing" />;
}
