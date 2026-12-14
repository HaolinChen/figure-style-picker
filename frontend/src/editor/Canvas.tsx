import { useLayoutEffect, useRef } from "react";
import { flushSync } from "react-dom";
import type { Icon } from "./engine";
import { capabilities } from "./files";
import { readPaints, type ElementPaints } from "./ElementColors";
import { measureIconHost, type IconLayout } from "./iconLayout";
export type Target = IconLayout & {
  capabilities: ReturnType<typeof capabilities>;
  key: string;
  label: string;
};
function measure(group: SVGGElement): Target {
  const key = group.dataset.pick!;
  const runs = Array.from(group.querySelectorAll("text")).filter(
    (el) => !el.closest("[data-drag]") && el.closest("[data-pick]") === group,
  );
  // WPS often appends a separate run to a label. Display the entire first
  // paragraph, even if only the suffix was changed by the external edit.
  const paragraph = runs[0]?.dataset.paragraph;
  const label =
    paragraph === undefined
      ? runs[0]?.textContent
      : runs
          .filter((run) => run.dataset.paragraph === paragraph)
          .map((run) => run.textContent)
          .join("");
  return {
    key,
    label: label || key,
    capabilities: capabilities(group),
    ...measureIconHost(group),
  };
}
type Props = {
  source: string;
  selected: string;
  restoreKey?: string;
  choose: (v: Target | null) => void;
  icon?: Icon;
  move: (v: Icon) => void;
  onPaints?: (paints: ElementPaints | null) => void;
  onTargetChange?: (target: Target) => void;
};
export function Canvas({
  source,
  selected,
  restoreKey,
  choose,
  icon,
  move,
  onPaints,
  onTargetChange,
}: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const lastPaints = useRef("");
  const lastTarget = useRef("");
  const skipClick = useRef(false);
  // Inspector updates should not replace the SVG or interrupt a drag.
  const handlers = useRef({
    choose,
    move,
    selected,
    icon,
    onPaints,
    onTargetChange,
  });
  useLayoutEffect(() => {
    handlers.current = {
      choose,
      move,
      selected,
      icon,
      onPaints,
      onTargetChange,
    };
  });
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
    const select = (group: SVGGElement) => {
      const next = measure(group);
      lastTarget.current = JSON.stringify(next);
      handlers.current.choose(next);
    };
    svg.onclick = (e) => {
      if (skipClick.current) {
        skipClick.current = false;
        return;
      }
      const target = e.target as Element;
      const drag = target.closest("[data-drag]");
      const group = (drag?.parentElement || target).closest<SVGGElement>(
        "[data-pick]",
      );
      if (
        !group ||
        group.id === "a:paper" ||
        (!drag && target.closest('[data-readonly="true"]'))
      ) {
        handlers.current.choose(null);
        return;
      }
      if (!drag || group.dataset.pick !== handlers.current.selected)
        select(group);
    };
    svg.onpointerdown = (e) => {
      skipClick.current = false;
      if (e.button !== 0 || !e.isPrimary) return;
      const el = (e.target as Element).closest<SVGGElement>(
        '[data-drag="icon"]',
      );
      const owner = el?.parentElement?.closest<SVGGElement>("[data-pick]");
      if (!el || !owner) return;
      const tr = owner.getScreenCTM()?.inverse();
      if (!tr || !Number.isFinite(tr.a)) return;
      if (owner.dataset.pick !== handlers.current.selected)
        flushSync(() => select(owner));
      const icon = handlers.current.icon;
      if (!icon || owner.dataset.pick !== handlers.current.selected) return;
      e.preventDefault();
      const original = el.getAttribute("transform");
      const position = (ev: PointerEvent) => {
        const dx = ev.clientX - e.clientX,
          dy = ev.clientY - e.clientY;
        if (!dx && !dy) return { x: icon.x, y: icon.y };
        return {
          x: +(icon.x + tr.a * dx + tr.c * dy).toFixed(2),
          y: +(icon.y + tr.b * dx + tr.d * dy).toFixed(2),
        };
      };
      const clear = () => {
        el.onpointermove =
          el.onpointerup =
          el.onpointercancel =
          el.onlostpointercapture =
            null;
      };
      el.setPointerCapture(e.pointerId);
      el.onpointermove = (ev) => {
        if (ev.pointerId !== e.pointerId) return;
        const { x, y } = position(ev);
        el.setAttribute("transform", "translate(" + x + " " + y + ")");
      };
      el.onpointerup = (ev) => {
        if (ev.pointerId !== e.pointerId) return;
        clear();
        const { x, y } = position(ev);
        if (x !== icon.x || y !== icon.y) {
          skipClick.current = true;
          handlers.current.move({ ...icon, x, y });
        } else el.setAttribute("transform", original!);
      };
      el.onpointercancel = el.onlostpointercapture = () => {
        clear();
        el.setAttribute("transform", original!);
      };
    };
  }, [source]);
  // Selection alone must not replace the SVG while a pointer is captured.
  useLayoutEffect(() => {
    const shadow = ref.current!.shadowRoot!;
    const choices = shadow.querySelectorAll<SVGGElement>("[data-pick]");
    // Original-image comparison has no pick targets. Keep the edited values.
    if (!choices.length && !restoreKey) return;
    shadow.querySelector("[data-selected]")?.removeAttribute("data-selected");
    const matches = Array.from(choices).filter(
      (group) => group.dataset.pick === (restoreKey || selected),
    );
    const active = restoreKey && matches.length !== 1 ? undefined : matches[0];
    active?.setAttribute("data-selected", "");
    const { onPaints, onTargetChange } = handlers.current;
    // Reload clears the parent's inspector. Republish both values even if the
    // selected object itself was unchanged by an edit elsewhere in the file.
    if (onPaints) {
      const paints = active ? readPaints(active) : null;
      const key = JSON.stringify(paints);
      if (restoreKey || key !== lastPaints.current) {
        lastPaints.current = key;
        onPaints(paints);
      }
    }
    if (active && onTargetChange) {
      const target = measure(active);
      const key = JSON.stringify(target);
      if (restoreKey || key !== lastTarget.current) {
        lastTarget.current = key;
        onTargetChange(target);
      }
    }
  }, [source, selected, restoreKey]);
  return <div ref={ref} id="drawing" />;
}
