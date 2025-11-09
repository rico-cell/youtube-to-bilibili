# Web UI 使用指南

## 🚀 快速开始

### 1. 启动后端服务

```bash
# 进入项目根目录
cd youtube-to-bilibili

# 启动Flask服务器
python backend/app.py
```

服务默认运行在 **http://localhost:5000**

### 2. 访问Web界面

在浏览器中打开: **http://localhost:5000**

## 📖 功能说明

### 主页（index.html）

**功能**:
- ✅ 输入YouTube URL开始处理
- ✅ 批量处理多个视频
- ✅ 实时查看任务进度
- ✅ 配置处理选项（强制处理、字幕、Whisper模型）
- ✅ 拖拽YouTube链接快速添加

**操作步骤**:
1. 在"YouTube URL"输入框中粘贴视频链接
2. 选择处理选项（可选）
3. 点击"开始处理"按钮
4. 实时查看右侧任务队列的进度

**快捷操作**:
- 回车键：快速提交单个URL
- 拖拽：将YouTube链接拖到输入框
- 清除已完成：一键清理完成的任务
- 取消全部：取消所有任务

### 历史记录（history.html）

**功能**:
- ✅ 查看所有处理过的视频
- ✅ 搜索和筛选记录
- ✅ 查看详细信息
- ✅ 删除记录
- ✅ 实时统计数据

**操作**:
- 搜索：输入标题、YouTube ID或BV号
- 筛选：按状态筛选（全部/已完成/失败/处理中）
- 详情：点击"眼睛"图标查看完整信息
- 删除：点击"垃圾桶"图标删除记录

### 设置（settings.html）

**功能**:
- ✅ 查看GPU状态（显存、使用率、温度）
- ✅ 配置代理设置
- ✅ 配置去重选项
- ✅ 配置GPU加速
- ✅ 配置内容过滤
- ✅ 测试YouTube连接

**配置项**:

#### 代理设置
- 启用/禁用代理
- HTTP代理地址
- HTTPS代理地址

#### 去重设置
- 检查本地数据库
- 检查Bilibili
- 相似度阈值（0.5-1.0）

#### GPU设置
- 启用GPU加速
- 选择设备（CUDA/CPU）
- 批处理大小

#### 内容过滤
- 启用内容过滤
- 最小观看量
- 时长范围

## 🎨 界面特性

### 实时更新
- WebSocket实时推送任务进度
- 自动更新系统状态
- 30秒自动刷新GPU状态和统计数据

### 响应式设计
- 支持桌面浏览器（Chrome、Firefox、Edge）
- 支持平板和手机浏览器
- 自适应布局

### 用户体验
- 平滑动画效果
- Toast通知提示
- 加载指示器
- 确认对话框

## 🔧 技术栈

- **前端**: HTML5 + CSS3 + JavaScript (ES6+)
- **UI框架**: Bootstrap 5
- **图标**: Bootstrap Icons
- **HTTP客户端**: Axios
- **实时通信**: Socket.IO
- **后端**: Flask + Flask-SocketIO

## 📱 浏览器支持

- ✅ Chrome 90+
- ✅ Firefox 88+
- ✅ Edge 90+
- ✅ Safari 14+

## 🐛 故障排除

### 页面无法访问

**问题**: 打开 http://localhost:5000 显示无法访问

**解决方案**:
1. 确认Flask服务器已启动
2. 检查端口5000是否被占用
3. 查看终端错误信息

```bash
# Windows查看端口占用
netstat -ano | findstr :5000

# 杀死占用进程
taskkill /PID <PID> /F
```

### WebSocket连接失败

**问题**: 无法接收实时进度更新

**解决方案**:
1. 检查浏览器控制台错误信息（F12）
2. 确认Flask-SocketIO已安装
```bash
pip install Flask-SocketIO python-socketio
```
3. 重启Flask服务器

### API调用失败

**问题**: 点击按钮后无响应或显示错误

**解决方案**:
1. 打开浏览器开发者工具（F12）
2. 查看Network标签中的API请求
3. 检查后端日志文件 `logs/app.log`
4. 确认所有依赖已安装

### 样式显示异常

**问题**: 页面样式错乱或图标不显示

**解决方案**:
1. 清除浏览器缓存（Ctrl+F5强制刷新）
2. 检查CDN是否可访问（Bootstrap、Bootstrap Icons）
3. 检查 `frontend/css/style.css` 文件是否存在

## 💡 提示

### 性能优化
- 避免同时处理过多任务（建议≤5个）
- 定期清理历史记录
- GPU模式下注意显存使用

### 安全建议
- 不要在公网暴露Flask服务器
- 定期更新Bilibili凭证
- 使用代理保护隐私

### 最佳实践
- 使用强制处理（--force）跳过去重检查
- 选择合适的Whisper模型（Base推荐）
- 批量处理使用换行分隔URL

## 📞 支持

遇到问题？
1. 查看 `logs/app.log` 日志文件
2. 检查浏览器控制台（F12）
3. 参考完整文档 `docs/`

## 🎉 开始使用

访问 **http://localhost:5000** 开始您的视频搬运之旅！

