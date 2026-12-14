import type { Sheet, Style } from "./engine";

// An inserted SVG icon is content. Resetting appearance leaves it in place.
function customized(style?: Style) {
  return (
    !!style &&
    Object.entries(style).some(
      ([key, value]) => key !== "icon" && value !== undefined,
    )
  );
}

export function hasOverrides(state: Sheet, id: string, key?: string): boolean {
  const page = state.nodes?.[id];
  if (!page) return false;
  return key === undefined
    ? Object.values(page).some(customized)
    : customized(page[key]);
}

export function resetOverrides(state: Sheet, id: string, key?: string): Sheet {
  if (!hasOverrides(state, id, key)) return state;
  const page = { ...state.nodes?.[id] };
  for (const k of key === undefined ? Object.keys(page) : [key]) {
    const { icon } = page[k];
    if (icon) page[k] = { icon };
    else delete page[k];
  }
  return { ...state, nodes: { ...state.nodes, [id]: page } };
}
