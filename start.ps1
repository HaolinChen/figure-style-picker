$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
foreach ($tool in @('uv','pnpm','node')) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { throw "Install $tool first. See README.md." }
}
uv sync --frozen
if ($LASTEXITCODE) { exit $LASTEXITCODE }
uv run --frozen playwright install chromium
if ($LASTEXITCODE) { exit $LASTEXITCODE }
pnpm --dir frontend install --frozen-lockfile
if ($LASTEXITCODE) { exit $LASTEXITCODE }
pnpm --dir frontend build
if ($LASTEXITCODE) { exit $LASTEXITCODE }
uv run --frozen fsp open @args
exit $LASTEXITCODE
