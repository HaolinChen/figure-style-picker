import { useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  ArrowUpRight,
  FileImage,
  FolderOpen,
  GripVertical,
  History,
  LayoutTemplate,
  Presentation,
  UploadCloud,
  ChevronRight,
  FolderCog,
} from "lucide-react";
import { sample, uri } from "./data";
import { orderBySlide, reorder, type Format, type T } from "./editor/files";
import type { Figure } from "./editor/engine";

export function Home({
  t,
  recent,
  openFile,
  upload,
  clearRecent,
  openExamples,
  batch,
  connect,
}: {
  t: T;
  recent: string[];
  openFile: (path?: string) => void;
  upload: () => void;
  clearRecent: () => void;
  openExamples: (id?: string) => void;
  batch: () => void;
  connect: () => void;
}) {
  return (
    <main className="welcome">
      <section className="welcome-inner">
        <div className="intro">
          <h1>{t("Open a figure", "打开图稿")}</h1>
          <p>
            {t(
              "Style an SVG or a PowerPoint slide, then save an editable copy.",
              "调整 SVG 或 PowerPoint 页面样式，另存为可编辑的副本。",
            )}
          </p>
        </div>
        <div className="welcome-grid">
          <div className="drop-card">
            <button data-action="open-file" onClick={() => openFile()}>
              <span className="file-stack" aria-hidden="true">
                <FileImage />
                <Presentation />
              </span>
              <strong>
                {t("Drop an SVG or PPTX here", "将 SVG 或 PPTX 拖到这里")}
              </strong>
              <span className="primary button">
                <FolderOpen />
                {t("Open file", "打开文件")}
              </span>
            </button>
            <button
              className="link fallback"
              data-action="upload"
              onClick={upload}
            >
              <UploadCloud />
              {t("Choose in browser", "从浏览器选择")}
            </button>
          </div>
          <section className="recents">
            <div className="line">
              <h3>
                <History size={16} />
                {t("Recent files", "最近打开")}
              </h3>
              {!!recent.length && (
                <button
                  className="link"
                  data-action="clear-recent"
                  onClick={clearRecent}
                >
                  {t("Clear list", "清空列表")}
                </button>
              )}
            </div>
            {recent.length ? (
              <div className="recent-list">
                {recent.map((path) => {
                  const title = path.split(/[\\/]/).at(-1) || path;
                  const Icon = path.toLowerCase().endsWith(".pptx")
                    ? Presentation
                    : FileImage;
                  return (
                    <button
                      key={path}
                      data-action="recent"
                      onClick={() => openFile(path)}
                      title={path}
                    >
                      <Icon />
                      <span>
                        <strong>{title}</strong>
                        <small>{path}</small>
                      </span>
                      <ChevronRight />
                    </button>
                  );
                })}
              </div>
            ) : (
              <div className="empty-recent">
                <LayoutTemplate />
                <p>
                  {t(
                    "Recently opened files will appear here.",
                    "打开过的本地文件会出现在这里。",
                  )}
                </p>
              </div>
            )}
          </section>
        </div>
        <section className="sample-strip">
          <div className="line">
            <h3>{t("Explore the examples", "试用示例图")}</h3>
            <button
              className="link"
              data-action="open-examples"
              onClick={() => openExamples()}
            >
              {t("Open examples", "打开示例")}
              <ArrowUpRight />
            </button>
          </div>
          <div>
            {sample.figures.map((f, i) => (
              <button
                key={f.id}
                data-sample={f.id}
                onClick={() => openExamples(f.id)}
              >
                <img src={uri(f.svg)} alt="" />
                <span>
                  {t(
                    f.title,
                    ["系统架构图", "数据流水线", "任务状态图", "请求时序图"][i],
                  )}
                </span>
              </button>
            ))}
          </div>
        </section>
        <div className="line advanced">
          <button data-action="batch" onClick={batch}>
            <FolderCog />
            {t("Batch SVG projects", "批量管理 SVG 项目")}
          </button>
          <button onClick={connect}>
            {t("FigGenie setup", "连接 FigGenie")}
            <ChevronRight />
          </button>
        </div>
      </section>
    </main>
  );
}

