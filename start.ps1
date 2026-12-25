$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (!(Test-Path ".venv/Scripts/python.exe")) {
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Python environment creation failed" }
}
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed" }
if (!(Test-Path ".env")) { Copy-Item ".env.example" ".env" }
Write-Host "Open http://127.0.0.1:8001 in your browser"
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8001
