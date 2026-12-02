param(
    [switch]$Configure,
    [switch]$VerifyOnly,
    [switch]$Help
)
$ErrorActionPreference = 'Stop'
$lsrProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $lsrProjectRoot
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$env:UV_CACHE_DIR = Join-Path $lsrProjectRoot '.cache\uv'
$lsrPython = Join-Path $lsrProjectRoot '.venv\Scripts\python.exe'

try {
    if (-not (Test-Path -LiteralPath $lsrPython)) {
        $lsrUv = Get-Command uv -ErrorAction SilentlyContinue
        if (-not $lsrUv) {
            throw 'Python environment missing. Install uv or create a Python 3.12+ .venv first.'
        }
        $env:UV_PYTHON_INSTALL_DIR = Join-Path $lsrProjectRoot '.cache\python'
        $env:UV_PYTHON_BIN_DIR = Join-Path $lsrProjectRoot '.cache\python-bin'
        & $lsrUv.Source venv --python 3.12 .venv
        if ($LASTEXITCODE -ne 0) { throw 'Creating the local Python environment failed.' }
    }
    & $lsrPython -c 'import sys; sys.exit(0 if sys.version_info >= (3,12) else 1)'
    if ($LASTEXITCODE -ne 0) { throw 'The existing .venv requires Python 3.12 or later.' }
    $ErrorActionPreference = 'Continue'
    & $lsrPython -c 'import httpx, pydantic; assert int(pydantic.__version__.split(chr(46))[0]) == 2' >$null 2>&1
    $lsrDependencyExit = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    if ($lsrDependencyExit -ne 0) {
        $lsrUv = Get-Command uv -ErrorAction SilentlyContinue
        if ($lsrUv) {
            & $lsrUv.Source pip install --python $lsrPython -e .
        } else {
            & $lsrPython -m pip install --cache-dir (Join-Path $lsrProjectRoot '.cache\pip') -e .
        }
        if ($LASTEXITCODE -ne 0) { throw 'Installing project dependencies failed.' }
    }
    $lsrArguments = @((Join-Path $PSScriptRoot 'launch_lsr.py'), '--project', $lsrProjectRoot)
    if ($Configure) { $lsrArguments += '--configure' }
    if ($VerifyOnly) { $lsrArguments += '--verify-only' }
    if ($Help) { $lsrArguments += '--help' }
    & $lsrPython @lsrArguments
    exit $LASTEXITCODE
} catch {
    Write-Host 'LSR startup failed. Check the local Python environment and directory permissions.'
    exit 1
}
