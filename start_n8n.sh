#!/bin/bash

# n8n 集成快速启动脚本
echo "================================"
echo "YouTube to Bilibili + n8n"
echo "快速启动脚本"
echo "================================"
echo ""

# 检查 Docker 是否安装
if ! command -v docker &> /dev/null; then
    echo "❌ 错误: Docker 未安装"
    echo "请先安装 Docker: https://docs.docker.com/get-docker/"
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo "❌ 错误: Docker Compose 未安装"
    echo "请先安装 Docker Compose: https://docs.docker.com/compose/install/"
    exit 1
fi

echo "✅ Docker 环境检查通过"
echo ""

# 检查 config.json 是否存在
if [ ! -f "config.json" ]; then
    echo "⚠️  警告: config.json 不存在"
    echo "正在从 config.example.json 创建..."
    cp config.example.json config.json
    echo "✅ config.json 已创建"
    echo ""
    echo "⚠️  请编辑 config.json 填入你的 Bilibili 凭证后再继续"
    echo "   - sessdata"
    echo "   - bili_jct"
    echo "   - buvid3"
    echo "   - dedeuserid"
    echo ""
    read -p "按 Enter 继续（确保已配置凭证）..."
fi

echo "================================"
echo "正在启动服务..."
echo "================================"
echo ""

# 启动 Docker Compose
docker-compose -f docker-compose.n8n.yml up -d

echo ""
echo "================================"
echo "服务启动中，请稍候..."
echo "================================"
echo ""

# 等待服务启动
sleep 10

# 检查服务状态
echo "检查服务状态..."
docker-compose -f docker-compose.n8n.yml ps

echo ""
echo "================================"
echo "✅ 服务启动完成！"
echo "================================"
echo ""
echo "📌 访问地址："
echo "   - n8n 界面:    http://localhost:5678"
echo "   - API 健康检查: http://localhost:5000/api/health"
echo "   - n8n API:     http://localhost:5000/api/n8n/health"
echo ""
echo "🔑 n8n 登录凭证："
echo "   - 用户名: admin"
echo "   - 密码:   n8n2024"
echo ""
echo "📖 下一步："
echo "   1. 访问 n8n 界面并登录"
echo "   2. 导入工作流:"
echo "      - n8n_workflows/single_video.json"
echo "      - n8n_workflows/scheduled_sync.json"
echo "   3. 激活工作流"
echo "   4. 测试 Webhook"
echo ""
echo "📚 详细文档: n8n_README.md"
echo ""
echo "查看日志: docker-compose -f docker-compose.n8n.yml logs -f"
echo "停止服务: docker-compose -f docker-compose.n8n.yml down"
echo ""
