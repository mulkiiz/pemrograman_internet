# Menghentikan seluruh proses Microservis ElektroMart yang dijalankan oleh start_microservices.ps1
$RootDir = Split-Path -Parent $PSScriptRoot
$PidFile = Join-Path $RootDir ".microservices.pids"

if (-not (Test-Path $PidFile)) {
    Write-Host "Tidak ada file .microservices.pids. Tidak ada proses yang dihentikan." -ForegroundColor Yellow
    exit 0
}

$Pids = Get-Content -Path $PidFile | Where-Object { $_ -match "^\d+$" }
foreach ($ProcId in $Pids) {
    $proc = Get-Process -Id ([int]$ProcId) -ErrorAction SilentlyContinue
    if ($null -ne $proc) {
        & taskkill /F /T /PID $ProcId 2>$null | Out-Null
        Write-Host "Menghentikan pohon proses PID $ProcId ($($proc.ProcessName))" -ForegroundColor Yellow
    }
}

Remove-Item -Path $PidFile -Force -ErrorAction SilentlyContinue
Write-Host "Seluruh service microservis telah dihentikan." -ForegroundColor Green
