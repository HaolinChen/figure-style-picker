import { useLayoutEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { api, ApiError } from "../data";
import type { SyncLabel } from "../FileSyncUI";
import type { T, Workspace } from "./files";

type Check = { status: "same" | "changed"; version: string };
type Watch = {
  project?: string;
  page: number;
  dirty: boolean;
  blocked: boolean;
  t: T;
  apply: (doc: Workspace, manual: boolean) => void;
  notify: (message: string) => void;
  external: () => void;
};

type Disk = { version?: string; issue?: string; dialog?: boolean };
type Intent = "poll" | "force" | "manual" | "save";
const POLL = 3000;
const QUIET = 500;

function describeIssue(code: string, t: T) {
  switch (code) {
    case "missing":
      return t(
        "The file was moved or deleted. Reopen it or save a copy.",
        "文件已移动或删除，请重新打开或另存当前版本。",
      );
    case "invalid":
      return t(
        "Cannot read the new version. Your current view is preserved.",
        "新版文件无法解析，已保留当前画面。",
      );
    case "locked":
      return t(
        "The file is busy or inaccessible. Retrying automatically.",
        "文件被占用或暂时无法访问，正在自动重试。",
      );
    case "stale":
      return t(
        "The active file changed. Reopen it in this window.",
        "文件会话已变更，请在此窗口重新打开。",
      );
    default:
      return t(
        "Cannot read the file yet. Retrying automatically.",
        "暂时无法读取文件，正在自动重试。",
      );
  }
}

// Keep one watcher per backend session. A successful write, Save As, open or
// reload rotates the token and retires all pending reads from the old watcher.
export function useFileSync(options: Watch) {
  const current = useRef(options);
  const [disk, setDisk] = useState<Disk>({});
  const [reloading, setReloading] = useState(false);
  const commands = useRef<{
    request: (intent: Intent) => void;
    accept: () => void;
    keep: () => void;
  } | null>(null);
  const { project, t, dirty } = options;
  useLayoutEffect(() => {
    current.current = options;
  });
  useLayoutEffect(() => {
    setDisk({});
    setReloading(false);
    if (!project) return;
    let live = true,
      checking = false,
      modal = false,
      reloadingNow = false;
    let timer: number | undefined, next: Intent | undefined;
    let candidate = "",
      stable = "",
      firstSeen = 0,
      failureCount = 0,
      invalid = "";
    const prompted = new Set<string>();
    let pointer = false,
      activeControl = false,
      quietUntil = 0;
    const idle = () =>
      live &&
      !document.hidden &&
      !current.current.blocked &&
      !pointer &&
      !activeControl &&
      !modal &&
      Date.now() >= quietUntil;
    const schedule = (ms: number) => {
      window.clearTimeout(timer);
      if (live && !document.hidden && !modal)
        timer = window.setTimeout(run, ms);
    };
    function request(intent: Intent) {
      if (!live || modal || reloadingNow) return;
      if (
        !next ||
        next === "poll" ||
        intent === "save" ||
        (intent === "manual" && next !== "save")
      )
        next = intent;
      if (!checking) schedule(0);
    }
    function problem(e: unknown) {
      if (!live) return;
      const code = e instanceof ApiError ? e.code : "unknown";
      if (code === "invalid") invalid = stable;
      stable = candidate = "";
      if (++failureCount >= 2 || code === "invalid" || code === "stale")
        setDisk({ issue: code });
    }
    function keep() {
      modal = false;
      setDisk({ version: stable });
      schedule(POLL);
    }
    function showConflict() {
      prompted.add(stable);
      modal = true;
      setDisk({ version: stable, dialog: true });
    }
    async function replace(manual: boolean) {
      // The server switches sessions only after parsing the verified revision.
      // Freeze the editor before sending that request, never during status I/O.
      reloadingNow = true;
      modal = false;
      flushSync(() => {
        setDisk({ version: stable });
        setReloading(true);
      });
      try {
        const doc: Workspace = await api("reload", {
          project,
          version: stable,
          page: current.current.page,
        });
        if (live) current.current.apply(doc, manual);
      } catch (e) {
        if (live) {
          problem(e);
          // A conflict action runs outside run(). For automatic loads the
          // polling loop owns the timer, including this short retry.
          if (!checking) schedule(QUIET);
        }
      } finally {
        reloadingNow = false;
        if (live) setReloading(false);
      }
    }
    function accept() {
      if (!live || reloadingNow || !modal) return;
      if (
        !window.confirm(
          current.current.t(
            "Discard all unsaved changes in Picker and load the disk version?",
            "确认放弃 Picker 中所有未保存的修改并加载磁盘版本吗？",
          ),
        )
      )
        return;
      void replace(true);
    }
    async function run() {
      if (!live || document.hidden || checking || modal || reloadingNow) return;
      const intent = next || "poll";
      next = undefined;
      checking = true;
      let wait = POLL;
      try {
        const result: Check = await api("file-status", {
          project,
          force: intent !== "poll" || !!candidate || failureCount > 0,
        });
        if (!live) return;
        failureCount = 0;
        if (result.status === "same") {
          stable = candidate = invalid = "";
          setDisk((old) => (old.version || old.issue ? {} : old));
          if (intent === "manual")
            current.current.notify(
              current.current.t("No changes on disk.", "磁盘文件没有变化。"),
            );
          return;
        }
        current.current.external();
        if (result.version === invalid && intent === "poll") return;
        invalid = "";
        // Require two matching content reads at least 500 ms apart. A new
        // revision starts its own interval even during a burst of writes.
        if (stable !== result.version) {
          if (candidate !== result.version) {
            stable = "";
            candidate = result.version;
            firstSeen = Date.now();
            setDisk({ version: candidate });
          }
          const remaining = QUIET - (Date.now() - firstSeen);
          if (remaining > 0) {
            if (!next) next = intent;
            wait = remaining;
            return;
          }
          stable = result.version;
          candidate = "";
          setDisk({ version: stable });
        }
        if (!idle()) {
          if (!next) next = intent;
          wait = QUIET;
          return;
        }
        if (current.current.dirty) {
          if (intent === "save" || intent === "manual" || !prompted.has(stable))
            showConflict();
          return;
        }
        await replace(intent === "manual");
        if (failureCount === 1) wait = QUIET;
      } catch (e) {
        problem(e);
        if (failureCount === 1) wait = QUIET;
      } finally {
        checking = false;
        if (live && !reloadingNow) schedule(next && next !== intent ? 0 : wait);
      }
    }
    commands.current = { request, accept, keep };
    const resume = () => request("force");
    const visibility = () => {
      if (document.hidden) window.clearTimeout(timer);
      else resume();
    };
    const press = () => {
      pointer = true;
      // A cancelled native picker may not emit "change". The next click
      // back in the page proves it is no longer holding the interaction.
      activeControl = false;
    };
    const release = () => {
      pointer = false;
    };
    const editing = (event: Event) => {
      if (
        event.target instanceof HTMLInputElement ||
        event.target instanceof HTMLSelectElement
      )
        quietUntil = Date.now() + QUIET;
    };
    const control = (event: Event) => {
      // Native color popovers can stay open after the initial pointer-up.
      if (
        event.target instanceof HTMLInputElement &&
        event.target.type === "color"
      )
        activeControl = event.type === "click";
    };
    window.addEventListener("focus", resume);
    document.addEventListener("visibilitychange", visibility);
    window.addEventListener("pointerdown", press, true);
    window.addEventListener("pointerup", release, true);
    window.addEventListener("pointercancel", release, true);
    window.addEventListener("blur", release);
    document.addEventListener("input", editing, true);
    document.addEventListener("click", control, true);
    document.addEventListener("change", control, true);
    document.addEventListener("focusout", control, true);
    schedule(POLL);
    return () => {
      live = false;
      commands.current = null;
      window.clearTimeout(timer);
      window.removeEventListener("focus", resume);
      document.removeEventListener("visibilitychange", visibility);
      window.removeEventListener("pointerdown", press, true);
      window.removeEventListener("pointerup", release, true);
      window.removeEventListener("pointercancel", release, true);
      window.removeEventListener("blur", release);
      document.removeEventListener("input", editing, true);
      document.removeEventListener("click", control, true);
      document.removeEventListener("change", control, true);
      document.removeEventListener("focusout", control, true);
    };
  }, [project]);

  const status: SyncLabel = disk.issue
    ? "unavailable"
    : disk.version
      ? dirty
        ? "conflict"
        : "updated"
      : dirty
        ? "unsaved"
        : "synced";
  return {
    status,
    detail: disk.issue ? describeIssue(disk.issue, t) : "",
    dialog: !!disk.dialog,
    reloading,
    manual: () => commands.current?.request("manual"),
    conflict: () => commands.current?.request("save"),
    accept: () => commands.current?.accept(),
    keep: () => commands.current?.keep(),
  };
}
