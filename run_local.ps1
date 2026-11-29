param([string]$PythonPath = $env:ORBITILL_PYTHON)
$ErrorActionPreference = 'Stop'
$platformRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$env:PYTHONPATH = @(
  (Join-Path $platformRoot '.local-python'),
  (Join-Path $platformRoot 'modules\earthsync_runtime'),
  (Join-Path $platformRoot 'modules\aquasense_runtime'),
  (Join-Path $platformRoot 'modules\terralens_runtime'),
  $platformRoot
) -join [IO.Path]::PathSeparator

if (-not $PythonPath) {
  $python = Get-Command python -ErrorAction SilentlyContinue
  if ($python -and $python.Source -notlike '*\Microsoft\WindowsApps\python.exe') { $PythonPath = $python.Source }
}
if (-not $PythonPath) {
  $nodeCommand = Get-Command node -ErrorAction SilentlyContinue
  if ($nodeCommand) {
    $runtimeDependencies = Split-Path (Split-Path (Split-Path $nodeCommand.Source))
    $bundledPython = Join-Path $runtimeDependencies 'python\python.exe'
    if (Test-Path -LiteralPath $bundledPython) { $PythonPath = $bundledPython }
  }
}
if (-not $PythonPath) { throw 'Python 3.11 or newer is required. Pass -PythonPath with its executable path.' }
Set-Location $platformRoot
$localPort = if ($env:PORT) { $env:PORT } else { '8400' }
Write-Host "ORBITILL: http://127.0.0.1:$localPort/"
Write-Host "Command Center: http://127.0.0.1:$localPort/plot.html"
Write-Host "RootShift demo: http://127.0.0.1:$localPort/planner.html"
Write-Host "TerraLens: http://127.0.0.1:$localPort/terralens/"
& $PythonPath -B -m services.science_api.server
