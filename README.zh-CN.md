<p align="center">
  <img src="docs/assets/logo.svg" width="76" height="76" alt="Figure Style Picker">
</p>

<h1 align="center">Figure Style Picker</h1>

<p align="center">
  直接打开 SVG 或 PowerPoint，调整样式，另存可编辑图稿。<br>可与 <a href="https://github.com/Sleepy-Avacado/FigGenie-paper-diagram-skill">FigGenie</a> 配合使用。
</p>

<p align="center">
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/License-MIT-007B78"></a>
  <a href="https://github.com/HaolinChen/figure-style-picker/releases"><img alt="Release" src="https://img.shields.io/github/v/release/HaolinChen/figure-style-picker?label=Release&amp;color=315582"></a>
  <a href="https://github.com/HaolinChen/figure-style-picker/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/HaolinChen/figure-style-picker/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://github.com/Sleepy-Avacado/FigGenie-paper-diagram-skill"><img alt="FigGenie Compatible" src="https://img.shields.io/badge/FigGenie-Compatible-005E60"></a>
</p>

<p align="center">
  <a href="https://haolinchen.github.io/figure-style-picker/"><b>在线演示</b></a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="README.md">English</a>
</p>

<p align="center">
  <img src="docs/assets/demo.gif" width="900" alt="在示例图中切换样式并调整局部元素">
</p>

## 我可以打开什么文件？

