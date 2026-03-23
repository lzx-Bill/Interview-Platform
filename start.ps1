# Interview Platform - PowerShell 启动脚本
$ErrorActionPreference = "Stop"

try {
    [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
} catch {}

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  AI 面试平台 - 启动中..." -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

$rootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $rootDir

# 检查 python
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    Write-Host "错误: 未找到 python，请确保 Python 已安装并在 PATH 中" -ForegroundColor Red
    exit 1
}

# 检查 npm
$npmCmd = Get-Command npm -ErrorAction SilentlyContinue
if (-not $npmCmd) {
    Write-Host "错误: 未找到 npm，请确保 Node.js 已安装并在 PATH 中" -ForegroundColor Red
    exit 1
}

# 检查端口是否被占用
$port8000 = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
if ($port8000) {
    Write-Host "警告: 端口 8000 已被占用 (PID: $($port8000[0].OwningProcess))，先停止旧服务..." -ForegroundColor Red
    Write-Host "请先运行 .\stop.ps1 或手动释放端口后重试" -ForegroundColor Red
    exit 1
}
$port5173 = Get-NetTCPConnection -LocalPort 5173 -State Listen -ErrorAction SilentlyContinue
if ($port5173) {
    Write-Host "警告: 端口 5173 已被占用 (PID: $($port5173[0].OwningProcess))，先停止旧服务..." -ForegroundColor Red
    Write-Host "请先运行 .\stop.ps1 或手动释放端口后重试" -ForegroundColor Red
    exit 1
}

# 启动后端 - 在新窗口中运行
Write-Host "[1/2] 启动后端服务 (FastAPI)..." -ForegroundColor Yellow
Start-Process cmd -ArgumentList "/c", "title Interview-Backend && cd /d `"$rootDir`" && python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload"

# 等待后端启动
Write-Host "      等待后端就绪..." -ForegroundColor Gray
Start-Sleep -Seconds 3

# 启动前端 - 在新窗口中运行
Write-Host "[2/2] 启动前端服务 (Vite)..." -ForegroundColor Yellow
$frontendDir = Join-Path $rootDir "frontend"
Start-Process cmd -ArgumentList "/c", "title Interview-Frontend && cd /d `"$frontendDir`" && npm run dev"

Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host "  服务已启动:" -ForegroundColor Green
Write-Host "  后端: http://localhost:8000" -ForegroundColor White
Write-Host "  前端: http://localhost:5173" -ForegroundColor White
Write-Host "  API文档: http://localhost:8000/docs" -ForegroundColor White
Write-Host "========================================" -ForegroundColor Green
Write-Host ""
Write-Host "提示: 使用 .\stop.ps1 停止所有服务" -ForegroundColor Gray
Write-Host ""

# 自动打开浏览器
Start-Sleep -Seconds 3
Start-Process "http://localhost:5173"
