<p align="center">
  <img src="docs/assets/logo.svg" width="76" height="76" alt="Figure Style Picker">
</p>

<h1 align="center">Figure Style Picker</h1>

<p align="center">
  一款面向科研插图的交互式样式选择器。<br>预览配色、自定义图形元素，导出可编辑的图稿。可与 FigGenie 配合使用。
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

![同一张示例图的不同设计方案](docs/assets/comparison.png)

## 概览

从现有 SVG 开始，先为整套图试用一种配色，再单独调整某张图或其中一个模块。本地项目把样式与原始图稿分开保存。源图发生变化后，可以沿用先前的样式，也可以导出图稿用于排版或后续编辑。

## 在线演示

[在浏览器中试用](https://haolinchen.github.io/figure-style-picker/)。打开架构图，切换到 **仪表蓝**（Engineering blue），与原图对比。选中 **Order topic** 模块，插入图标并在画布上拖动它，再通过撤销比较修改前后的效果。

| 功能 | 在线演示 | 本地应用 |
| --- | :---: | :---: |
| 四张示例图、六种预设、预览与对比 | ✓ | ✓ |
| 整套图、单张图和局部元素的样式调整 | ✓ | ✓ |
| 插入并调整内置图标、撤销与重做 | ✓ | ✓ |
| 导入自己的 SVG、保存项目 | — | ✓ |
| 完整的 FigGenie 配色库和符号库 | — | 需安装 FigGenie |
| 导出图稿 | — | ✓ |
| 导出可编辑的 PowerPoint 文件 | — | 需安装 FigGenie |

## 示例

四张原创 SVG 均保留可编辑文字。点击缩略图可查看源图。

| [架构图](examples/architecture.svg) | [数据流水线](examples/pipeline.svg) |
| :---: | :---: |
| [![两个订单来源向计费和发货服务分发事件](examples/architecture.svg)](examples/architecture.svg) | [![有效数据经规范化后保存，无效数据分流并记录错误](examples/pipeline.svg)](examples/pipeline.svg) |
| **[状态图](examples/lifecycle.svg)** | **[请求时序图](examples/timeline.svg)** |
| [![包含重试路径的后台任务状态](examples/lifecycle.svg)](examples/lifecycle.svg) | [![客户端发起请求，服务器查询数据存储并返回记录](examples/timeline.svg)](examples/timeline.svg) |

## 功能

- **对比不同样式**。保持布局不变，尝试不同配色、字体、线条、边角和箭头。
- **选择修改范围**。为整套图应用统一预设，再覆盖单张图或局部元素的样式。同一属性以更具体的设置为准。
- **查找和收藏图元**。按名称或标签搜索，按来源和分类筛选，点爱心加入“我的收藏”。论文来源的图元可加入参考清单，供设计时查阅。
- **放置图标**。选中模块并插入图标，直接在画布上拖动。还可以调整大小、颜色，或一键居左、居中、居右。
- **复用预设**。为当前样式命名后保存。本地版支持在本机跨项目使用预设，也可以导入、导出 JSON 文件。在线演示的预设仅在本次会话中保留。
- **保留历次导出**。勾选所需图稿和格式，每次导出都会创建独立版本，方便回看和对照。

## 快速开始

准备 Python 3.11 或更高版本、[uv](https://docs.astral.sh/uv/)、Node.js 22.13 或更高版本以及 [pnpm 11.25.0](https://pnpm.io/)。在终端中运行以下命令。

```sh
git clone https://github.com/HaolinChen/figure-style-picker.git
cd figure-style-picker
uv sync --frozen
uv run playwright install chromium
pnpm --dir frontend install --frozen-lockfile
pnpm --dir frontend build
uv run fsp open
```

在 Windows 上安装好上述工具后，也可以双击 `start.bat`，自动检查依赖、构建界面并启动工作台。

不带项目参数的 `fsp open` 会在 `127.0.0.1` 打开示例项目。在终端中按 `Ctrl+C` 可停止服务。要创建独立项目，请在仓库根目录运行以下命令。

```sh
uv run fsp init ./examples --project ./project
uv run fsp open ./project
```

处理自己的图稿时，将 `./examples` 换成存放 SVG 的目录，并为这套图选择新的项目目录。以后运行 `uv run fsp open ./project` 即可重新打开项目。修改前端代码后，请再次运行 `pnpm --dir frontend build`。

## 与 FigGenie 配合使用

可以先用 [FigGenie](https://github.com/Sleepy-Avacado/FigGenie-paper-diagram-skill) 绘制示意图，再用 Figure Style Picker 调整 SVG 样式，并通过 FigGenie 的转换器生成可编辑幻灯片。SVG、PNG 和 PDF 可独立导出。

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

## 导出

| 格式 | 适用场景 |
| --- | --- |
| SVG | 继续编辑矢量对象和文字。 |
| PDF | 按预定的印刷尺寸插入文档。 |
| PNG | 按指定分辨率生成位图预览。 |
| PPTX | 借助 FigGenie 在 PowerPoint 中编辑支持的形状和文字。 |

首次导出会创建 `./project/exports/v001/`，下次导出会生成 `v002/` 并保留之前的版本。每个目录都包含所选格式的文件、样式快照 `style.json` 和记录文件哈希的 `manifest.json`。

以 640 × 360 pt 的示例图为例，按 300 dpi 导出的 PNG 为 2667 × 1500 像素。同一套幻灯片使用统一画布，尺寸较小的图可能留有空白。请按最终展示尺寸检查文字和箭头。

## 命令行与智能体技能

按照[快速开始](#快速开始)创建项目后，按需运行以下命令。最后一条命令会调用可选的 PowerPoint 转换器。若只需三种可独立导出的格式，使用 `--formats svg,pdf,png`。

```sh
uv run fsp doctor
uv run fsp sync ./project
uv run fsp apply ./project --preset engineering-blue
uv run fsp check ./project
uv run fsp export ./project --formats svg,pdf,png,pptx --dpi 300
```

项目存在警告或没有可用图稿时，`check` 会返回非零退出码。若源图发生变化，请检查源图、同步项目后再运行检查。只想导出两张示例图时，在导出命令末尾加上 `--ids architecture,timeline`。

请先按照“快速开始”准备好命令行工具和渲染器。要安装技能，将整个 [`skills/figure-style-picker`](skills/figure-style-picker/) 文件夹复制到智能体可识别的技能目录，例如在支持项目级技能的环境中使用 `.agents/skills/`。重新加载智能体后，调用 `$figure-style-picker`。如果只使用一次，可让智能体直接阅读仓库中的 [SKILL.md](skills/figure-style-picker/SKILL.md)，并在当前仓库根目录执行其中的命令。

> 用示例图创建一个新项目，为四张图统一预览“仪表蓝”预设。保留原有文字与布局，检查结果并导出 SVG 和 PDF。

## 隐私

公开演示使用内置示例。处理私有图稿请使用本地应用，并让服务只监听本机回环地址。本地 `picker.json` 包含源文件引用和编辑状态，分享前请检查其中的敏感信息。安装时需要联网下载依赖和 Chromium。可选的 FigGenie 安装也需要联网。授予智能体访问私有图稿的权限前，请检查其数据共享设置。

## 路线图

| 计划版本 | 重点功能 |
| --- | --- |
| v0.2 | 图标和标签智能定位 |
| v0.3 | 科研图表与曲线样式 |
| v0.4 | 导入 PowerPoint 图稿 |
| v0.5 | 图形自动布局 |

## 参与贡献

开发与测试流程见[贡献指南](CONTRIBUTING.md)。版本变化见[更新日志](CHANGELOG.md)。需要私下报告漏洞时，请参阅[安全政策](SECURITY.md)。

## 致谢

感谢 **Sleepy Avacado** 开发 [FigGenie](https://github.com/Sleepy-Avacado/FigGenie-paper-diagram-skill)。Figure Style Picker 是独立的第三方配套工具，FigGenie 需单独安装。兼容性说明不代表双方存在隶属关系或官方背书。

## 许可证

本项目采用 [MIT 许可证](LICENSE)。依赖的许可证与署名信息见[第三方声明](THIRD_PARTY_NOTICES.md)。
