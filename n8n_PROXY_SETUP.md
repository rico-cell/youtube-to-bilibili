# n8n 访问 YouTube 代理配置

## 问题
n8n 容器内无法直接访问 YouTube，报错：
```
The connection was aborted, perhaps the server is offline
```

## 解决方案

### 方法 1：配置系统代理（推荐）

#### 步骤 1：确认本地代理端口

检查你的代理软件（Clash、V2Ray、Shadowsocks 等）监听端口，通常是：
- Clash: `7890`
- V2Ray: `10808`
- Shadowsocks: `1080`

#### 步骤 2：启用 Docker 代理配置

编辑 `docker-compose.n8n.yml`，取消注释代理配置：

```yaml
environment:
  # 代理配置（如需访问 YouTube）
  - HTTP_PROXY=http://host.docker.internal:7890    # ✅ 取消注释
  - HTTPS_PROXY=http://host.docker.internal:7890   # ✅ 取消注释
  - NO_PROXY=localhost,127.0.0.1,api,db
```

**根据你的代理端口修改 `7890`**

#### 步骤 3：重启 n8n 容器

```bash
# Windows
docker-compose -f docker-compose.n8n.yml restart n8n

# 或完全重启
docker-compose -f docker-compose.n8n.yml down
docker-compose -f docker-compose.n8n.yml up -d
```

#### 步骤 4：验证

在 n8n 中重新执行 "获取频道 RSS" 节点

---

### 方法 2：使用 API 后端代理（备选）

如果代理配置仍然失败，可以让 Flask API 代为获取 RSS：

#### 创建新的 API 端点

我可以帮你在 Flask API 中添加一个 `/api/youtube/rss` 端点，该端点：
1. 接收频道 ID
2. 使用 Flask API 的网络（可能已配置代理）获取 RSS
3. 返回给 n8n

这样 n8n 只需要访问内部 API，不直接访问 YouTube。

---

## 常见代理端口

| 代理软件 | 默认端口 | 配置示例 |
|---------|---------|---------|
| Clash | 7890 | `http://host.docker.internal:7890` |
| V2RayN | 10808 | `http://host.docker.internal:10808` |
| Shadowsocks | 1080 | `http://host.docker.internal:1080` |
| Qv2ray | 8889 | `http://host.docker.internal:8889` |

---

## 验证代理是否生效

### 方法 1：检查 n8n 日志

```bash
docker logs n8n
```

如果看到成功的 HTTP 请求，说明代理生效。

### 方法 2：在 n8n 中测试

创建一个简单的 HTTP Request 节点：
- URL: `https://www.google.com`
- Method: `GET`

如果能成功返回结果，说明代理配置正确。

---

## 故障排查

### 问题 1：代理端口错误
**症状：** 仍然报 connection aborted  
**解决：** 检查代理软件的监听端口，确保与配置一致

### 问题 2：代理未开启
**症状：** 本地可以访问，Docker 容器不行  
**解决：** 确保代理软件的 "允许局域网连接" 已开启

### 问题 3：防火墙阻止
**症状：** 代理配置正确但仍无法连接  
**解决：** 检查 Windows 防火墙，允许 Docker 访问代理端口

---

## 推荐配置（Clash 示例）

如果你使用 Clash：

1. 打开 Clash 设置
2. 确认以下选项：
   - ✅ 允许局域网连接
   - ✅ HTTP 代理端口：7890
   - ✅ SOCKS5 代理端口：7891

3. 编辑 `docker-compose.n8n.yml`：
   ```yaml
   - HTTP_PROXY=http://host.docker.internal:7890
   - HTTPS_PROXY=http://host.docker.internal:7890
   ```

4. 重启容器：
   ```bash
   docker-compose -f docker-compose.n8n.yml restart n8n
   ```
