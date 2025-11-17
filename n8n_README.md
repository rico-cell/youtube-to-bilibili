# n8n 集成使用文档

## 📋 目录

- [快速开始](#快速开始)
- [架构说明](#架构说明)
- [API 文档](#api-文档)
- [工作流使用](#工作流使用)
- [常见问题](#常见问题)
- [故障排查](#故障排查)

---

## 🚀 快速开始

### 1. 前置准备

确保已安装：
- Docker & Docker Compose
- Git

### 2. 配置 Bilibili 凭证

编辑 `config.json`，填入你的 Bilibili Cookie：

```json
{
  "bilibili": {
    "sessdata": "你的_SESSDATA",
    "bili_jct": "你的_bili_jct",
    "buvid3": "你的_buvid3",
    "dedeuserid": "你的_DedeUserID"
  }
}
```

**获取方式：**
1. 登录 Bilibili
2. F12 打开开发者工具 → Application → Cookies
3. 复制对应的值

### 3. 启动服务

```bash
# 1. 启动所有服务（API + n8n + 数据库）
docker-compose -f docker-compose.n8n.yml up -d

# 2. 查看日志
docker-compose -f docker-compose.n8n.yml logs -f

# 3. 检查服务状态
docker-compose -f docker-compose.n8n.yml ps
```

### 4. 访问服务

- **n8n 界面:** http://localhost:5678
  - 用户名: `admin`
  - 密码: `n8n2024`（生产环境请修改 `.env.n8n`）

- **API 健康检查:** http://localhost:5000/api/health
- **n8n 专用 API 健康检查:** http://localhost:5000/api/n8n/health

### 5. 导入工作流

1. 访问 n8n: http://localhost:5678
2. 登录后，点击左侧菜单 **Workflows**
3. 点击右上角 **Import from File**
4. 导入以下工作流：
   - `n8n_workflows/single_video.json` - 单视频处理
   - `n8n_workflows/scheduled_sync.json` - 定时同步

### 6. 测试工作流

#### 测试单视频处理

```bash
# 方式 1: 通过 n8n Webhook
curl -X POST http://localhost:5678/webhook/youtube-to-bilibili \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    "whisper_model": "base"
  }'

# 方式 2: 直接调用 API
curl -X POST http://localhost:5000/api/n8n/process_video \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    "whisper_model": "base"
  }'
```

---

## 🏗️ 架构说明

### 系统组件

```
┌─────────────────────────────────────┐
│   n8n（编排层）                      │
│   - 触发器（Webhook/Cron）           │
│   - 流程控制（IF/Loop/Wait）         │
│   - 可视化监控                       │
└─────────────────────────────────────┘
              ↓ HTTP API
┌─────────────────────────────────────┐
│   Flask API（处理层）                │
│   - /api/n8n/process_video          │
│   - /api/n8n/task_status/{id}       │
│   - /api/n8n/batch_process          │
└─────────────────────────────────────┘
              ↓
┌─────────────────────────────────────┐
│   核心功能（Python 服务）            │
│   - yt-dlp 下载                      │
│   - Whisper 字幕生成                 │
│   - Argos 翻译                       │
│   - FFmpeg 处理                      │
│   - Bilibili 上传                    │
└─────────────────────────────────────┘
              ↓
┌─────────────────────────────────────┐
│   存储层                             │
│   - PostgreSQL（任务记录）           │
│   - 文件系统（视频/字幕）            │
└─────────────────────────────────────┘
```

### 工作流程

**单视频处理流程：**
```
[用户/定时器] 
    ↓
[n8n Webhook 触发]
    ↓
[调用 API 创建任务] → 返回 task_id
    ↓
[轮询任务状态]
    ├─ 未完成 → 等待 10 秒 → 继续轮询
    └─ 完成 → 检查结果
        ├─ 成功 → 返回 BV 号和链接
        └─ 失败 → 返回错误信息
```

---

## 📡 API 文档

### 基础 URL

```
http://localhost:5000/api/n8n
```

### 端点列表

#### 1. 健康检查

```http
GET /api/n8n/health
```

**响应示例：**
```json
{
  "status": "ok",
  "api_version": "1.0",
  "services": {
    "database": "ok",
    "bilibili": "ok"
  }
}
```

---

#### 2. 处理单个视频

```http
POST /api/n8n/process_video
```

**请求体：**
```json
{
  "url": "https://www.youtube.com/watch?v=VIDEO_ID",
  "whisper_model": "base",
  "callback_url": "http://n8n-webhook-url" // 可选
}
```

**参数说明：**
- `url` (必需): YouTube 视频 URL
- `whisper_model` (可选): Whisper 模型大小
  - `tiny` - 最快，质量一般
  - `base` - 默认，平衡速度和质量
  - `small` - 更好质量，稍慢
  - `medium` - 高质量，较慢
  - `large` - 最高质量，很慢
- `callback_url` (可选): 任务完成后回调的 Webhook URL

**响应示例：**
```json
{
  "success": true,
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "pending",
  "message": "Task created successfully",
  "poll_url": "/api/n8n/task_status/550e8400-e29b-41d4-a716-446655440000"
}
```

---

#### 3. 查询任务状态

```http
GET /api/n8n/task_status/{task_id}
```

**响应示例（进行中）：**
```json
{
  "success": true,
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "processing",
  "progress": 0.65,
  "message": "正在翻译字幕...",
  "error": null
}
```

**响应示例（完成）：**
```json
{
  "success": true,
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "completed",
  "progress": 1.0,
  "message": "上传成功",
  "result": {
    "bvid": "BV1Ab2uBEEzu",
    "url": "https://www.bilibili.com/video/BV1Ab2uBEEzu",
    "title": "视频标题",
    "has_chinese_dubbing": true
  },
  "error": null
}
```

**状态值说明：**
- `pending` - 等待处理
- `downloading` - 下载中
- `processing` - 处理中（字幕生成/翻译）
- `uploading` - 上传中
- `completed` - 完成
- `failed` - 失败

---

#### 4. 批量处理

```http
POST /api/n8n/batch_process
```

**请求体：**
```json
{
  "urls": [
    "https://www.youtube.com/watch?v=VIDEO_ID_1",
    "https://www.youtube.com/watch?v=VIDEO_ID_2"
  ],
  "whisper_model": "base",
  "callback_url": "http://..."
}
```

**响应示例：**
```json
{
  "success": true,
  "tasks": [
    {
      "task_id": "550e8400-e29b-41d4-a716-446655440001",
      "url": "https://www.youtube.com/watch?v=VIDEO_ID_1"
    },
    {
      "task_id": "550e8400-e29b-41d4-a716-446655440002",
      "url": "https://www.youtube.com/watch?v=VIDEO_ID_2"
    }
  ],
  "total": 2,
  "message": "Created 2 tasks successfully"
}
```

---

## 🔄 工作流使用

### 工作流 1: 单视频处理

**文件:** `n8n_workflows/single_video.json`

**功能:** 通过 Webhook 接收 YouTube URL，自动完成下载→字幕→翻译→上传流程

**使用方法:**

1. **激活工作流**
   - 在 n8n 中打开该工作流
   - 点击右上角 **Active** 开关

2. **获取 Webhook URL**
   - 点击 "Webhook 触发" 节点
   - 复制显示的 Webhook URL（通常是 `http://localhost:5678/webhook/youtube-to-bilibili`）

3. **调用 Webhook**
   ```bash
   curl -X POST http://localhost:5678/webhook/youtube-to-bilibili \
     -H "Content-Type: application/json" \
     -d '{
       "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
       "whisper_model": "base"
     }'
   ```

4. **查看执行结果**
   - 在 n8n 界面点击 **Executions**
   - 查看每个节点的执行状态和输出

---

### 工作流 2: 定时同步频道

**文件:** `n8n_workflows/scheduled_sync.json`

**功能:** 每天自动检查 YouTube 频道新视频，批量处理并上传

**配置步骤:**

1. **修改频道 ID**
   - 打开工作流
   - 点击 "定时触发" 节点
   - 在 "获取频道 RSS" 节点中，修改 `channel_id` 为你的 YouTube 频道 ID

   **获取频道 ID：**
   - 访问 YouTube 频道页
   - 查看 URL，格式为 `https://www.youtube.com/@CHANNEL_NAME` 或 `https://www.youtube.com/channel/CHANNEL_ID`
   - 如果是 `@` 格式，需要查看页面源代码找到实际的 `channel_id`

2. **调整触发时间**
   - 点击 "定时触发" 节点
   - 修改 `interval` 参数（默认每 24 小时）

3. **激活工作流**
   - 点击右上角 **Active** 开关

4. **手动测试**
   - 点击 **Execute Workflow** 按钮
   - 观察执行过程

---

## ❓ 常见问题

### Q1: n8n 无法访问 Flask API

**问题:** n8n 调用 `http://api:5000` 失败

**解决方案:**
1. 检查 Docker 网络连接：
   ```bash
   docker network inspect youtube-to-bilibili_ytb-network
   ```
2. 确认服务名称为 `api`（在 docker-compose 中定义）
3. 如果在 Windows 本地测试，可能需要使用 `http://host.docker.internal:5000`

---

### Q2: Whisper 模型下载慢

**问题:** 首次运行时 Whisper 需要下载模型，速度很慢

**解决方案:**
1. **预下载模型：**
   ```bash
   docker exec -it ytb-api python -c "import whisper; whisper.load_model('base')"
   ```
2. **挂载模型目录：**
   在 `docker-compose.n8n.yml` 中添加：
   ```yaml
   volumes:
     - ./models:/root/.cache/whisper
   ```

---

### Q3: 任务一直处于 pending 状态

**问题:** 创建任务后，状态不更新

**解决方案:**
1. 检查 API 日志：
   ```bash
   docker logs ytb-api -f
   ```
2. 确认异步任务线程是否启动
3. 检查数据库连接

---

### Q4: Bilibili 上传失败

**问题:** 凭证无效或上传被拒绝

**解决方案:**
1. **验证凭证：**
   ```bash
   curl http://localhost:5000/api/n8n/health
   ```
   查看 `bilibili` 状态

2. **重新获取 Cookie：**
   - 清除浏览器 Cookie
   - 重新登录 Bilibili
   - 复制最新的 Cookie 到 `config.json`

3. **检查视频合规性：**
   - 确保视频内容符合 Bilibili 社区规范
   - 标题和标签不含敏感词

---

## 🛠️ 故障排查

### 查看日志

```bash
# 查看所有服务日志
docker-compose -f docker-compose.n8n.yml logs -f

# 查看特定服务日志
docker logs ytb-api -f
docker logs n8n -f
docker logs ytb-postgres -f
```

### 重启服务

```bash
# 重启所有服务
docker-compose -f docker-compose.n8n.yml restart

# 重启特定服务
docker-compose -f docker-compose.n8n.yml restart api
```

### 清理并重建

```bash
# 停止并删除所有容器
docker-compose -f docker-compose.n8n.yml down

# 删除数据卷（谨慎！会删除所有数据）
docker-compose -f docker-compose.n8n.yml down -v

# 重新构建并启动
docker-compose -f docker-compose.n8n.yml up -d --build
```

### 手动测试 API

```bash
# 1. 健康检查
curl http://localhost:5000/api/health

# 2. n8n 健康检查
curl http://localhost:5000/api/n8n/health

# 3. 创建测试任务
curl -X POST http://localhost:5000/api/n8n/process_video \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    "whisper_model": "base"
  }'

# 4. 查询任务状态（替换 TASK_ID）
curl http://localhost:5000/api/n8n/task_status/TASK_ID
```

---

## 🔧 高级配置

### 自定义 Whisper 模型

修改 `.env.n8n`：
```bash
WHISPER_MODEL=medium  # 更高质量
```

### 启用代理（访问 YouTube）

修改 `config.json`：
```json
{
  "proxy": {
    "enabled": true,
    "http": "http://127.0.0.1:7890",
    "https": "http://127.0.0.1:7890"
  }
}
```

### 配置 GPU 加速

在 `docker-compose.n8n.yml` 中添加：
```yaml
services:
  api:
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
```

---

## 📞 支持

遇到问题？
1. 查看 [Issues](https://github.com/your-repo/issues)
2. 提交新 Issue
3. 查看项目文档：`README.md`

---

## 📄 许可证

MIT License
