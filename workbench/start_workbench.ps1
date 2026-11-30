$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root
$listener = Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue
if ($listener) {
    Start-Process 'http://127.0.0.1:8765/'
    Write-Output 'Workbench already running: http://127.0.0.1:8765/'
} else {
    python server.py --port 8765 --open
}
