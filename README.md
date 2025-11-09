# 🎬 YouTube to Bilibili 完全自动化工具

> 一键下载 YouTube 视频，AI 生成中文字幕，自动上传到 Bilibili
> 
> **完全本地化 · 几乎离线运行 · 不依赖在线服务**

---

## ⚡ 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt
pip install argostranslate openai-whisper
pip install "numpy<2"

# 2. 配置 Bilibili 凭证
编辑 config.json，填入您的 Bilibili Cookie

# 3. 运行
python main.py auto "YouTube_URL"
```

**10分钟后得到带中文字幕的 Bilibili 视频！**

---

## 🌟 核心特性

### ✅ 完全本地化

- **YouTube下载** - yt-dlp（本地）
- **语音识别** - OpenAI Whisper（本地AI）
- **字幕翻译** - Argos Translate（本地AI）⭐
- **视频处理** - FFmpeg（本地）
- **Bilibili上传** - bilibili-api（在线）

**83% 本地处理，只有上传需要网络！**

### ✅ AI 驱动

- OpenAI Whisper - 自动语音识别
- Argos Translate - 神经网络翻译
- 全流程 AI 处理

### ✅ 完全免费

- 所有服务免费
- 无 API 密钥
- 开源软件

---

## 📋 功能列表

### 核心功能

```bash
# 一键自动化
python main.py auto "YouTube_URL"

# 硬编码字幕
python main.py auto "YouTube_URL" --embed

# 批量处理
python main.py batch urls.txt

# 定时同步
python main.py scheduler
```

### 所有功能

- [x] YouTube 视频下载
- [x] Whisper AI 字幕生成
- [x] Argos 本地翻译
- [x] 字幕硬编码
- [x] Bilibili 上传
- [x] 批量处理
- [x] 定时同步
- [x] 封面保护
- [x] 智能分区

---

## ⏱️ 性能（20分钟视频）

| 步骤 | 耗时 | 运行方式 |
|------|------|---------|
| 下载视频 | 30秒 | 本地 |
| Whisper字幕 | 3分钟 | 本地AI |
| **Argos翻译** | **5分钟** | **本地AI** ⭐ |
| 上传Bilibili | 2分钟 | 在线 |
| **总计** | **~10分钟** | **83%本地** |

---

## 📚 文档

- **[完全离线方案.md](完全离线方案.md)** - 离线使用指南
- **[00_从这里开始.md](00_从这里开始.md)** - 快速入门
- **[使用说明.md](使用说明.md)** - 完整指南
- **[INDEX.md](INDEX.md)** - 完整索引

---

## 🎯 实际案例

**测试视频**: Cursor 2.0 in 20 minutes  
**Bilibili**: BV1Ab2uBEEzu ✅  
**字幕**: 192 条  
**翻译**: Argos 本地翻译  

---

## 🚀 使用

```bash
python main.py auto "YouTube_URL"
```

**10分钟完成，几乎完全离线！**

---

## 📄 许可证

MIT License - 开源免费

---

**开始您的自动化之旅！** 🎊
