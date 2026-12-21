$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
  python -m phipopulation.observatory @args
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
  Pop-Location
}
