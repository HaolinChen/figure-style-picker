import { useEffect, useMemo, useState, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Undo2,
  Redo2,
  Minus,
  Plus,
  Maximize,
  PanelRight,
  Download,
  Save,
  FolderOpen,
  Shapes,
  Palette,
  BookOpen,
  Layers,
  Check,
  X,
  ArrowUpRight,
  RefreshCw,
  Copy,
  ChevronDown,
  Star,
  Monitor,
  Home as HomeIcon,
  PanelLeft,
  Files,
  FileCheck2,
  UploadCloud,
  ChevronLeft,
  ChevronRight,
  RotateCcw,
  FileUp,
  ArrowLeftRight,
} from "lucide-react";
import logo from "./logo.svg";
import {
  base,
  effective,
  themes,
  names,
  render,
  type Sheet,
  type Style,
  type Project,
  type Icon,
} from "./editor/engine";
import { Canvas, type Target } from "./editor/Canvas";
import {
  api,
  sample,
  uri,
  demo,
  download,
  styleOnly,
  remember,
  put,
  upstream,
  repo,
  presetZH,
  presets,
  type Library,
  type Item,
} from "./data";
import { Elements, Palettes, fetchSVG, Swatches } from "./Library";
import { Home, BatchOrder, FormatOptions } from "./FileUI";
import {
  type Workspace,
  type Format,
  fileStyle,
  diagramRatio,
  validDpi,
  outputTypes,
  dirtyPages,
  savedPage,
  pageOf,
  readDiagram,
} from "./editor/files";
import "./style.css";
import "./files.css";

