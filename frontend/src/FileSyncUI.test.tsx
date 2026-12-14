// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  ConflictDialog,
  FileIssueNotice,
  FileStatus,
  ReloadButton,
  type SyncLabel,
} from "./FileSyncUI";

const zh = (_en: string, text: string) => text;
const en = (text: string) => text;
const labels: [SyncLabel, string][] = [
  ["synced", "已同步"],
  ["unsaved", "未保存"],
  ["updated", "外部已更新"],
  ["conflict", "存在冲突"],
  ["unavailable", "文件不可用"],
];

describe("file sync controls", () => {
  let root: Root;
  let host: HTMLDivElement;
  const action = (name: string) =>
    host.querySelector<HTMLButtonElement>('[data-action="' + name + '"]')!;
  beforeEach(() => {
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    host = document.createElement("div");
    document.body.appendChild(host);
    root = createRoot(host);
  });
  afterEach(() => {
    act(() => root.unmount());
    host.remove();
    vi.unstubAllGlobals();
  });

  it("presents every label with its file detail and an actionable status", () => {
    const click = vi.fn();
    for (const [status, label] of labels) {
      act(() =>
        root.render(
          <FileStatus
            t={zh}
            status={status}
            detail="当前文件"
            onClick={click}
          />,
        ),
      );
      const indicator = host.querySelector("button")!;
      expect(indicator.dataset.sync).toBe(status);
      expect(indicator.textContent).toBe(label);
      expect(indicator.title).toBe("当前文件");
      indicator.click();
    }
    expect(click).toHaveBeenCalledTimes(labels.length);
  });

  it("makes the unavailable reason visible and distinguishes retry from saving a copy", () => {
    const retry = vi.fn(),
      copy = vi.fn();
    act(() =>
      root.render(
        <>
          <ReloadButton t={en} disabled onClick={retry} />
          <FileIssueNotice
            t={en}
            detail="The file was moved."
            onRetry={retry}
            onCopy={copy}
          />
        </>,
      ),
    );
    expect(host.querySelector("[role=status]")?.textContent).toBe(
      "The file was moved.",
    );
    expect(action("reload").getAttribute("aria-label")).toBe(
      "Reload from disk",
    );
    action("reload").click();
    expect(retry).not.toHaveBeenCalled();
    action("sync-retry").click();
    action("sync-copy").click();
    expect(retry).toHaveBeenCalledOnce();
    expect(copy).toHaveBeenCalledOnce();
  });

  it("focuses Keep, confines shortcuts and returns focus after dismissal", () => {
    // jsdom does not implement the native dialog top layer.
    const proto = HTMLDialogElement.prototype;
    const showModal = proto.showModal,
      close = proto.close;
    proto.showModal = function () {
      this.open = true;
    };
    proto.close = function () {
      this.open = false;
    };
    const editor = document.createElement("button");
    const globalKey = vi.fn();
    const onKeep = vi.fn(),
      onCopy = vi.fn(),
      onLoad = vi.fn();
    document.body.appendChild(editor);
    editor.focus();
    window.addEventListener("keydown", globalKey);
    try {
      act(() =>
        root.render(
          <ConflictDialog
            t={zh}
            filename="图稿.pptx"
            onKeep={onKeep}
            onCopy={onCopy}
            onLoad={onLoad}
          />,
        ),
      );
      const dialog = host.querySelector("dialog")!;
      expect(dialog.open).toBe(true);
      expect(document.activeElement).toBe(action("conflict-keep"));
      expect(dialog.textContent).toContain("图稿.pptx");
      action("conflict-keep").dispatchEvent(
        new KeyboardEvent("keydown", { key: "Escape", bubbles: true }),
      );
      expect(onKeep).toHaveBeenCalledOnce();
      expect(globalKey).not.toHaveBeenCalled();
      expect(onLoad).not.toHaveBeenCalled();
      action("conflict-copy").click();
      expect(onCopy).toHaveBeenCalledOnce();
      action("conflict-load").click();
      expect(onLoad).toHaveBeenCalledOnce();
      act(() => root.render(null));
      expect(document.activeElement).toBe(editor);
    } finally {
      window.removeEventListener("keydown", globalKey);
      editor.remove();
      proto.showModal = showModal;
      proto.close = close;
    }
  });
});
