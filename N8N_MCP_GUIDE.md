# 使用 n8n MCP 工具搭建工作流指南

## 📋 目录
- [方法 1: 手动导入（推荐）](#方法-1手动导入推荐)
- [方法 2: 使用 n8n API（高级）](#方法-2使用-n8n-api高级)
- [工作流说明](#工作流说明)
- [测试与调试](#测试与调试)

---

## 方法 1: 手动导入（推荐）

### 步骤 1: 启动 n8n

```bash
# Windows
start_n8n.bat

# Linux/Mac
./start_n8n.sh
```

### 步骤 2: 访问 n8n 界面

打开浏览器访问: http://localhost:5678

**登录凭证:**
- 用户名: `admin`
- 密码: `n8n2024`

### 步骤 3: 导入工作流

#### 方式 A: 通过界面导入

1. 点击左侧菜单 **Workflows**
2. 点击右上角 **➕ Add workflow**
3. 点击右上角菜单 `⋮` → **Import from file**
4. 选择工作流文件:
   - `n8n_workflows/single_video.json` - 单视频处理
   - `n8n_workflows/scheduled_sync.json` - 定时同步
5. 点击 **Import**

#### 方式 B: 通过 JSON 粘贴

1. 创建新工作流
2. 点击右上角菜单 `⋮` → **Import from JSON**
3. 复制工作流 JSON 内容并粘贴
4. 点击 **Import**

### 步骤 4: 激活工作流

1. 打开导入的工作流
2. 点击右上角 **Active** 开关（变为绿色）
3. 工作流现已激活并可接收触发

---

## 方法 2: 使用 n8n API（高级）

### 前置条件

确保 n8n 配置了 API 访问：

1. 编辑 `.env.n8n`:
   ```bash
   N8N_API_URL=http://localhost:5678/api/v1
   N8N_API_KEY=your_api_key_here
   ```

2. 在 n8n 中生成 API Key:
   - 访问 http://localhost:5678/settings/api
   - 创建新的 API Key
   - 复制并保存到 `.env.n8n`

### 使用 n8n MCP 工具创建工作流

```python
# 示例：使用 n8n MCP 工具
# 注意：这需要在支持 MCP 的环境中运行

# 1. 读取工作流文件
workflow_json = read_json_file('n8n_workflows/single_video.json')

# 2. 使用 MCP 工具创建工作流
result = n8n_create_workflow(
    name="YouTube to Bilibili - 单视频处理",
    nodes=workflow_json['nodes'],
    connections=workflow_json['connections']
)

# 3. 激活工作流
# 通过 n8n API 或界面手动激活
```

---

## 工作流说明

### 工作流 1: 单视频处理

**文件:** `n8n_workflows/single_video.json`

**节点列表:**

| 节点 | 类型 | 说明 |
|-----|------|-----|
| Webhook 触发 | `webhook` | 接收 POST 请求触发工作流 |
| 创建处理任务 | `httpRequest` | 调用 `/api/n8n/process_video` 创建任务 |
| 提取任务 ID | `set` | 提取 task_id 用于后续查询 |
| 查询任务状态 | `httpRequest` | 查询任务进度 |
| 检查是否完成 | `if` | 判断任务是否完成 |
| 等待 10 秒 | `wait` | 未完成则等待后重新查询 |
| 检查是否成功 | `if` | 判断任务是否成功 |
| 成功响应 | `set` | 格式化成功响应 |
| 失败响应 | `set` | 格式化失败响应 |
| 合并结果 | `merge` | 合并成功/失败分支 |

**工作流程:**

```
[Webhook] → [创建任务] → [提取 ID] → [查询状态]
                                           ↓
                                      [是否完成?]
                                       /         \
                                      是          否
                                      ↓           ↓
                                 [是否成功?]   [等待 10秒]
                                  /      \        ↓
                                成功     失败    [重新查询]
                                 ↓       ↓
                              [成功响应] [失败响应]
                                  \      /
                                   [合并]
```

**配置节点:**

1. **Webhook 触发** (已配置)
   - HTTP Method: POST
   - Path: `youtube-to-bilibili`
   - Respond: When Last Node Finishes

2. **创建处理任务** (需要检查)
   - URL: `http://api:5000/api/n8n/process_video`
   - Method: POST
   - Body: JSON
   - 表达式: `{{ JSON.stringify({ url: $json.body.url, whisper_model: $json.body.whisper_model || 'base' }) }}`

3. **查询任务状态** (需要检查)
   - URL: `http://api:5000/api/n8n/task_status/{{ $json.task_id }}`
   - Method: GET

4. **等待节点** (已配置)
   - Resume: After Time Interval
   - Amount: 10
   - Unit: seconds

---

### 工作流 2: 定时同步频道

**文件:** `n8n_workflows/scheduled_sync.json`

**节点列表:**

| 节点 | 类型 | 说明 |
|-----|------|-----|
| 定时触发 | `scheduleTrigger` | 每天定时执行 |
| 获取频道 RSS | `httpRequest` | 获取 YouTube RSS |
| 解析 XML | `xml` | 解析 RSS XML |
| 拆分视频列表 | `splitOut` | 拆分为单个视频 |
| 过滤最近 7 天 | `if` | 只处理最新视频 |
| 创建处理任务 | `httpRequest` | 为每个视频创建任务 |
| 等待 5 分钟 | `wait` | 避免频繁上传 |
| 查询任务状态 | `httpRequest` | 检查任务进度 |
| 检查是否完成 | `if` | 判断完成状态 |
| 汇总结果 | `merge` | 合并所有结果 |
| 生成摘要 | `aggregate` | 生成统计摘要 |

**配置说明:**

1. **修改频道 ID**
   - 打开 "获取频道 RSS" 节点
   - 修改 URL 中的 `channel_id` 参数

2. **调整时间**
   - 打开 "定时触发" 节点
   - 修改 `interval` (默认 24 小时)

---

## 测试与调试

### 1. 测试 Webhook 触发

```bash
# 使用 curl 测试
curl -X POST http://localhost:5678/webhook/youtube-to-bilibili \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    "whisper_model": "base"
  }'
```

**预期响应:**
```json
{
  "status": "success",
  "message": "视频已成功上传到 Bilibili！BV号: BVxxxxxxxxxx",
  "bvid": "BVxxxxxxxxxx",
  "url": "https://www.bilibili.com/video/BVxxxxxxxxxx"
}
```

### 2. 查看执行日志

1. 在 n8n 界面点击 **Executions**
2. 找到最近的执行记录
3. 点击查看详细日志
4. 检查每个节点的输入/输出

### 3. 调试节点

#### 检查 HTTP Request 节点

1. 打开节点设置
2. 点击 **Test step**
3. 查看请求/响应详情
4. 检查错误信息

#### 检查 IF 节点

1. 打开节点设置
2. 查看 Conditions 配置
3. 确认表达式正确
4. 测试不同分支

### 4. 常见问题排查

#### 问题 1: Webhook 无法访问

**症状:** curl 请求返回 404

**解决方案:**
1. 确认工作流已激活（右上角开关为绿色）
2. 检查 Webhook 路径是否正确
3. 查看 n8n 日志: `docker logs n8n -f`

---

#### 问题 2: API 调用失败

**症状:** HTTP Request 节点报错

**解决方案:**
1. 检查 API 服务是否运行:
   ```bash
   curl http://localhost:5000/api/health
   ```
2. 检查 Docker 网络连接:
   ```bash
   docker exec n8n ping api
   ```
3. 修改 URL 为 `http://host.docker.internal:5000`（Windows/Mac）

---

#### 问题 3: 等待节点卡死

**症状:** 工作流在 Wait 节点停止

**解决方案:**
1. 检查 Wait 节点配置:
   - Resume: After Time Interval
   - Amount 和 Unit 是否正确
2. 查看执行超时设置（默认 120 秒）
3. 增加超时时间（n8n 设置）

---

#### 问题 4: 表达式错误

**症状:** 节点显示表达式计算错误

**解决方案:**
1. 检查表达式语法:
   - 正确: `{{ $json.task_id }}`
   - 错误: `$json.task_id`（缺少 `{{` `}}`）
2. 检查数据路径是否存在
3. 使用 **Test step** 查看实际数据

---

## n8n MCP 工具参考

虽然我们使用手动导入，但这里列出可用的 n8n MCP 工具供参考：

### 节点发现

```python
# 搜索节点
search_nodes(query="webhook http")

# 列出节点
list_nodes(category="trigger", limit=50)

# 查看节点详情
get_node_essentials("nodes-base.webhook")
```

### 工作流验证

```python
# 验证工作流
validate_workflow(workflow_json)

# 验证节点配置
validate_node_operation("nodes-base.httpRequest", config)
```

### 工作流管理 (需要 API 配置)

```python
# 创建工作流
n8n_create_workflow(name="...", nodes=[...], connections={...})

# 更新工作流
n8n_update_partial_workflow(id="...", operations=[...])

# 触发工作流
n8n_trigger_webhook_workflow(webhookUrl="...", data={...})
```

---

## 下一步

1. ✅ 启动 n8n (`start_n8n.bat`)
2. ✅ 导入工作流
3. ✅ 激活工作流
4. ✅ 测试 Webhook
5. ✅ 查看执行日志
6. ✅ 根据需求调整配置

---

## 资源链接

- **n8n 官方文档:** https://docs.n8n.io/
- **工作流示例:** https://n8n.io/workflows
- **社区论坛:** https://community.n8n.io/

---

**祝使用愉快！** 🎉