const start: Library = { connected: false, palettes: [], symbols: [] };
const svgOf = (svg: string, sheet: Sheet, id: string, interactive = false) => {
  try {
    return render(svg, sheet, id, interactive);
  } catch {
    return "";
  }
};
const langs = ["EN", "中文"];
function App() {
  const [language, lang] = useState(() =>
    remember("lang", navigator.language.startsWith("zh") ? 1 : 0),
  );
  const t = (a: string, b: string) => (language ? b : a);
  const [project, setProject] = useState<Workspace>(
    demo
      ? sample
      : {
          version: 1,
          mode: "home",
          title: "",
          figures: [],
          state: {},
          warnings: [],
        },
  );
  const [recent, setRecent] = useState<string[]>([]),
    [dragging, setDragging] = useState(false);
  const [side, setSide] = useState(true),
    [independent, setIndependent] = useState(true);
  const [proof, setProof] = useState(""),
    [format, setFormat] = useState<Format>("svg"),
    [whole, setWhole] = useState(false);
  const [baseline, setBaseline] = useState<Sheet>({});
  const browserInput = useRef<HTMLInputElement>(null);
  const [snapshot, setSnapshot] = useState(false);
  const home = project.mode === "home",
    pptx = project.mode === "pptx",
    single = pptx || project.mode === "svg",
    batch = !demo && !single && !home,
    multi = pptx && project.figures.length > 1;
  const hasSidebar = multi || !single,
    showsSidebar = hasSidebar && side;
  const nativeFormat: Format = pptx ? "pptx" : "svg";
  const modified = useMemo(
    () => (single ? dirtyPages(project.state, baseline, project.figures) : []),
    [project.state, baseline, project.figures, single],
  );
  const [ready, enable] = useState(demo),
    [index, select] = useState(0),
    [scope, setScope] = useState(0);
  const [selected, pick] = useState<Target | null>(null),
    [zoom, scale] = useState(1);
  const [compare, toggle] = useState(false),
    [popup, show] = useState(""),
    [note, tell] = useState("");
  const [error, fail] = useState(""),
    [working, setBusy] = useState(false),
    [dirty, mark] = useState(false);
  const [lib, catalog] = useState(start),
    [undo, past] = useState<Sheet[]>([]),
    [redo, future] = useState<Sheet[]>([]);
  const [saved, saveStyle] = useState<Record<string, Style>>({});
  const [label, name] = useState(""),
    [path, folder] = useState(""),
    [origin, src] = useState("");
  const [formats, output] = useState(["svg", "pdf", "png"]),
    [dpi, density] = useState(300);
  const [ids, list] = useState<string[]>([]),
    [receipt, report] = useState<{
      files: string[];
      version: string;
      warnings: string[];
    }>();
  const [inspect, inspectSet] = useState(true);
  const unsaved = single ? !!modified.length : dirty;
  const fig = project.figures[index],
    state = project.state,
    id = fig?.id || "",
    key = selected?.key;
  const focus = scope === 2 ? key : undefined;
  const can = selected?.capabilities || {
    fill: true,
    text: true,
    stroke: true,
    dashed: true,
    arrow: true,
    corners: true,
  };
  const canInsert =
    !!selected &&
    !pptx &&
    can.fill &&
    selected.width >= 10 &&
    selected.height >= 10;
  const value =
    scope === 0
      ? state.global || {}
      : scope === 1
        ? state.figures?.[id] || {}
        : state.nodes?.[id]?.[key || ""] || {};
  const props = fileStyle(
    scope === 0 ? effective(state, "") : effective(state, id, focus),
    pptx,
  );
  const icon = focus ? props.icon : undefined;
  const colors = props.colors || base;
  const translated = language ? presetZH : presets;
  const ratio = useMemo(
    () => (single && fig ? diagramRatio(fig.svg) : 0),
    [single, fig],
  );
  const frameWidth = ratio
    ? `min(${91 * zoom}%, calc((100cqh - 72px) * ${ratio * zoom}))`
    : 91 * zoom + "%";
  const visual = useMemo(
    () => (fig ? (compare ? fig.svg : svgOf(fig.svg, state, id, true)) : ""),
    [fig, state, id, compare],
  );
  const preview = useMemo(
    () =>
      showsSidebar
        ? project.figures.map((f) => uri(svgOf(f.svg, state, f.id)))
        : [],
    [project.figures, state, showsSidebar],
  );
  const links = [
    ["elements", Shapes, t("Elements", "图元库")],
    ["colors", Palette, t("Palettes", "配色卡")],
    ["gallery", BookOpen, t("Gallery", "版式示例")],
    ["presets", Layers, t("Presets", "我的样式")],
  ] as const;
  const hasChanges = () =>
    !unsaved || confirm(t("Discard unsaved changes?", "放弃未保存的修改？"));
  function clear() {
    show("");
    fail("");
    report(undefined);
  }
  function message(s: string) {
    tell(s);
    setTimeout(
      () => tell((previous) => (previous === s ? "" : previous)),
      3400,
    );
  }
  async function busy(fn: () => Promise<void>) {
    setBusy(true);
    fail("");
    try {
      await fn();
    } catch (e) {
      fail(String(e instanceof Error ? e.message : e));
    } finally {
      setBusy(false);
    }
  }
  function target(v: Target | null) {
    pick(v);
    setScope(v ? 2 : single ? 1 : 0);
    if (v)
      setTimeout(() => document.querySelector(".props")?.scrollTo(0, 0), 0);
  }
  function go(i: number) {
    select(i);
    target(null);
    scale(1);
    toggle(false);
  }
  function load(doc: Workspace, readFromBrowser = false) {
    setProject(doc);
    setBaseline(doc.state);
    setSnapshot(readFromBrowser);
    mark(false);
    past([]);
    future([]);
    go(pageOf(doc));
    setScope(doc.mode === "svg" || doc.mode === "pptx" ? 1 : 0);
    setSide(true);
    inspectSet(true);
    setWhole(false);
    setProof("");
    tell("");
    clear();
    enable(true);
    if (doc.warnings.length) fail(doc.warnings.join("\n"));
  }
  async function refreshRecent(clear = false) {
    setRecent((await api("recent", { clear })).paths);
  }
  useEffect(() => {
    if (!demo)
      busy(async () => {
        const doc = await api("load");
        load(doc);
        if (doc.mode === "home") await refreshRecent();
        saveStyle(await api("preferences"));
        catalog(await api("library"));
      });
  }, []);
  function chooseFile(path?: string, file?: File) {
    if (demo || working || !hasChanges()) return;
    busy(async () => {
      const input = file ? await readDiagram(file, t) : path ? { path } : {};
      const doc = await api("file", input);
      if (!doc.cancelled) load(doc, !!file);
    });
  }
  function dropped(files: FileList) {
    if (files.length !== 1) {
      fail(
        t(
          "Open one SVG or PPTX at a time.",
          "每次请打开一个 SVG 或 PPTX 文件。",
        ),
      );
      return;
    }
    chooseFile(undefined, files[0]);
  }
  useEffect(() => {
    function drag(e: DragEvent) {
      if (!e.dataTransfer?.types.includes("Files")) return;
      e.preventDefault();
      const enabled = !demo && !working && !popup;
      e.dataTransfer.dropEffect = enabled ? "copy" : "none";
      if (e.type === "drop") {
        setDragging(false);
        if (enabled) dropped(e.dataTransfer.files);
      } else if (enabled) setDragging(true);
    }
    function leave(e: DragEvent) {
      if (!e.relatedTarget) setDragging(false);
    }
    window.addEventListener("dragover", drag);
    window.addEventListener("drop", drag);
    window.addEventListener("dragleave", leave);
    return () => {
      window.removeEventListener("dragover", drag);
      window.removeEventListener("drop", drag);
      window.removeEventListener("dragleave", leave);
    };
  });
  function returnHome() {
    if (!hasChanges()) return;
    busy(async () => {
      load(await api("home"));
      await refreshRecent();
    });
  }
  function examples(id?: string) {
    busy(async () => {
      const doc: Workspace = await api("sample");
      load(doc);
      if (id)
        go(
          Math.max(
            0,
            doc.figures.findIndex((f) => f.id === id),
          ),
        );
    });
  }
  useEffect(() => {
    document.documentElement.lang = language ? "zh-CN" : "en";
    put("lang", language);
  }, [language]);
  useEffect(() => {
    if (!unsaved || demo) return;
    const before = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = true;
    };
    window.addEventListener("beforeunload", before);
    return () => window.removeEventListener("beforeunload", before);
  }, [unsaved]);
  const payload = () => ({
    project: project.project,
    data: {
      title: project.title,
      figures: project.figures.map(({ id, order, title, sha256 }) => ({
        id,
        order,
        title,
        sha256,
      })),
      state,
    },
  });
  function write(chosen: Format = nativeFormat, all = false) {
    if (!single || !fig || working) return;
    busy(async () => {
      const stored = await api("write", {
        ...payload(),
        format: chosen,
        whole: all && chosen === "pptx",
        page: index + 1,
        dpi: chosen === "png" ? dpi : 300,
      });
      if (stored.cancelled) return;
      clear();
      if (chosen === nativeFormat)
        setBaseline(all || !multi ? state : savedPage(baseline, state, id));
      message(t("Saved to ", "已保存到 ") + stored.path);
      if (stored.warnings?.length) fail(stored.warnings.join("\n"));
    });
  }
  function nativeProof() {
    busy(async () => {
      const result = await api("proof", { ...payload(), page: index + 1 });
      setProof(result.image);
      open("proof");
    });
  }
  function save() {
    if (home || working) return;
    if (single) {
      write();
      return;
    }
    busy(async () => {
      await api("save", payload());
      mark(false);
      message(t("Project saved", "项目已保存"));
    });
  }
  function change(s: Sheet) {
    past([...undo.slice(-39), state]);
    future([]);
    setProject({ ...project, state: s });
    mark(true);
    toggle(false);
  }
  function step(reverse = false) {
    const from = reverse ? redo : undo;
    if (!from.length) return;
    past(reverse ? [...undo, state] : undo.slice(0, -1));
    future(reverse ? redo.slice(0, -1) : [...redo, state]);
    setProject({ ...project, state: from.at(-1)! });
    mark(true);
    toggle(false);
  }
  useEffect(() => {
    const keydown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        if (popup) clear();
        else target(null);
      }
      if (
        (e.ctrlKey || e.metaKey) &&
        !popup &&
        !(e.target instanceof HTMLInputElement)
      ) {
        if (e.key.toLowerCase() === "z") {
          e.preventDefault();
          step(e.shiftKey);
        }
        if (e.key === "s" && !demo) {
          e.preventDefault();
          save();
        }
      }
    };
    window.addEventListener("keydown", keydown);
    return () => window.removeEventListener("keydown", keydown);
  });
  function update(data: Style, replace = false) {
    data = fileStyle(data, pptx);
    const next = replace ? data : { ...value, ...data };
    if (focus)
      change({
        ...state,
        nodes: {
          ...state.nodes,
          [id]: { ...state.nodes?.[id], [focus]: next },
        },
      });
    else if (scope === 1)
      change({ ...state, figures: { ...state.figures, [id]: next } });
    else change({ ...state, global: next });
  }
  function usePreset(k: string) {
    const old = icon ? { icon } : {};
    if (k === "original" && single) {
      update(old, true);
      return;
    }
    update(
      {
        preset: k,
        ...themes[k],
        ...old,
        ...(k === "original" && scope !== 0
          ? { colors: base, corner: 4, width: 1, arrow: "solid" }
          : {}),
      },
      true,
    );
  }
  function center(size: number) {
    const b = selected!;
    return {
      x: b.x + Math.max(1, Math.min(6, b.width * 0.03)),
      y: b.y + (b.height - size) / 2,
    };
  }
  function insert(item: Item) {
    if (!selected || !canInsert || item.provenance === "corpus") return;
    busy(async () => {
      const size = Math.max(
        4,
        Math.min(18, selected.height * 0.4, selected.width * 0.14),
      );
      const svg = await fetchSVG(item);
      const b = {
        id: item.id,
        svg,
        size,
        ...center(size),
        color: props.ink || colors[0],
      };
      const current = state.nodes?.[id]?.[selected.key] || {};
      change({
        ...state,
        nodes: {
          ...state.nodes,
          [id]: {
            ...state.nodes?.[id],
            [selected.key]: { ...current, icon: b },
          },
        },
      });
      setScope(2);
      clear();
    });
  }
  function move(next: Icon) {
    update({ icon: next });
  }
  function open(mode: string) {
    if (mode === "export") {
      setWhole(false);
      setFormat(pptx && !project.powerpoint ? "pptx" : "pdf");
      setIndependent(true);
    }
    clear();
    show(mode);
    if (mode === "export") {
      list(project.figures.map((f) => f.id));
      output(
        lib.connected ? ["svg", "pdf", "png", "pptx"] : ["svg", "pdf", "png"],
      );
    }
  }
  function swap(i: number) {
    setScope(i);
    if (i !== 2) pick(null);
    toggle(false);
  }
  function adjust(
    title: string,
    slider: keyof Style,
    min: number,
    max: number,
    step: number,
    def: number,
  ) {
    const v = Number(props[slider] ?? def);
    return (
      <label className="range">
        <span>{title}</span>
        <input
          type="range"
          min={min}
          max={max}
          step={step}
          value={Math.max(min, v)}
          onChange={(e) => update({ [slider]: +e.target.value })}
        />
        <output>{+v.toFixed(2)}</output>
      </label>
    );
  }
  function fileField(title: string, val: string, set: (s: string) => void) {
    return (
      <label className="file">
        {title}
        <span className="row">
          <input value={val} onChange={(e) => set(e.target.value)} />
          <button
            className="outline"
            onClick={() =>
              busy(async () => {
                const v = await api("browse");
                if (v.path) set(v.path);
              })
            }
          >
            <FolderOpen />
            {t("Browse", "浏览")}
          </button>
        </span>
      </label>
    );
  }
  function sync() {
    busy(async () => {
      const doc = await api("sync", { project: project.project });
      doc.state = state;
      doc.figures = doc.figures.map((f: Project["figures"][number]) => {
        const orig = project.figures.find((x) => x.id === f.id);
        return orig ? { ...f, title: orig.title, order: orig.order } : f;
      });
      load(doc);
      mark(dirty);
      message(t("Sources synced", "已同步图源"));
    });
  }
  const selectedName = selected?.label || "";
  const dirtyUI = (d: Project) => {
    setProject({ ...project, ...d });
    mark(true);
  };
  const title =
    links.find((i) => i[0] === popup)?.[2] ||
    (
      {
        project: t("Batch SVG project", "批量 SVG 项目"),
        proof: t("PowerPoint preview", "PowerPoint 实际预览"),
        export: single
          ? t("Export file", "导出文件")
          : t("Export figures", "导出图片"),
        connect: t("FigGenie integration", "FigGenie 适配"),
      } as Record<string, string>
    )[popup];
  return (
    <>
      {!demo && (
        <input
          type="file"
          data-action="file-input"
          accept=".svg,.pptx"
          hidden
          ref={browserInput}
          onChange={(e) => {
            if (e.target.files?.length) dropped(e.target.files);
            e.target.value = "";
          }}
        />
      )}
      {dragging && (
        <div className="drop-scrim">
          <span>
            <UploadCloud />
            {t("Drop to open one figure", "松开以打开一张图")}
          </span>
        </div>
      )}
      <header className={home ? "homebar" : "editorbar"}>
        <div className="brand">
          <img src={logo} alt="" />
          {home || demo ? (
            "Figure Style Picker"
          ) : (
            <button
              title={t("Home", "首页")}
              data-action="home"
              onClick={returnHome}
            >
              <HomeIcon />
              {t("Home", "首页")}
            </button>
          )}
        </div>
        {!home && (
          <nav>
            {!demo && (
              <button
                data-action="open-file"
                onClick={() => chooseFile()}
                title={t("Open an SVG or PPTX file", "打开 SVG 或 PPTX 文件")}
              >
                <FolderOpen />
                {t("Open", "打开")}
              </button>
            )}
            {batch && (
              <button data-action="batch" onClick={() => open("project")}>
                <Files />
                {t("Project", "项目")}
              </button>
            )}
            {links
              .filter(([k]) => !pptx || k !== "elements")
              .map(([k, I, title]) => (
                <button data-nav={k} key={k} onClick={() => open(k)}>
                  <I />
                  {title}
                </button>
              ))}
          </nav>
        )}
        <div className="row actions">
          <button
            title="English / 中文"
            className="language"
            onClick={() => lang(1 - language)}
          >
            {langs[1 - language]}
          </button>
          {home ? (
            <a
              className="link"
              href={
                repo +
                (language ? "/blob/main/README.zh-CN.md" : "#quick-start")
              }
              target="_blank"
              rel="noreferrer"
            >
              {t("User guide", "使用指南")} ↗
            </a>
          ) : demo ? (
            <>
              <a
                className="upstream-link"
                href={upstream}
                target="_blank"
                rel="noreferrer"
              >
                FigGenie ↗
              </a>
              <a
                className="button primary"
                data-action="local"
                href={
                  repo +
                  (language
                    ? "/blob/main/README.zh-CN.md#快速开始"
                    : "#quick-start")
                }
                target="_blank"
                rel="noreferrer"
              >
                {t("Get local version", "获取本地版")} <ArrowUpRight />
              </a>
            </>
          ) : (
            <>
              {single ? (
                <>
                  <button
                    className="outline"
                    disabled={!fig || !ready}
                    data-action="save-as"
                    onClick={() => write()}
                    title={
                      multi
                        ? t(
                            "Save the current slide as a standalone PowerPoint file",
                            "将当前页另存为独立的演示文稿",
                          )
                        : t("Save an editable copy", "另存可编辑副本")
                    }
                  >
                    <Save />
                    {multi
                      ? t("Save slide as", "当前页另存为")
                      : t("Save as", "另存为")}
                  </button>
                  {multi && (
                    <button
                      className="outline"
                      data-action="save-deck"
                      onClick={() => write("pptx", true)}
                    >
                      <Files />
                      {t("Save deck as", "整份另存为")}
                    </button>
                  )}
                </>
              ) : (
                <button
                  data-action="save"
                  disabled={!ready}
                  className="outline"
                  onClick={save}
                >
                  <Save />
                  {t("Save", "保存")}
                  {dirty ? " •" : ""}
                </button>
              )}
              <button
                className="primary"
                disabled={!fig || !ready}
                data-action="export"
                onClick={() => open("export")}
              >
                <Download />
                {t("Export", "导出")}
              </button>
            </>
          )}
        </div>
      </header>
      {home ? (
        <Home
          t={t}
          recent={recent}
          openFile={chooseFile}
          upload={() => browserInput.current?.click()}
          openExamples={examples}
          clearRecent={() => busy(() => refreshRecent(true))}
          batch={() => open("project")}
          connect={() => open("connect")}
        />
      ) : (
        <main
          className={[
            inspect ? "" : "expanded",
            showsSidebar ? "" : "no-sidebar",
            single ? "file-editor" : "",
            demo ? "online" : "",
          ].join(" ")}
        >
          {showsSidebar && (
            <aside className="figures">
              <div className="line">
                <b>
                  {multi ? t("Slides", "幻灯片") : t("Figures", "插图")}{" "}
                  <small>{project.figures.length}</small>
                </b>
                {multi ? (
                  <button
                    data-action="collapse"
                    title={t("Hide slides", "收起页面列表")}
                    onClick={() => setSide(false)}
                  >
                    <PanelLeft />
                  </button>
                ) : (
                  !demo && (
                    <button
                      onClick={sync}
                      title={t(
                        "Find new or changed SVG sources",
                        "查找新增或变更的 SVG 图源",
                      )}
                    >
                      <RefreshCw />
                    </button>
                  )
                )}
              </div>
              <section>
                {project.figures.map((f, i) => (
                  <button
                    key={f.id}
                    data-page={i + 1}
                    aria-current={i === index ? "page" : undefined}
                    title={f.title}
                    className={"thumbnail " + (i === index ? "active" : "")}
                    onClick={() => go(i)}
                  >
                    <img src={preview[i]} alt="" />
                    <span>
                      <small>{String(i + 1).padStart(2, "0")}</small> {f.title}
                      {modified.includes(f.id) ? " •" : ""}
                    </span>
                  </button>
                ))}
              </section>
              <div className="leftfoot">
                {multi ? (
                  <span>{t("PowerPoint slides", "PowerPoint 页面")}</span>
                ) : demo ? (
                  <span>
                    <Monitor /> {t("Examples only", "仅供示例体验")}
                  </span>
                ) : (
                  <button onClick={() => open("connect")}>
                    <span className={"dot " + (lib.connected ? "on" : "")} />
                    FigGenie
                    <ChevronDown />
                  </button>
                )}
              </div>
            </aside>
          )}
          <section className="work">
            <div className="strip">
              <div className="row">
                {multi && (
                  <button
                    data-action="sidebar"
                    title={t("Toggle slides", "切换页面列表")}
                    aria-expanded={side}
                    onClick={() => setSide(!side)}
                  >
                    <PanelLeft />
                  </button>
                )}
                <button
                  title={t("Undo", "撤销")}
                  data-action="undo"
                  disabled={!undo.length}
                  onClick={() => step()}
                >
                  <Undo2 />
                </button>
                <button
                  title={t("Redo", "重做")}
                  data-action="redo"
                  disabled={!redo.length}
                  onClick={() => step(true)}
                >
                  <Redo2 />
                </button>
                <i />
                <button
                  title="−"
                  disabled={zoom <= 0.5}
                  onClick={() => scale(zoom - 0.25)}
                >
                  <Minus />
                </button>
                <button className="pct" onClick={() => scale(1)}>
                  {Math.round(zoom * 100)}%
                </button>
                <button
                  title="+"
                  disabled={zoom >= 3}
                  onClick={() => scale(zoom + 0.25)}
                >
                  <Plus />
                </button>
                <button
                  title={t("Fit to view", "适应窗口")}
                  onClick={() => scale(1)}
                >
                  <Maximize />
                </button>
              </div>
              <div className="row">
                {pptx && project.powerpoint && (
                  <button
                    data-action="proof"
                    title={t(
                      "Render slide with PowerPoint",
                      "使用 PowerPoint 渲染当前页",
                    )}
                    onClick={nativeProof}
                  >
                    <FileCheck2 />
                    {t("Proof", "校样")}
                  </button>
                )}
                <button
                  className={compare ? "accent" : ""}
                  data-action="compare"
                  onClick={() => toggle(!compare)}
                >
                  <ArrowLeftRight />
                  {compare
                    ? t("Back to edits", "返回编辑")
                    : t("Compare", "原图对照")}
                </button>
                <button
                  title={t("Inspector", "属性面板")}
                  onClick={() => inspectSet(!inspect)}
                >
                  <PanelRight />
                </button>
              </div>
            </div>
            <div className="canvas">
              <div
                className="frame"
                style={{ width: frameWidth, minWidth: frameWidth }}
              >
                <div className="line caption">
                  <span title={single ? project.title : fig?.title}>
                    {single ? project.title : fig?.title}
                    {single && modified.includes(id) ? " •" : ""}
                  </span>
                  <small>
                    {compare
                      ? t("Original", "原始图稿")
                      : selectedName || t("Preview", "实时预览")}
                  </small>
                </div>
                {fig && visual ? (
                  <div className={"sheet " + (compare ? "compare" : "")}>
                    <Canvas
                      source={visual}
                      selected={compare ? "" : key || ""}
                      choose={target}
                      icon={icon}
                      move={move}
                    />
                  </div>
                ) : (
                  <p>
                    {t(
                      "No viewable SVG. Check the project or sync your source folder.",
                      "暂无可显示的 SVG，请检查项目或同步图源。",
                    )}
                  </p>
                )}
              </div>
            </div>
            <div className="bottom">
              <span>
                {snapshot
                  ? t(
                      "Opened a snapshot. Use Open for disk change checks.",
                      "已打开文件快照。用“打开”可检测磁盘文件变化。",
                    )
                  : demo
                    ? t(
                        "Examples only. File editing is available locally.",
                        "仅供示例体验。自己的文件可在本地版编辑。",
                      )
                    : pptx
                      ? t(
                          "Slide preview · Complex objects are preserved.",
                          "幻灯片预览 · 复杂对象保留原样",
                        )
                      : selected
                        ? t(
                            "Adjust the selected element.",
                            "调整当前选中元素。",
                          )
                        : t(
                            "Select an element on the canvas to customize it.",
                            "点选画布中的元素，单独调整样式。",
                          )}
              </span>
              {multi ? (
                <span className="pages">
                  <button
                    disabled={!index}
                    title={t("Previous slide", "上一页")}
                    onClick={() => go(index - 1)}
                  >
                    <ChevronLeft />
                  </button>
                  <select
                    aria-label={t("Current slide", "当前页")}
                    value={index}
                    onChange={(e) => go(+e.target.value)}
                  >
                    {project.figures.map((f, i) => (
                      <option key={f.id} value={i}>
                        {i + 1} / {project.figures.length}
                        {modified.includes(f.id) ? " •" : ""}
                      </option>
                    ))}
                  </select>
                  <button
                    disabled={index === project.figures.length - 1}
                    title={t("Next slide", "下一页")}
                    onClick={() => go(index + 1)}
                  >
                    <ChevronRight />
                  </button>
                </span>
              ) : canInsert ? (
                <button onClick={() => open("elements")}>
                  <Plus />
                  {t("Add icon", "插入图标")}
                </button>
              ) : single ? (
                <button onClick={() => open("connect")}>
                  FigGenie <ChevronDown />
                </button>
              ) : demo ? (
                <a
                  data-action="pptx-guide"
                  href={
                    repo +
                    (language
                      ? "/blob/main/README.zh-CN.md#powerpoint"
                      : "#powerpoint")
                  }
                  target="_blank"
                  rel="noreferrer"
                >
                  {t("Edit PowerPoint locally", "在本地编辑 PowerPoint")} ↗
                </a>
              ) : (
                <small>SVG</small>
              )}
            </div>
          </section>
          <aside className="props" hidden={!inspect}>
            <div className="line">
              <b>{t("Properties", "样式属性")}</b>
              <button
                title={t("Reset overrides", "重置当前范围")}
                onClick={() => update({}, true)}
              >
                <RotateCcw />
              </button>
            </div>
            <div className="segment">
              {[
                t("All figures", "全部插图"),
                pptx ? t("This slide", "当前页") : t("This figure", "当前插图"),
                t("Element", "选中元素"),
              ].map((s, i) =>
                single && i === 0 ? null : (
                  <button
                    key={i}
                    data-scope={i}
                    aria-pressed={scope === i}
                    className={scope === i ? "chosen" : ""}
                    disabled={i === 2 && !selected}
                    onClick={() => swap(i)}
                  >
                    {s}
                  </button>
                ),
              )}
            </div>
            {selected && (
              <div className="selection">
                <div className="line">
                  <strong>{selectedName}</strong>
                  <button onClick={() => target(null)}>
                    <X />
                  </button>
                </div>
                {canInsert && (
                  <button
                    className="outline"
                    data-action="insert"
                    onClick={() => open("elements")}
                  >
                    <Shapes />
                    {icon
                      ? t("Replace icon", "替换图标")
                      : t("Add icon", "插入图标")}
                  </button>
                )}
                {icon && (
                  <>
                    <button onClick={() => update({ icon: undefined })}>
                      {t("Remove", "移除")}
                    </button>
                    <label className="range">
                      {t("Icon size", "图标大小")}
                      <input
                        type="range"
                        min="3"
                        max={Math.max(40, selected.height)}
                        value={icon.size}
                        onChange={(e) =>
                          move({ ...icon, size: +e.target.value })
                        }
                      />
                      <input
                        type="color"
                        value={icon.color}
                        onChange={(e) =>
                          move({ ...icon, color: e.target.value })
                        }
                      />
                    </label>
                    <div className="positions">
                      {[0, 0.5, 1].map((k) => (
                        <button
                          key={k}
                          className="outline"
                          onClick={() =>
                            move({
                              ...icon,
                              ...center(icon.size),
                              x:
                                selected.x +
                                3 +
                                k * (selected.width - icon.size - 6),
                            })
                          }
                        >
                          {
                            [
                              t("Left", "居左"),
                              t("Center", "居中"),
                              t("Right", "居右"),
                            ][2 * k]
                          }
                        </button>
                      ))}
                    </div>
                    <small>
                      {t(
                        "Drag the icon on the canvas for precise placement.",
                        "拖动画布中的图标微调位置。",
                      )}
                    </small>
                    {(icon.x < selected.x ||
                      icon.y < selected.y ||
                      icon.x + icon.size > selected.x + selected.width ||
                      icon.y + icon.size > selected.y + selected.height) && (
                      <p className="warn">
                        {t("Icon outside element", "图标超出元素范围")}
                      </p>
                    )}
                  </>
                )}
              </div>
            )}
            {!selected && (
              <div className="group">
                <h3>{t("Style presets", "整套样式")}</h3>
                <div className="themes">
                  {names.map((k, i) => {
                    const c = themes[k].colors || base,
                      active = (props.preset || "original") === k;
                    return (
                      <button
                        data-theme={k}
                        key={k}
                        className={active ? "active" : ""}
                        onClick={() => usePreset(k)}
                      >
                        <Swatches colors={[c[5], c[4], c[6], c[3]]} />
                        <span>
                          {translated[i]} {active && <Check />}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
            {(can.text || can.fill || can.stroke) && (
              <div className="group">
                <div className="line">
                  <h3>{t("Colors", "配色")}</h3>
                  <button className="link" onClick={() => open("colors")}>
                    {t("Browse", "浏览")} <ArrowUpRight />
                  </button>
                </div>
                {!selected && (
                  <div className="colorrow">
                    {colors.map((color, i) => (
                      <input
                        key={i}
                        type="color"
                        value={color}
                        title={
                          (language
                            ? [
                                "正文",
                                "连线",
                                "细线",
                                "分区",
                                "强调",
                                "深色",
                                "模块",
                                "浅色",
                              ]
                            : [
                                "Text",
                                "Line",
                                "Rule",
                                "Region",
                                "Accent",
                                "Dark",
                                "Module",
                                "Tint",
                              ])[i] +
                          " " +
                          color
                        }
                        onChange={(e) =>
                          update({
                            colors: colors.map((x, j) =>
                              i === j ? e.target.value : x,
                            ),
                          })
                        }
                      />
                    ))}
                  </div>
                )}
                {scope === 2 && (
                  <div className="positions">
                    {(["fill", "stroke", "ink"] as const).map((k, i) =>
                      ![can.fill, can.stroke, can.text][i] ? null : (
                        <label key={k}>
                          <input
                            type="color"
                            value={props[k] || colors[[6, 1, 0][i]]}
                            onChange={(e) => update({ [k]: e.target.value })}
                          />
                          {
                            [
                              t("Fill", "填充"),
                              t("Stroke", "边框"),
                              t("Text", "文字"),
                            ][i]
                          }
                        </label>
                      ),
                    )}
                  </div>
                )}
              </div>
            )}
            {(can.stroke || can.dashed || can.arrow || can.corners) && (
              <div className="group">
                <h3>{t("Shapes & lines", "形状与连线")}</h3>
                {can.corners &&
                  adjust(t("Corners", "圆角"), "corner", 0, 20, 1, 4)}
                {can.stroke &&
                  adjust(t("Weight", "线宽比例"), "width", 0.5, 2, 0.05, 1)}
                {can.dashed && (
                  <label className="pair">
                    {t("Line style", "线型")}
                    <select
                      value={props.dash || ""}
                      onChange={(e) => update({ dash: e.target.value })}
                    >
                      <option value="">{t("As drawn", "原始")}</option>
                      <option value="none">{t("Solid", "实线")}</option>
                      <option value="5 3">{t("Dashed", "虚线")}</option>
                      <option value="1 3">{t("Dotted", "点线")}</option>
                    </select>
                  </label>
                )}
                {can.arrow && (
                  <label className="pair">
                    {t("Arrowheads", "箭头")}
                    <select
                      value={props.arrow || ""}
                      onChange={(e) => update({ arrow: e.target.value })}
                    >
                      <option value="">{t("As drawn", "原始")}</option>
                      <option value="solid">{t("Triangle", "实心三角")}</option>
                      <option value="open">{t("Open", "开放")}</option>
                      {!pptx && (
                        <option value="hollow">
                          {t("Hollow", "空心三角")}
                        </option>
                      )}
                    </select>
                  </label>
                )}
              </div>
            )}
            {can.text && (
              <div className="group">
                <h3>{t("Typography", "字体")}</h3>
                <label className="pair">
                  {t("Family", "字体")}
                  <select
                    value={props.font || ""}
                    onChange={(e) => update({ font: e.target.value })}
                  >
                    <option value="">{t("As drawn", "原始")}</option>
                    {[
                      "Arial",
                      "Calibri",
                      "Cambria",
                      "Georgia",
                      "Times New Roman",
                      "Helvetica",
                      "Verdana",
                      "Microsoft YaHei",
                    ].map((f) => (
                      <option key={f}>{f}</option>
                    ))}
                  </select>
                </label>
                {adjust(
                  t("Size scale", "字号比例"),
                  "scale",
                  0.65,
                  1.6,
                  0.05,
                  1,
                )}
              </div>
            )}
            <button className="outline wide" onClick={() => open("presets")}>
              <Star />
              {t("Manage presets", "管理样式预设")}
            </button>
          </aside>
        </main>
      )}
      {popup && (
        <div className="veil" onClick={clear}>
          <section
            role="dialog"
            aria-modal="true"
            className={"modal " + popup}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="line head">
              <h2>{title}</h2>
              <button aria-label="Close" onClick={clear}>
                <X />
              </button>
            </div>
            {popup === "elements" && (
              <Elements
                lib={lib}
                sheet={state}
                set={change}
                selected={canInsert ? selectedName : ""}
                insert={insert}
                t={t}
                busy={busy}
              />
            )}
            {popup === "gallery" && (
              <>
                <p>
                  {t(
                    "Save a layout reference or open its original sample.",
                    "收藏版式参考或查看示例图。",
                  )}
                </p>
                <div className="cards gallery-cards">
                  {sample.figures.map((f) => {
                    const refs = state.references || [],
                      v = "layout/" + f.id,
                      on = refs.includes(v);
                    return (
                      <div className="card" key={f.id}>
                        <button
                          className="reference"
                          onClick={() => {
                            const j = project.figures.findIndex(
                              (x) => x.id === f.id,
                            );
                            if (
                              j !== -1 &&
                              project.figures[j].svg.includes(
                                "http://www.w3.org/2000/svg",
                              ) &&
                              demo
                            ) {
                              go(j);
                              clear();
                            } else {
                              const w = window.open("", "_blank");
                              if (w) {
                                w.opener = null;
                                const im = w.document.createElement("img");
                                im.src = uri(f.svg);
                                im.style.width = "100%";
                                w.document.body.append(im);
                              }
                            }
                          }}
                        >
                          <img src={uri(f.svg)} />
                        </button>
                        <div className="line">
                          {f.title}
                          <button
                            aria-label="Reference"
                            onClick={() =>
                              change({
                                ...state,
                                references: on
                                  ? refs.filter((r) => r !== v)
                                  : [...refs, v],
                              })
                            }
                          >
                            <Star fill={on ? "currentColor" : "none"} />
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
                <h3>{t("Reference list", "参考清单")}</h3>
                <p>{state.references?.join(" · ") || "—"}</p>
                <a
                  href={upstream + "#examples"}
                  target="_blank"
                  rel="noreferrer"
                >
                  FigGenie {t("examples", "示例")} ↗
                </a>
              </>
            )}
            {popup === "colors" && (
              <>
                <div className="cards">
                  {names.map((k, i) => (
                    <button
                      key={k}
                      className="card"
                      onClick={() => {
                        update({ colors: themes[k].colors || base });
                        clear();
                      }}
                    >
                      <Swatches colors={themes[k].colors || base} />
                      {translated[i]}
                    </button>
                  ))}
                </div>
                <h3>FigGenie {lib.palettes.length || ""}</h3>
                {lib.connected ? (
                  <Palettes
                    lib={lib}
                    apply={(colors) => {
                      update({ colors });
                      clear();
                    }}
                  />
                ) : demo ? (
                  <p>
                    {t(
                      "Use the local app for additional palettes.",
                      "在本地版中接入更多配色。",
                    )}
                  </p>
                ) : (
                  <button className="outline" onClick={() => open("connect")}>
                    {t("Connect FigGenie", "接入 FigGenie")}
                  </button>
                )}
              </>
            )}
            {popup === "presets" && (
              <>
                <p>
                  {demo
                    ? t(
                        "Demo presets stay in this session.",
                        "体验版样式仅本次会话有效。",
                      )
                    : t(
                        "Use a saved style on another project in this browser, or transfer the JSON file.",
                        "可在此浏览器跨项目复用，或导出 JSON 在其他设备导入。",
                      )}
                </p>
                <div className="tools">
                  <input
                    placeholder={t("Preset name", "样式名称")}
                    value={label}
                    onChange={(e) => name(e.target.value)}
                  />
                  <button
                    className="primary"
                    disabled={!label.trim()}
                    onClick={() => {
                      const next = {
                        ...saved,
                        [label.trim()]: styleOnly(props),
                      };
                      saveStyle(next);
                      if (!demo)
                        busy(async () => {
                          await api("preferences", { saved: next });
                        });
                      name("");
                    }}
                  >
                    <Plus />
                    {t("Save preset", "保存样式")}
                  </button>
                  {!demo && (
                    <>
                      <button
                        className="outline"
                        onClick={() => download(styleOnly(props))}
                      >
                        <Download />
                        JSON
                      </button>
                      <label className="button">
                        <FileUp />
                        {t("Import", "导入")}
                        <input
                          type="file"
                          hidden
                          accept=".json"
                          onChange={(e) => {
                            const file = e.target.files?.[0];
                            if (file)
                              busy(async () => {
                                const s = styleOnly(
                                  JSON.parse(await file.text()),
                                );
                                update(s, true);
                                clear();
                              });
                          }}
                        />
                      </label>
                    </>
                  )}
                </div>
                <div className="cards">
                  {Object.entries(saved).map(([k, v]) => (
                    <div className="card" key={k}>
                      <Swatches colors={v.colors || base} />
                      <strong>{k}</strong>
                      <div className="line">
                        <button
                          className="outline"
                          onClick={() => {
                            update(v, true);
                            clear();
                          }}
                        >
                          {t("Apply", "应用")}
                        </button>
                        <button
                          onClick={() => {
                            const next = { ...saved };
                            delete next[k];
                            saveStyle(next);
                            if (!demo)
                              busy(async () => {
                                await api("preferences", { saved: next });
                              });
                          }}
                        >
                          {t("Remove", "移除")}
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </>
            )}
            {popup === "connect" && (
              <>
                <p>
                  {lib.connected
                    ? t("Connected to FigGenie.", "已连接 FigGenie。")
                    : t(
                        "Connect a trusted local installation with fsp figgenie --path, or download the pinned upstream snapshot.",
                        "使用 fsp figgenie --path 指定可信目录，或安装固定版本。",
                      )}
                </p>
                <p>
                  {lib.symbols.length} {t("elements", "图元")} ·{" "}
                  {lib.palettes.length} {t("palettes", "配色")}
                </p>
                <div className="line">
                  <a href={upstream} target="_blank" rel="noreferrer">
                    FigGenie ↗
                  </a>
                  {!lib.connected && (
                    <button
                      className="primary"
                      onClick={() =>
                        busy(async () => {
                          await api("install");
                          catalog(await api("library"));
                        })
                      }
                    >
                      {t("Download & connect", "下载安装")}
                    </button>
                  )}
                </div>
              </>
            )}
            {popup === "proof" && (
              <img
                className="proof"
                src={proof}
                alt={t("PowerPoint slide preview", "PowerPoint 幻灯片校样")}
              />
            )}
            {popup === "project" && (
              <>
                {batch && (
                  <>
                    <small>{project.project}</small>
                    <label className="file">
                      {t("Project title", "项目名称")}
                      <input
                        value={project.title}
                        onChange={(e) =>
                          dirtyUI({ ...project, title: e.target.value })
                        }
                      />
                    </label>
                    <h3>{t("Slide order", "幻灯片顺序")}</h3>
                    <p>
                      {t(
                        "Drag to reorder slides, or use the arrows.",
                        "拖动或使用箭头调整页面顺序。",
                      )}
                    </p>
                    <BatchOrder
                      figures={project.figures}
                      set={(figures) => dirtyUI({ ...project, figures })}
                      t={t}
                    />
                    <div className="line">
                      <button onClick={sync}>
                        <RefreshCw />
                        {t("Sync folder", "同步目录")}
                      </button>
                      <button onClick={save} className="outline">
                        <Save />
                        {t("Save changes", "保存修改")}
                      </button>
                    </div>
                    <hr />
                  </>
                )}
                {fileField(
                  t(
                    "Project folder to open or create",
                    "要打开或新建的项目目录",
                  ),
                  path,
                  folder,
                )}
                <div className="row">
                  <button
                    className="outline"
                    disabled={!path}
                    onClick={() =>
                      hasChanges() &&
                      busy(async () => load(await api("open", { path })))
                    }
                  >
                    <FolderOpen />
                    {t("Open", "打开")}
                  </button>
                  {batch && (
                    <button
                      className="outline"
                      disabled={!path}
                      onClick={() =>
                        busy(async () =>
                          load(await api("copy", { ...payload(), path })),
                        )
                      }
                    >
                      <Copy />
                      {t("Save a copy", "另存副本")}
                    </button>
                  )}
                </div>
                <details>
                  <summary>
                    {t(
                      "Use a separate SVG source folder",
                      "单独指定 SVG 图源目录",
                    )}
                  </summary>
                  {fileField(
                    t(
                      "Source SVG folder (defaults to the project folder)",
                      "SVG 图源目录（默认同项目目录）",
                    ),
                    origin,
                    src,
                  )}
                </details>
                <button
                  className="primary"
                  data-action="init"
                  disabled={!path.trim()}
                  onClick={() =>
                    hasChanges() &&
                    busy(async () =>
                      load(
                        await api("init", {
                          source: origin.trim() || path,
                          path,
                        }),
                      ),
                    )
                  }
                >
                  <Plus />
                  {t("Create project", "创建项目")}
                </button>
              </>
            )}
            {popup === "export" && single && (
              <>
                <FormatOptions
                  formats={outputTypes(project, lib.connected)}
                  selected={format}
                  onSelect={setFormat}
                  t={t}
                  whole={whole}
                  setWhole={setWhole}
                  multi={multi}
                  pptx={pptx}
                  powerpoint={!!project.powerpoint}
                  dpi={dpi}
                  density={density}
                />
                {!pptx && !lib.connected && (
                  <button className="link" onClick={() => open("connect")}>
                    {t(
                      "Connect FigGenie for PowerPoint export",
                      "接入 FigGenie 以导出 PPTX",
                    )}{" "}
                    ↗
                  </button>
                )}
                <button
                  className="primary wide"
                  data-action="write"
                  disabled={format === "png" && !validDpi(dpi)}
                  onClick={() => write(format, whole)}
                >
                  <Download />
                  {t("Choose destination", "选择保存位置")}
                </button>
              </>
            )}
            {popup === "export" &&
              !single &&
              (receipt ? (
                <div className="receipt">
                  <h3>
                    <Check /> {t("Export complete", "已完成导出")}
                  </h3>
                  <p>exports/{receipt.version}/</p>
                  <p>{receipt.files.join("  ·  ")}</p>
                  {receipt.warnings.map((w, i) => (
                    <p key={i} className="warn">
                      {w}
                    </p>
                  ))}
                  <button className="primary" onClick={clear}>
                    {t("Done", "完成")}
                  </button>
                </div>
              ) : (
                <>
                  <div className="line">
                    <h3>{t("Figures", "插图")}</h3>
                    <button
                      onClick={() =>
                        list(
                          ids.length === project.figures.length
                            ? [id]
                            : project.figures.map((f) => f.id),
                        )
                      }
                    >
                      {ids.length === project.figures.length
                        ? t("Current only", "仅当前")
                        : t("Select all", "全选")}
                    </button>
                  </div>
                  {project.figures.map((f) => (
                    <label className="option" key={f.id}>
                      <input
                        type="checkbox"
                        checked={ids.includes(f.id)}
                        onChange={(e) =>
                          list(
                            e.target.checked
                              ? [...ids, f.id]
                              : ids.filter((k) => k !== f.id),
                          )
                        }
                      />
                      {f.title}
                    </label>
                  ))}
                  <hr />
                  <h3>{t("Formats", "格式")}</h3>
                  <div className="row">
                    {["svg", "pdf", "png", "pptx"].map((k) => (
                      <label key={k} className="option">
                        <input
                          type="checkbox"
                          disabled={k === "pptx" && !lib.connected}
                          checked={formats.includes(k)}
                          onChange={(e) =>
                            output(
                              e.target.checked
                                ? [...formats, k]
                                : formats.filter((x) => x !== k),
                            )
                          }
                        />
                        {k.toUpperCase()}
                      </label>
                    ))}
                  </div>
                  {!lib.connected && (
                    <button onClick={() => open("connect")}>
                      {t(
                        "Connect FigGenie to export editable slides",
                        "接入 FigGenie 以导出可编辑幻灯片",
                      )}{" "}
                      ↗
                    </button>
                  )}
                  {formats.includes("pptx") && (
                    <label className="option">
                      <input
                        type="checkbox"
                        data-action="independent"
                        checked={independent}
                        onChange={(e) => setIndependent(e.target.checked)}
                      />
                      {t(
                        "Separate PPTX for each figure",
                        "每张插图独立导出 PPTX",
                      )}
                    </label>
                  )}
                  {formats.includes("pptx") && !independent && (
                    <p>
                      {t(
                        "Combine selected figures in slide order.",
                        "按幻灯片顺序合并已选插图。",
                      )}
                    </p>
                  )}
                  {formats.includes("png") && (
                    <label className="pair">
                      PNG DPI
                      <input
                        type="number"
                        value={dpi}
                        min="36"
                        max="2400"
                        step="1"
                        onChange={(e) => density(+e.target.value)}
                      />
                    </label>
                  )}
                  <p>
                    {t(
                      "Saves the project and creates a new version in exports/.",
                      "保存项目，并在 exports/ 目录生成新版本。",
                    )}
                  </p>
                  <button
                    className="primary wide"
                    data-action="write"
                    disabled={
                      !formats.length ||
                      !ids.length ||
                      (formats.includes("png") && !validDpi(dpi))
                    }
                    onClick={() =>
                      busy(async () => {
                        report(
                          await api("export", {
                            ...payload(),
                            formats,
                            independent,
                            dpi: formats.includes("png") ? dpi : 300,
                            ids,
                          }),
                        );
                        mark(false);
                      })
                    }
                  >
                    <Download />
                    {t("Export selection", "导出所选")}
                  </button>
                </>
              ))}
          </section>
        </div>
      )}
      {working && (
        <div className="loading">
          <span>{t("Working…", "处理中…")}</span>
        </div>
      )}
      {(note || error) && (
        <button
          className={"toast " + (error ? "bad" : "")}
          role="status"
          onClick={() => {
            fail("");
            tell("");
          }}
        >
          {error || note}
          <X />
        </button>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
