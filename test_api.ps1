# n8n API 测试脚本
# 用于快速测试 API 端点

Write-Host "================================" -ForegroundColor Cyan
Write-Host "n8n API 测试工具" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan
Write-Host ""

$API_BASE = "http://localhost:5000"

# 测试 1: 健康检查
Write-Host "测试 1: API 健康检查" -ForegroundColor Yellow
Write-Host "URL: $API_BASE/api/health" -ForegroundColor Gray
try {
    $response = Invoke-RestMethod -Uri "$API_BASE/api/health" -Method Get
    Write-Host "✅ 成功" -ForegroundColor Green
    $response | ConvertTo-Json
} catch {
    Write-Host "❌ 失败: $_" -ForegroundColor Red
}
Write-Host ""

# 测试 2: n8n 健康检查
Write-Host "测试 2: n8n API 健康检查" -ForegroundColor Yellow
Write-Host "URL: $API_BASE/api/n8n/health" -ForegroundColor Gray
try {
    $response = Invoke-RestMethod -Uri "$API_BASE/api/n8n/health" -Method Get
    Write-Host "✅ 成功" -ForegroundColor Green
    $response | ConvertTo-Json
} catch {
    Write-Host "❌ 失败: $_" -ForegroundColor Red
}
Write-Host ""

# 测试 3: 创建任务（示例）
Write-Host "测试 3: 创建处理任务（示例 - 不会实际执行）" -ForegroundColor Yellow
Write-Host "如需测试，请取消注释下方代码并替换真实的 YouTube URL" -ForegroundColor Gray
Write-Host ""

<#
$body = @{
    url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    whisper_model = "base"
} | ConvertTo-Json

Write-Host "POST $API_BASE/api/n8n/process_video" -ForegroundColor Gray
try {
    $response = Invoke-RestMethod -Uri "$API_BASE/api/n8n/process_video" -Method Post -Body $body -ContentType "application/json"
    Write-Host "✅ 任务已创建" -ForegroundColor Green
    $response | ConvertTo-Json
    
    # 保存 task_id 用于后续查询
    $taskId = $response.task_id
    Write-Host ""
    Write-Host "查询任务状态: GET $API_BASE/api/n8n/task_status/$taskId" -ForegroundColor Gray
    
} catch {
    Write-Host "❌ 失败: $_" -ForegroundColor Red
}
#>

Write-Host ""
Write-Host "================================" -ForegroundColor Cyan
Write-Host "测试完成" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "📌 提示:" -ForegroundColor Yellow
Write-Host "   - 取消注释'测试 3'的代码来实际创建任务" -ForegroundColor Gray
Write-Host "   - 替换为真实的 YouTube URL" -ForegroundColor Gray
Write-Host "   - 确保已配置 Bilibili 凭证" -ForegroundColor Gray
Write-Host ""
