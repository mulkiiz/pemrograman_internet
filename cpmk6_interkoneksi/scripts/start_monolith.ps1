# Menjalankan ElektroMart Arsitektur Monolitik (Port 8000)
$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
$PythonExe = Join-Path $RootDir ".venv\Scripts\python.exe"
$MonolithDir = Join-Path $RootDir "monolith"

if (-not (Test-Path $PythonExe)) {
    Write-Error "Virtual environment belum dibuat. Jalankan: python -m venv .venv"
}

Write-Host "Menjalankan ElektroMart Monolitik di http://127.0.0.1:8000/docs ..." -ForegroundColor Cyan
Set-Location $MonolithDir
& $PythonExe -m uvicorn main:app --reload --port 8000
