# Interview Platform - PowerShell 停止脚本
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$Host.UI.RawUI.WindowTitle = "Interview Platform - 停止"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  AI 面试平台 - 停止服务..." -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

# 停止后端 (uvicorn on port 8000)
Write-Host "[1/2] 停止后端服务..." -ForegroundColor Yellow
$backendConns = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
foreach ($conn in $backendConns) {
    Stop-Process -Id $conn.OwningProcess -Force -ErrorAction SilentlyContinue
}

# 停止前端 (vite/node on port 5173)
Write-Host "[2/2] 停止前端服务..." -ForegroundColor Yellow
$frontendConns = Get-NetTCPConnection -LocalPort 5173 -State Listen -ErrorAction SilentlyContinue
foreach ($conn in $frontendConns) {
    Stop-Process -Id $conn.OwningProcess -Force -ErrorAction SilentlyContinue
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host "  所有服务已停止" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
