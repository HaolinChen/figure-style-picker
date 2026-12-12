# Third-party notices

Figure Style Picker is an independent companion to [FigGenie](https://github.com/Sleepy-Avacado/FigGenie-paper-diagram-skill) by Sleepy Avacado. FigGenie is installed separately and retains its own [MIT license](https://github.com/Sleepy-Avacado/FigGenie-paper-diagram-skill/blob/main/LICENSE). This repository does not bundle FigGenie, its templates, or its gallery.

Microsoft PowerPoint is optional, separately installed desktop software. On Windows it can render slide proofs and export PDF or PNG. Figure Style Picker does not redistribute Office. File dialogs use the Tk installation supplied with Python or the operating system.

The four diagrams in [examples](examples/) are original illustrations under this repository's [MIT license](LICENSE). Their font declarations refer to fonts available on the rendering system. No Arial font files are included. Rights to your imported figures, icons, and fonts remain with the respective owners.

## Software dependencies

See [uv.lock](uv.lock) and [pnpm-lock.yaml](frontend/pnpm-lock.yaml) for the resolved dependency trees. Each package retains its own license. Keep the applicable notices when distributing a built frontend or a packaged runtime.

| Component | Purpose | License |
| --- | --- | --- |
| [React and React DOM](https://github.com/facebook/react) | Interface | MIT |
| [Lucide React](https://github.com/lucide-icons/lucide) | Interface icons | ISC, with portions derived from Feather under MIT |
| [TypeScript](https://github.com/microsoft/TypeScript) | Type checking | Apache-2.0 |
| [Vite](https://github.com/vitejs/vite), [Vitest](https://github.com/vitest-dev/vitest), [jsdom](https://github.com/jsdom/jsdom) | Build and browser-side tests | MIT |
| [FastAPI](https://github.com/fastapi/fastapi), [watchfiles](https://github.com/samuelcolvin/watchfiles), [platformdirs](https://github.com/tox-dev/platformdirs) | Local service and project files | MIT |
| [Uvicorn](https://github.com/Kludex/uvicorn), [HTTPX](https://github.com/encode/httpx) | Server and test client | BSD-3-Clause |
| [SQLite](https://sqlite.org/copyright.html) | Local database | Public domain |
| [lxml](https://lxml.de/copyright.html), [tinycss2](https://github.com/Kozea/tinycss2) | XML and CSS processing | BSD-3-Clause |
| [defusedxml](https://github.com/tiran/defusedxml) | XML parsing | Python Software Foundation License |
| [FontTools](https://github.com/fonttools/fonttools), [python-pptx](https://github.com/scanny/python-pptx) | Fonts and slides | MIT |
| [Pillow](https://github.com/python-pillow/Pillow) | Raster images | MIT-CMU |
| [pypdf](https://github.com/py-pdf/pypdf) | PDF inspection | BSD-3-Clause |
| [Playwright](https://github.com/microsoft/playwright-python) | Local rendering | Apache-2.0 |
| [Chromium](https://chromium.googlesource.com/chromium/src/+/main/LICENSE) | Separately installed rendering browser | BSD-style and component-specific licenses |
| [pytest](https://github.com/pytest-dev/pytest) | Backend tests | MIT |

## React, React DOM, and Feather

MIT License

Copyright (c) Meta Platforms, Inc. and affiliates. (React and React DOM)

Copyright (c) 2013–2022 Cole Bemis (Feather portions of Lucide)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## Lucide

ISC License

Copyright (c) for portions of Lucide are held by Cole Bemis 2013-2022 as part of Feather (MIT). All other copyright (c) for Lucide are held by Lucide Contributors 2022.

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
