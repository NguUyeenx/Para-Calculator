param([switch]$Setup)
$ErrorActionPreference = 'Stop'
$projectDirectory = $PSScriptRoot
$pythonExecutable = Join-Path $projectDirectory '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonExecutable)) {
    python -m venv (Join-Path $projectDirectory '.venv')
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python virtual environment.' }
    $Setup = $true
}
if ($Setup) {
    $runtimeRequirements = Join-Path $projectDirectory 'requirements-runtime.lock.txt'
    & $pythonExecutable -m pip install -r $runtimeRequirements
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
}
& $pythonExecutable (Join-Path $projectDirectory 'main.py')
exit $LASTEXITCODE
