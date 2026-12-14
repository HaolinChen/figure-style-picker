// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import * as data from "../data";
import { useFileSync } from "./useFileSync";

const changed = { status: "changed", version: "v2" };
const doc = { ...data.sample, project: "new" };
const api = vi.fn<typeof data.api>(),
  apply = vi.fn(),
  external = vi.fn();
type Watch = Parameters<typeof useFileSync>[0];
let root: Root, sync: ReturnType<typeof useFileSync>;
function Probe(props: Watch) {
  sync = useFileSync(props);
  return null;
}
function draw(props: Partial<Watch> = {}) {
  act(() =>
    root.render(
      <Probe
        project="old"
        page={2}
        dirty={false}
        blocked={false}
        t={(en) => en}
        apply={apply}
        external={external}
        notify={vi.fn()}
        {...props}
      />,
    ),
  );
}
async function tick(ms: number) {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
  });
}
function deferred() {
  let resolve!: (value: unknown) => void;
  const promise = new Promise((done) => {
    resolve = done;
  });
  return { promise, resolve };
}
beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.spyOn(document, "hidden", "get").mockReturnValue(false);
  api.mockImplementation(async (action) =>
    action === "reload" ? doc : changed,
  );
  vi.spyOn(data, "api").mockImplementation(api);
  root = createRoot(document.createElement("div"));
  draw();
});
afterEach(() => {
  act(() => root.unmount());
  document.body.replaceChildren();
  vi.restoreAllMocks();
  vi.resetAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

it("pauses hidden tabs, forces a check on return, and stops when unbound", async () => {
  api.mockResolvedValue({ status: "same", version: "v1" });
  const hidden = vi.spyOn(document, "hidden", "get");
  await tick(3000);
  expect(api).toHaveBeenCalledWith("file-status", {
    project: "old",
    force: false,
  });
  hidden.mockReturnValue(true);
  document.dispatchEvent(new Event("visibilitychange"));
  await tick(9000);
  expect(api).toHaveBeenCalledTimes(1);
  hidden.mockReturnValue(false);
  document.dispatchEvent(new Event("visibilitychange"));
  await tick(0);
  expect(api).toHaveBeenLastCalledWith("file-status", {
    project: "old",
    force: true,
  });
  draw({ project: undefined });
  window.dispatchEvent(new Event("focus"));
  await tick(6000);
  expect(api).toHaveBeenCalledTimes(2);
});

it("restarts the 500 ms stability window for each different disk revision", async () => {
  api.mockResolvedValueOnce({ ...changed, version: "partial" });
  await tick(3500);
  expect(sync.status).toBe("updated");
  expect(api).toHaveBeenLastCalledWith("file-status", {
    project: "old",
    force: true,
  });
  await tick(499);
  expect(apply).not.toHaveBeenCalled();
  await tick(1);
  expect(api).toHaveBeenLastCalledWith("reload", {
    project: "old",
    version: "v2",
    page: 2,
  });
  expect(apply).toHaveBeenCalledExactlyOnceWith(doc, false);
});

it("defers a stable change through dragging, a modal, and an open color control", async () => {
  window.dispatchEvent(new Event("pointerdown"));
  await tick(3500);
  window.dispatchEvent(new Event("pointerup"));
  draw({ blocked: true });
  await tick(500);
  draw({ page: 3 });
  const input = document.body.appendChild(document.createElement("input"));
  input.type = "color";
  input.dispatchEvent(new Event("click"));
  await tick(750);
  input.dispatchEvent(new Event("input"));
  input.dispatchEvent(new Event("change"));
  await tick(250);
  expect(apply).not.toHaveBeenCalled();
  await tick(500);
  expect(api).toHaveBeenLastCalledWith("reload", {
    project: "old",
    version: "v2",
    page: 3,
  });
  expect(apply).toHaveBeenCalledExactlyOnceWith(doc, false);
});

it("honors edits made during a read, suppresses repeat prompts after Keep, and asks again on Save", async () => {
  const pending = deferred();
  api.mockResolvedValueOnce(changed).mockReturnValueOnce(pending.promise);
  await tick(3500);
  draw({ dirty: true });
  await act(async () => pending.resolve(changed));
  expect(sync.dialog).toBe(true);
  act(() => sync.keep());
  await tick(6000);
  expect(sync.status).toBe("conflict");
  expect(sync.dialog).toBe(false);
  sync.conflict();
  await tick(0);
  expect(sync.dialog).toBe(true);
  expect(apply).not.toHaveBeenCalled();
  const confirm = vi
    .spyOn(window, "confirm")
    .mockReturnValueOnce(false)
    .mockReturnValueOnce(true);
  act(() => sync.accept());
  expect(sync.dialog).toBe(true);
  await act(async () => sync.accept());
  expect(confirm).toHaveBeenCalledTimes(2);
  expect(apply).toHaveBeenCalledExactlyOnceWith(doc, true);
});

it("rechecks a write that raced parsing without flashing an error or applying the stale file", async () => {
  const newer = { ...changed, version: "v3" };
  api
    .mockResolvedValueOnce(changed)
    .mockResolvedValueOnce(changed)
    .mockRejectedValueOnce(new data.ApiError("unstable", "Busy"))
    .mockResolvedValueOnce(newer)
    .mockResolvedValueOnce(newer);
  await tick(3500);
  expect(sync.status).toBe("updated");
  expect(sync.detail).toBe("");
  await tick(999);
  expect(apply).not.toHaveBeenCalled();
  await tick(1);
  expect(api).toHaveBeenLastCalledWith("reload", {
    project: "old",
    version: "v3",
    page: 2,
  });
  expect(apply).toHaveBeenCalledExactlyOnceWith(doc, false);
});

it.each(["file-status", "reload"])(
  "ignores a late %s response from a retired session",
  async (action) => {
    const pending = deferred();
    api.mockImplementation(async (name) =>
      name === action ? pending.promise : changed,
    );
    await tick(3500);
    expect(api.mock.lastCall?.[0]).toBe(action);
    draw({ project: "other" });
    external.mockClear();
    await act(async () => pending.resolve(action === "reload" ? doc : changed));
    expect(sync.status).toBe("synced");
    expect(sync.reloading).toBe(false);
    expect(external).not.toHaveBeenCalled();
    expect(apply).not.toHaveBeenCalled();
  },
);
