$ErrorActionPreference = "Stop"

Write-Host "=== [1/3] Ruff Lint ===" -ForegroundColor Cyan
uv run ruff check .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "=== [2/3] Ruff Format Check ===" -ForegroundColor Cyan
uv run ruff format --check .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "=== [3/3] Pytest Harness Suite ===" -ForegroundColor Cyan
uv run pytest
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "=== ALL HARNESS CHECKS PASSED ===" -ForegroundColor Green