**手里已有图稿？** [启动本地版](#快速开始)，直接打开一份文件。每次保存都能选择文件名和位置。单图编辑无需创建项目。

| 图稿来源 | 打开什么 | 可以得到什么 |
| --- | --- | --- |
| 已有 PowerPoint 绘图 | 未加密的 `.pptx`，最大 24 MiB | 当前页的独立可编辑 PPTX，或整份演示文稿副本 |
| 矢量绘图软件、绘图脚本或 AI 助手 | 资源内嵌的 `.svg`，最大 8 MiB | SVG、PDF、PNG，接入 FigGenie 后可生成可编辑 PPTX |
| [FigGenie](https://github.com/Sleepy-Avacado/FigGenie-paper-diagram-skill) 生成的图稿 | 输出目录中的 `fig.svg` | 与其他兼容 SVG 相同 |

暂不支持将 PNG、JPG、PDF 作为独立可编辑输入。如果图稿来自 Illustrator、Inkscape 等软件，请先导出保留文字的 SVG。放进幻灯片的截图仍然是一张图片。

## 必须安装 FigGenie 吗？

编辑已有 SVG、修改并另存 PPTX、从 SVG 导出 PDF 和 PNG 时，**无需安装 FigGenie**。将 SVG 转成原生可编辑 PPTX、使用上游配色和图元库时，**需要安装 FigGenie**。已有 PPTX 的实机校样和 PDF、PNG 导出功能由 Windows 桌面版 PowerPoint 提供。

**只有想法，还没有图稿？** 可以先用 [FigGenie](https://github.com/Sleepy-Avacado/FigGenie-paper-diagram-skill) 绘制初稿，再按[联动教程](#与-figgenie-配合使用)继续调整。Figure Style Picker 是独立维护的第三方配套工具。

## 在线演示

[在线试用四张原创示例](https://haolinchen.github.io/figure-style-picker/)。打开架构图，切换到「仪表蓝」，选中 **Order topic**，插入图标并对照原图。在线体验仅使用内置示例，预设只保留到本次会话结束。打开自己的文件和保存结果请使用[本地版](#快速开始)。

## 快速开始

准备带 Tk 的 Python 3.11+、[uv](https://docs.astral.sh/uv/)、Node.js 22.13+ 和 [pnpm 11.25.0](https://pnpm.io/)。请在桌面环境运行。本地文件选择和另存窗口需要 Tk，部分 Linux 系统需单独安装 `python3-tk`。

```sh
git clone https://github.com/HaolinChen/figure-style-picker.git
cd figure-style-picker
uv sync --frozen
uv run --frozen playwright install chromium
pnpm --dir frontend install --frozen-lockfile
pnpm --dir frontend build
uv run --frozen fsp open
```

Windows 用户安装好前置工具后也可双击 `start.bat`。编辑时请保持终端开启，在终端按 Ctrl+C 停止本地服务。升级源码后请重新构建前端。

### 修改一张 SVG

1. 点「打开文件」，选择 [architecture.svg](examples/architecture.svg)，或将自己的 SVG 拖入首页。
2. 切换预设，选中图形，调整填充、边框和字体。点「原图对照」查看差异。选中模块还可以插入和拖动图标。
3. 点「另存为」保存可继续编辑的 `architecture-styled.svg`。点「导出」可选择 SVG、PDF、PNG（默认 300 DPI），或通过 FigGenie 生成单页 PPTX。每次都会弹出保存窗口。

「保存为样式预设」只记录可复用的样式设置，不会导出图片。本地个人预设支持通过 JSON 导入和导出。

![本地 SVG 编辑界面](docs/assets/svg.png)

## PowerPoint

1. 打开最近一次手工修改的 `.pptx`。从侧栏选择一页，也可以运行 `uv run fsp open "diagram.pptx" --slide 3` 直接打开第 3 页。
2. 给当前页应用预设，或选中单个对象。可调整纯色填充、线条颜色、线宽、虚实线、已有箭头、字体和文字颜色。文字内容和对象位置可继续在 PowerPoint 中修改。
3. 点「当前页另存为」生成单页文件，例如 `diagram-p03-styled.pptx`。点「整份另存为」保留所有页面和本次在各页所做的修改。原文件只有一页时，点「另存为」即可。下次打开最近保存的副本继续编辑。

![对已有 PowerPoint 图稿进行原生样式调整](docs/assets/powerpoint.png)

工作台用 SVG 显示预览，保存时直接修改原 PPTX 副本中对应的属性。原生文字、坐标、分组、连接线和备注随文件保留。单页导出会保留所需版式、主题和引用的资源。有跨页跳转时请另存整份。

**预览限制。** 文字换行、字体、渐变和特效可能存在差异。图表、SmartArt 等复杂对象可能仅显示只读占位。新增图标仅适用于 SVG。包含外部引用（包括网页超链接）、宏、加密、数字签名或不支持的嵌入内容时，程序可能拒绝打开。

**Windows 安装桌面版 PowerPoint 后**，可用实机校样查看当前页，或通过「导出」保存当前页的 PDF、PNG。渲染时 PowerPoint 打开临时副本。各支持平台另存原生 PPTX 均无需安装 Office 或 FigGenie。

## 与 FigGenie 配合使用

用 FigGenie 画初稿时，可以直接提出要求。例如“绘制一个订单分发系统，包含两个订单来源、一个消息主题和两项下游服务。保留可编辑文字和模块分组，输出 fig.svg”。打开生成的 fig.svg，选好样式，再按需导出独立 PPTX。

如需使用这项集成，下面两种方式**任选其一**。首次安装 FigGenie 时运行

```sh
uv run fsp figgenie --install
```

如果已有 FigGenie 仓库，把路径指向仓库根目录或包含 `SKILL.md` 和 `scripts/` 的技能目录。

```sh
uv run fsp figgenie --path ./FigGenie-paper-diagram-skill/skills/figgenie-paper-diagram
```

运行 `uv run fsp doctor` 查看已识别的技能、配色数量和符号数量。环境变量 `FIGGENIE_PATH` 优先于已保存的路径。安装程序会把指定的上游版本下载到应用的本地存储目录。

处理多个 FigGenie 文件夹时，将共同的父目录传给 `fsp init`。每个 `fig.svg` 使用所在目录名作为图稿 ID，并可读取 `spec.json` 中的标题。重新生成图稿时请保留原有分组 ID，再运行 `uv run fsp sync ./project`，然后检查局部样式。也可以在独立终端运行 `uv run fsp sync ./project --watch` 监视图源变化，在工作台中点击同步按钮刷新。

## 支持的 SVG 特性

| 用途 | 推荐的源图写法 |
| --- | --- |
| 可编辑对象 | 矩形、圆、椭圆、路径、多边形、折线和直线 |
| 文字标签 | 使用真实的 `<text>`，明确设置字体和字号 |
| 局部样式 | 给 `<g>` 设置稳定的 ID。例如 `n:topic` 表示模块，`e:dispatch` 表示连线，`a:legend` 表示注释 |
| 连接箭头 | 在具体的线或路径上用 `marker-start` 或 `marker-end` 引用本地箭头定义 |
| 保持尺寸 | 显式设置宽高，与 `viewBox` 的宽高比保持一致 |

每个 SVG 文件最大为 8 MiB。请将所需资源包含在文件内，直接通过属性设置填充和描边。导入时会拒绝脚本和远程资源。需要导出 PowerPoint 时，建议展开符号，使用简单的实心箭头，并在演示电脑上安装标签所用字体。滤镜、蒙版、裁剪路径和复杂 CSS 可能导致幻灯片转换失败。嵌入的位图仍以图片形式保留。

## 批量 SVG 项目与命令行

单个文件可直接执行 `uv run fsp open ./examples/pipeline.svg`。图源旁不会自动生成项目文件。多张图统一调色时，点「批量管理 SVG 项目」，选择图源目录并创建项目。也可以单独指定保存 `picker.json` 的目录。

```sh
uv run fsp doctor
uv run fsp init ./examples --project ./project
uv run fsp sync ./project
uv run fsp apply ./project --preset engineering-blue
uv run fsp check ./project
uv run fsp export ./project --formats svg,pdf,png --dpi 300
uv run fsp open ./project
```

合并导出时可拖动调整幻灯片顺序。桌面版批量导出默认每图一个 PPTX。接入 FigGenie 后，执行 `uv run fsp export ./project --formats pptx --independent` 可分别导出。省略 `--independent` 时命令行仍将多图合并到一份 PPTX。每次批量导出都会新建 `exports/v001/` 等目录，保存样式快照和文件清单。原有 v1 项目仍可打开。

项目存在警告或没有可用图稿时，`check` 会返回非零退出码。若源图发生变化，请检查源图、同步项目后再运行检查。只想导出两张示例图时，在导出命令末尾加上 `--ids architecture,timeline`。

请先按照“快速开始”准备好命令行工具和渲染器。要安装技能，将整个 [`skills/figure-style-picker`](skills/figure-style-picker/) 文件夹复制到智能体可识别的技能目录，例如在支持项目级技能的环境中使用 `.agents/skills/`。重新加载智能体后，调用 `$figure-style-picker`。如果只使用一次，可让智能体直接阅读仓库中的 [SKILL.md](skills/figure-style-picker/SKILL.md)，并在当前仓库根目录执行其中的命令。

> 用示例图创建一个新项目，为四张图统一预览“仪表蓝”预设。保留原有文字与布局，检查结果并导出 SVG 和 PDF。

## 示例

四张原创 SVG 均保留可编辑文字。点击缩略图可查看源图。

| [架构图](examples/architecture.svg) | [数据流水线](examples/pipeline.svg) |
| :---: | :---: |
| [![两个订单来源向计费和发货服务分发事件](examples/architecture.svg)](examples/architecture.svg) | [![有效数据经规范化后保存，无效数据分流并记录错误](examples/pipeline.svg)](examples/pipeline.svg) |
| **[状态图](examples/lifecycle.svg)** | **[请求时序图](examples/timeline.svg)** |
| [![包含重试路径的后台任务状态](examples/lifecycle.svg)](examples/lifecycle.svg) | [![客户端发起请求，服务器查询数据存储并返回记录](examples/timeline.svg)](examples/timeline.svg) |

![同一张示例图的多套配色](docs/assets/comparison.png)

## 隐私

本地工作台仅监听 `127.0.0.1`，图稿在本机处理。通过「打开文件」或命令行打开时，程序会在保存前核对源文件是否发生变化。浏览器拖入或选择的文件只提供当时的快照。请选择新文件名。可在首页清空本机最近记录。单页副本仍可能包含备注、作者信息、版式、母版及关联媒体，请在分享前检查。在线演示不接收用户文件。

## 路线图

下一步计划改进复杂 PowerPoint 图形的预览、图标定位和科研曲线图适配。

## 参与贡献

开发与测试流程见[贡献指南](CONTRIBUTING.md)。版本变化见[更新日志](CHANGELOG.md)。需要私下报告漏洞时，请参阅[安全政策](SECURITY.md)。

## 致谢

感谢 **Sleepy Avacado** 开发 [FigGenie](https://github.com/Sleepy-Avacado/FigGenie-paper-diagram-skill)。Figure Style Picker 是独立的第三方配套工具，FigGenie 需单独安装。兼容性说明不代表双方存在隶属关系或官方背书。

## 许可证

本项目采用 [MIT 许可证](LICENSE)。依赖的许可证与署名信息见[第三方声明](THIRD_PARTY_NOTICES.md)。
