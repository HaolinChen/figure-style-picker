import { useId, useLayoutEffect, useRef } from "react";
import {
  CheckCircle2,
  CircleDot,
  Copy,
  FileWarning,
  FolderOpen,
  Pencil,
  RefreshCw,
  TriangleAlert,
} from "lucide-react";
import type { T } from "./editor/files";
import "./file-sync.css";

export type SyncLabel =
  | "synced"
  | "unsaved"
  | "updated"
  | "conflict"
  | "unavailable";

type ButtonProps = { t: T; onClick: () => void };

export function FileStatus({
  t,
  status,
  detail,
  onClick,
}: ButtonProps & { status: SyncLabel; detail: string }) {
  const [Glyph, label] = (
    {
      synced: [CheckCircle2, t("Synced", "已同步")],
      unsaved: [CircleDot, t("Unsaved", "未保存")],
      updated: [RefreshCw, t("Updated on disk", "外部已更新")],
      conflict: [TriangleAlert, t("Conflict", "存在冲突")],
      unavailable: [FileWarning, t("File unavailable", "文件不可用")],
    } as const
  )[status];
  return (
    <button
      className="file-status"
      data-sync={status}
      title={detail || label}
      aria-description={detail || undefined}
      aria-live="polite"
      aria-atomic="true"
      onClick={onClick}
    >
      <Glyph aria-hidden />
      {label}
    </button>
  );
}

export function ReloadButton({
  t,
  disabled,
  onClick,
}: ButtonProps & { disabled: boolean }) {
  const label = t("Reload from disk", "从磁盘重新加载");
  return (
    <button
      data-action="reload"
      title={label + " (Ctrl+Shift+R)"}
      aria-keyshortcuts="Control+Shift+r Meta+Shift+r"
      aria-label={label}
      disabled={disabled}
      onClick={onClick}
    >
      <RefreshCw aria-hidden />
    </button>
  );
}

export function FileIssueNotice({
  t,
  detail,
  onRetry,
  onCopy,
}: {
  t: T;
  detail: string;
  onRetry: () => void;
  onCopy: () => void;
}) {
  return (
    <div className="file-issue">
      <p role="status">
        <FileWarning aria-hidden />
        {detail || t("File unavailable", "文件不可用")}
      </p>
      <div>
        <button data-action="sync-retry" onClick={onRetry}>
          {t("Retry", "重试")}
        </button>
        <button data-action="sync-copy" onClick={onCopy}>
          {t("Save current version as…", "另存当前版本")}
        </button>
      </div>
    </div>
  );
}

export function ConflictDialog({
  t,
  filename,
  onKeep,
  onCopy,
  onLoad,
}: {
  t: T;
  filename: string;
  onKeep: () => void;
  onCopy: () => void;
  onLoad: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const keep = useRef<HTMLButtonElement>(null);
  const title = useId();
  const description = useId();

  useLayoutEffect(() => {
    const previous = document.activeElement;
    const box = dialog.current!;
    box.showModal();
    keep.current?.focus();
    return () => {
      box.close();
      if (previous instanceof HTMLElement && previous.isConnected)
        previous.focus({ preventScroll: true });
    };
  }, []);

  return (
    <dialog
      className="file-conflict"
      ref={dialog}
      aria-modal="true"
      aria-labelledby={title}
      aria-describedby={description}
      onCancel={(event) => {
        event.preventDefault();
        onKeep();
      }}
      onKeyDown={(event) => {
        // The editor listens for Escape, save, undo and redo on window.
        event.stopPropagation();
        if (
          (event.ctrlKey || event.metaKey) &&
          (event.key.toLowerCase() === "s" ||
            (event.shiftKey && event.key.toLowerCase() === "r"))
        )
          event.preventDefault();
        if (event.key === "Escape") {
          event.preventDefault();
          onKeep();
        }
      }}
    >
      <h2 id={title}>
        <TriangleAlert aria-hidden />
        {t("File conflict", "文件存在冲突")}
      </h2>
      <p id={description}>
        <strong>{filename}</strong>
        {t(
          " changed on disk while you had unsaved edits. Save a copy to keep both versions. Loading the disk version will discard your unsaved edits.",
          " 已在外部更新，当前编辑尚未保存。另存可保留两个版本。加载磁盘版本将放弃未保存的修改。",
        )}
      </p>
      <div>
        <button
          ref={keep}
          className="primary"
          data-action="conflict-keep"
          onClick={onKeep}
        >
          <Pencil aria-hidden />
          {t("Keep editing", "继续编辑")}
        </button>
        <button
          className="outline"
          data-action="conflict-copy"
          onClick={onCopy}
        >
          <Copy aria-hidden />
          {t("Save current version as…", "另存当前版本")}
        </button>
        <button
          className="outline"
          data-action="conflict-load"
          onClick={onLoad}
        >
          <FolderOpen aria-hidden />
          {t("Load disk version", "加载磁盘版本")}
        </button>
      </div>
    </dialog>
  );
}
