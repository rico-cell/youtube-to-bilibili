#!/bin/bash

# n8n API 测试脚本（使用 curl）
# 适用于 Linux/Mac/Windows (Git Bash)

API_BASE="http://localhost:5000"

echo "================================"
echo "n8n API 测试工具"
echo "================================"
echo ""

# 颜色定义
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
GRAY='\033[0;37m'
NC='\033[0m' # No Color

# 测试 1: 健康检查
echo -e "${YELLOW}测试 1: API 健康检查${NC}"
echo -e "${GRAY}URL: $API_BASE/api/health${NC}"
response=$(curl -s -w "\nHTTP_CODE:%{http_code}" "$API_BASE/api/health")
http_code=$(echo "$response" | grep "HTTP_CODE" | cut -d':' -f2)

if [ "$http_code" == "200" ]; then
    echo -e "${GREEN}✅ 成功${NC}"
    echo "$response" | sed '/HTTP_CODE/d' | jq '.' 2>/dev/null || echo "$response" | sed '/HTTP_CODE/d'
else
    echo -e "${RED}❌ 失败 (HTTP $http_code)${NC}"
fi
echo ""

# 测试 2: n8n 健康检查
echo -e "${YELLOW}测试 2: n8n API 健康检查${NC}"
echo -e "${GRAY}URL: $API_BASE/api/n8n/health${NC}"
response=$(curl -s -w "\nHTTP_CODE:%{http_code}" "$API_BASE/api/n8n/health")
http_code=$(echo "$response" | grep "HTTP_CODE" | cut -d':' -f2)

if [ "$http_code" == "200" ]; then
    echo -e "${GREEN}✅ 成功${NC}"
    echo "$response" | sed '/HTTP_CODE/d' | jq '.' 2>/dev/null || echo "$response" | sed '/HTTP_CODE/d'
else
    echo -e "${RED}❌ 失败 (HTTP $http_code)${NC}"
fi
echo ""

# 测试 3: 创建任务（示例，默认注释）
echo -e "${YELLOW}测试 3: 创建处理任务（示例 - 默认不执行）${NC}"
echo -e "${GRAY}如需测试，请取消注释下方代码并替换真实的 YouTube URL${NC}"
echo ""

: <<'COMMENT'
# 取消注释以下代码来实际测试创建任务

YOUTUBE_URL="https://www.youtube.com/watch?v=dQw4w9WgXcQ"

echo -e "${GRAY}POST $API_BASE/api/n8n/process_video${NC}"
response=$(curl -s -w "\nHTTP_CODE:%{http_code}" -X POST "$API_BASE/api/n8n/process_video" \
    -H "Content-Type: application/json" \
    -d "{\"url\": \"$YOUTUBE_URL\", \"whisper_model\": \"base\"}")

http_code=$(echo "$response" | grep "HTTP_CODE" | cut -d':' -f2)

if [ "$http_code" == "201" ]; then
    echo -e "${GREEN}✅ 任务已创建${NC}"
    task_data=$(echo "$response" | sed '/HTTP_CODE/d')
    echo "$task_data" | jq '.' 2>/dev/null || echo "$task_data"
    
    # 提取 task_id
    task_id=$(echo "$task_data" | jq -r '.task_id' 2>/dev/null)
    
    if [ -n "$task_id" ] && [ "$task_id" != "null" ]; then
        echo ""
        echo -e "${YELLOW}查询任务状态:${NC}"
        echo -e "${GRAY}curl $API_BASE/api/n8n/task_status/$task_id${NC}"
        echo ""
        
        # 轮询任务状态（最多 5 次）
        for i in {1..5}; do
            echo "第 $i 次查询..."
            status_response=$(curl -s "$API_BASE/api/n8n/task_status/$task_id")
            echo "$status_response" | jq '.' 2>/dev/null || echo "$status_response"
            
            status=$(echo "$status_response" | jq -r '.status' 2>/dev/null)
            if [ "$status" == "completed" ] || [ "$status" == "failed" ]; then
                echo -e "${GREEN}任务已结束，状态: $status${NC}"
                break
            fi
            
            echo "等待 10 秒..."
            sleep 10
        done
    fi
else
    echo -e "${RED}❌ 失败 (HTTP $http_code)${NC}"
    echo "$response" | sed '/HTTP_CODE/d'
fi
COMMENT

echo ""
echo "================================"
echo "测试完成"
echo "================================"
echo ""
echo -e "${YELLOW}📌 提示:${NC}"
echo -e "${GRAY}   - 取消注释'测试 3'的代码来实际创建任务${NC}"
echo -e "${GRAY}   - 替换为真实的 YouTube URL${NC}"
echo -e "${GRAY}   - 确保已配置 Bilibili 凭证${NC}"
echo ""
