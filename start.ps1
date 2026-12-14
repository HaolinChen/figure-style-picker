$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'

# A built workbench runs with Python and Playwright's bundled runtime.
# Node.js and pnpm are needed only to build the web assets.
function Test-PickerFrontend {
    $index = 'frontend/dist/index.html'
    $engine = 'frontend/dist/engine/renderer.js'
    if (!(Test-Path -LiteralPath $index -PathType Leaf) -or
        !(Test-Path -LiteralPath $engine -PathType Leaf)) { return $false }
    $assets = [regex]::Matches((Get-Content -LiteralPath $index -Raw), '"\./(assets/[^"]+)"')
    if (!$assets.Count) { return $false }
    foreach ($asset in $assets) {
        if (!(Test-Path -LiteralPath (Join-Path 'frontend/dist' $asset.Groups[1].Value) -PathType Leaf)) {
            return $false
        }
    }
    $built = (Get-Item -LiteralPath $index).LastWriteTimeUtc
    $inputs = 'frontend/src', 'frontend/index.html', 'frontend/vite.config.ts',
              'frontend/package.json', 'frontend/pnpm-lock.yaml', 'examples'
    $newer = Get-ChildItem -LiteralPath $inputs -File -Recurse |
        Where-Object { $_.LastWriteTimeUtc -gt $built } | Select-Object -First 1
    return !$newer
}

if (!(Test-PickerFrontend)) {
    foreach ($tool in @('node','pnpm')) {
        if (!(Get-Command $tool -ErrorAction SilentlyContinue)) {
            throw "The frontend needs a build. Install Node.js and pnpm first. See README.md."
        }
    }
    pnpm --dir frontend install --frozen-lockfile
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    pnpm --dir frontend build
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
}

$ready = Test-Path -LiteralPath $python -PathType Leaf
if ($ready) {
    & $python -B -c "import tkinter, uvicorn, pptx; from backend import cli, api; from playwright.sync_api import sync_playwright"
    $ready = $LASTEXITCODE -eq 0
}
if (!$ready) {
    if (!(Get-Command uv -ErrorAction SilentlyContinue)) { throw 'Install uv first. See README.md.' }
    uv sync --frozen
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
}
& $python -B -c @'
from pathlib import Path
from playwright.sync_api import sync_playwright
with sync_playwright() as runtime:
    raise SystemExit(0 if Path(runtime.chromium.executable_path).is_file() else 1)
'@
if ($LASTEXITCODE) {
    & $python -m playwright install chromium
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
}
& $python -m backend.cli open @args
exit $LASTEXITCODE
