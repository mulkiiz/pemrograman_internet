# Menjalankan 4 proses Arsitektur Microservis ElektroMart (8001, 8002, 8003, 8080)
$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
$PythonExe = Join-Path $RootDir ".venv\Scripts\python.exe"
$PidFile = Join-Path $RootDir ".microservices.pids"

if (-not (Test-Path $PythonExe)) {
    Write-Error "Virtual environment belum dibuat. Jalankan: python -m venv .venv"
}

if (Test-Path $PidFile) {
    Write-Host "Menghentikan proses microservis sebelumnya..." -ForegroundColor Yellow
    & (Join-Path $PSScriptRoot "stop_microservices.ps1")
}

$Services = @(
    @{ Name = "identity_service"; Dir = "microservices\identity_service"; Port = 8001 },
    @{ Name = "catalog_service";  Dir = "microservices\catalog_service";  Port = 8002 },
    @{ Name = "order_service";    Dir = "microservices\order_service";    Port = 8003 },
    @{ Name = "gateway";          Dir = "microservices\gateway";          Port = 8080 }
)

$Pids = @()
foreach ($svc in $Services) {
    $WorkDir = Join-Path $RootDir $svc.Dir
    $LogOut = Join-Path $RootDir "$($svc.Name).log"
    $LogErr = Join-Path $RootDir "$($svc.Name).err.log"
    $Proc = Start-Process -FilePath $PythonExe `
        -ArgumentList "-m", "uvicorn", "main:app", "--port", "$($svc.Port)" `
        -WorkingDirectory $WorkDir `
        -RedirectStandardOutput $LogOut `
        -RedirectStandardError $LogErr `
        -WindowStyle Minimized `
        -PassThru
    $Pids += $Proc.Id
    Write-Host "Menjalankan $($svc.Name) pada port $($svc.Port) (PID: $($Proc.Id))" -ForegroundColor Green
}

$Pids | Set-Content -Path $PidFile
Write-Host ""
Write-Host "Semua service aktif! Buka API Gateway Swagger UI di: http://127.0.0.1:8080/docs" -ForegroundColor Cyan
Write-Host "Untuk menghentikan semua service, jalankan: .\scripts\stop_microservices.ps1" -ForegroundColor Gray