export function FormatOptions({
  t,
  formats,
  selected,
  onSelect,
  dpi,
  density,
  whole,
  setWhole,
  multi,
  pptx,
  powerpoint,
}: {
  t: T;
  formats: Format[];
  selected: Format;
  onSelect: (f: Format) => void;
  dpi: number;
  density: (n: number) => void;
  whole: boolean;
  setWhole: (whole: boolean) => void;
  multi: boolean;
  pptx: boolean;
  powerpoint: boolean;
}) {
  return (
    <>
      <fieldset className="file-formats">
        <legend>{t("File format", "文件格式")}</legend>
        {formats.map((format) => (
          <label key={format} className={selected === format ? "active" : ""}>
            <input
              type="radio"
              value={format}
              name="format"
              checked={selected === format}
              onChange={() => onSelect(format)}
            />
            <strong>{format.toUpperCase()}</strong>
            <span>
              {
                {
                  svg: t("Editable vector", "可编辑矢量图"),
                  pptx: t("Editable slides", "可编辑幻灯片"),
                  png: t("Raster image", "位图"),
                  pdf: t("Print document", "打印文档"),
                }[format]
              }
            </span>
          </label>
        ))}
      </fieldset>
      {pptx && !powerpoint && (
        <p>
          {t(
            "PDF and PNG output require PowerPoint on Windows.",
            "导出 PDF 和 PNG 需要在 Windows 上安装 PowerPoint。",
          )}
        </p>
      )}
      {selected === "pptx" && multi && (
        <div className="segment">
          <button
            data-unit="page"
            className={!whole ? "chosen" : ""}
            onClick={() => setWhole(false)}
          >
            {t("Current slide", "当前页")}
          </button>
          <button
            data-unit="whole"
            className={whole ? "chosen" : ""}
            onClick={() => setWhole(true)}
          >
            {t("Whole deck", "整份演示文稿")}
          </button>
        </div>
      )}
      {selected === "png" && (
        <label className="pair">
          PNG DPI
          <input
            type="number"
            min="36"
            max="2400"
            step="1"
            value={dpi}
            onChange={(e) => density(+e.target.value)}
          />
        </label>
      )}
      <p>
        {t(
          "Choose the file name and location in the next dialog.",
          "在下一个对话框中选择文件名和保存位置。",
        )}
      </p>
    </>
  );
}

export function BatchOrder({
  figures,
  set,
  t,
}: {
  figures: Figure[];
  set: (next: Figure[]) => void;
  t: T;
}) {
  const [drag, grab] = useState<string | null>(null);
  const [over, hover] = useState<string | null>(null);
  const rows = orderBySlide(figures);
  function move(source: string, dest: string) {
    set(reorder(figures, source, dest));
    grab(null);
    hover(null);
  }
  return (
    <div className="batch-order">
      {rows.map((fig, i) => (
        <div
          className={"row" + (over === fig.id ? " over" : "")}
          key={fig.id}
          data-slide={fig.id}
          draggable
          onDragStart={(e) => {
            grab(fig.id);
            e.dataTransfer.setData("text/plain", fig.id);
            e.dataTransfer.effectAllowed = "move";
          }}
          onDragOver={(e) => {
            if (drag) {
              e.preventDefault();
              hover(fig.id);
            }
          }}
          onDrop={(e) => {
            if (drag) {
              e.preventDefault();
              move(drag, fig.id);
            }
          }}
          onDragEnd={() => {
            grab(null);
            hover(null);
          }}
        >
          <GripVertical size={16} />
          <small>{i + 1}</small>
          <input
            aria-label={t("Figure title", "插图标题") + " " + (i + 1)}
            value={fig.title}
            onChange={(e) =>
              set(
                figures.map((f) =>
                  f.id === fig.id ? { ...f, title: e.target.value } : f,
                ),
              )
            }
          />
          <button
            disabled={!i}
            title={t("Move up", "上移")}
            onClick={() => move(fig.id, rows[i - 1].id)}
          >
            <ArrowUp />
          </button>
          <button
            disabled={i === rows.length - 1}
            title={t("Move down", "下移")}
            onClick={() => move(fig.id, rows[i + 1].id)}
          >
            <ArrowDown />
          </button>
        </div>
      ))}
    </div>
  );
}
