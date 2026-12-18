# 开发模式：同时启动后端(8010) 与 Vite dev(5180)
# 用法：powershell -File scripts\dev.ps1
$root = Split-Path $PSScriptRoot -Parent
$py = 'D:\python312\python.exe'

# 后端
$backend = Start-Process -FilePath $py -ArgumentList '-X','utf8','backend\run.py' -WorkingDirectory $root -PassThru -WindowStyle Minimized
Write-Host "[dev] backend pid=$($backend.Id) → http://127.0.0.1:8010" -ForegroundColor Cyan

# 前端（阻塞，Ctrl+C 结束时一并停后端）
Push-Location (Join-Path $root 'frontend')
try {
  npm run dev
} finally {
  Pop-Location
  if (-not $backend.HasExited) { Stop-Process -Id $backend.Id -Force }
  Write-Host '[dev] backend stopped' -ForegroundColor DarkGray
}
