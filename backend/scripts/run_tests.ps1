# ==========================================================
# run_tests.ps1 - Jalankan unit test backend secara aman
# ==========================================================
# Skrip ini memaksa ENV_FILE=.env.test dan memvalidasi lewat
# test_guard.py agar tes tidak pernah menyentuh database .env.
#
# Cara pakai (dari root repo atau folder backend/):
#   powershell -ExecutionPolicy Bypass -File backend\scripts\run_tests.ps1
# ==========================================================

$backendDir = Split-Path -Parent $PSScriptRoot
$pythonExe = Join-Path $backendDir "venv\Scripts\python.exe"

Write-Host "=====================================" -ForegroundColor Cyan
Write-Host " TKA TRYOUT - TEST RUNNER            " -ForegroundColor Cyan
Write-Host "=====================================" -ForegroundColor Cyan
Write-Host ""

if (-not (Test-Path $pythonExe)) {
    Write-Host "[GAGAL] Python venv tidak ditemukan di $pythonExe" -ForegroundColor Red
    exit 1
}

$env:ENV_FILE = ".env.test"

Push-Location $backendDir
try {
    & $pythonExe "test_guard.py"
    if ($LASTEXITCODE -ne 0) {
        Write-Host ""
        Write-Host "[DIBATALKAN] Pengaman database tes menolak eksekusi." -ForegroundColor Red
        exit $LASTEXITCODE
    }

    Write-Host ""
    Write-Host "Menjalankan unit test..." -ForegroundColor Cyan
    & $pythonExe -m unittest discover -s . -p "test_*.py" -v
    $exitCode = $LASTEXITCODE
} finally {
    Pop-Location
}

Write-Host ""
if ($exitCode -eq 0) {
    Write-Host "[SUKSES] Semua test LULUS." -ForegroundColor Green
} else {
    Write-Host "[GAGAL] Ada test yang TIDAK LULUS." -ForegroundColor Red
}

exit $exitCode
