# 扩展功能实现指南

本文档说明如何实现剩余的可选扩展功能。

## 1. React前端项目

### 技术栈
- React 18+
- Ant Design / Material-UI
- Axios (API调用)
- Socket.IO Client (WebSocket)

### 创建步骤

```bash
# 创建React项目
npx create-react-app frontend
cd frontend

# 安装依赖
npm install antd axios socket.io-client

# 启动开发服务器
npm start
```

### 核心组件结构

```
frontend/src/
├── components/
│   ├── VideoInput.jsx       # URL输入
│   ├── ProgressCard.jsx     # 进度展示
│   ├── HistoryTable.jsx     # 历史记录
│   └── SettingsPanel.jsx    # 设置面板
├── pages/
│   ├── Home.jsx             # 主页
│   ├── Batch.jsx            # 批量处理
│   └── History.jsx          # 历史记录
├── services/
│   └── api.js               # API封装
└── App.js
```

### API调用示例

```javascript
// services/api.js
import axios from 'axios';

const API_BASE = 'http://localhost:5000/api';

export const downloadVideo = async (url) => {
  const response = await axios.post(`${API_BASE}/video/download`, { url });
  return response.data;
};

export const getTaskProgress = async (taskId) => {
  const response = await axios.get(`${API_BASE}/video/progress/${taskId}`);
  return response.data;
};
```

### WebSocket连接

```javascript
import io from 'socket.io-client';

const socket = io('http://localhost:5000');

socket.on('connect', () => {
  console.log('Connected to server');
});

socket.emit('subscribe', { task_id: taskId });

socket.on('progress', (data) => {
  setProgress(data.progress);
});
```

---

## 2. 抖音平台上传

### 准备工作

1. 注册抖音开放平台账号：https://open.douyin.com/
2. 创建应用获取API密钥
3. 阅读API文档：https://open.douyin.com/platform/doc

### 实现步骤

#### 创建 `platforms/douyin.py`

```python
from platforms.base import PlatformUploader
from typing import Dict, Any, Optional
import requests

class DouyinUploader(PlatformUploader):
    def __init__(self, credentials: Dict):
        self.app_id = credentials.get('app_id')
        self.app_secret = credentials.get('app_secret')
        self.access_token = credentials.get('access_token')
    
    def verify_credentials(self) -> bool:
        # 实现凭证验证
        pass
    
    def upload_video(self, video_path: str, metadata: Dict, 
                    cover_path: Optional[str] = None) -> Dict:
        # 实现视频上传
        # 1. 初始化上传
        # 2. 分片上传
        # 3. 完成上传
        # 4. 发布视频
        pass
    
    def get_video_info(self, video_id: str) -> Dict:
        # 获取视频信息
        pass
    
    def check_duplicate(self, title: str, duration: int) -> bool:
        # 检查重复
        pass
    
    def get_platform_name(self) -> str:
        return "抖音"
```

#### 更新 `config.json`

```json
{
  "platforms": {
    "douyin": {
      "enabled": true,
      "app_id": "your_app_id",
      "app_secret": "your_app_secret",
      "access_token": "your_access_token"
    }
  }
}
```

### 抖音API关键点

1. **视频要求**：竖屏（9:16），时长15秒-15分钟
2. **上传流程**：初始化 → 分片上传 → 完成上传 → 发布
3. **元数据映射**：标题、话题标签、合集
4. **视频处理**：可能需要裁剪为竖屏格式

---

## 3. 西瓜视频上传

### 准备工作

1. 申请西瓜视频开放平台权限
2. 获取API文档和密钥

### 实现步骤

#### 创建 `platforms/xigua.py`

```python
from platforms.base import PlatformUploader

class XiguaUploader(PlatformUploader):
    def __init__(self, credentials: Dict):
        self.access_key = credentials.get('access_key')
        self.secret_key = credentials.get('secret_key')
    
    def verify_credentials(self) -> bool:
        pass
    
    def upload_video(self, video_path: str, metadata: Dict,
                    cover_path: Optional[str] = None) -> Dict:
        # 实现上传逻辑
        pass
    
    # ... 其他方法实现
```

---

## 4. 多平台配置管理

配置已在 `config.json` 中预留，使用方法：

```python
from utils import get_config

config = get_config()

# 检查平台是否启用
bilibili_enabled = config.get('platforms.bilibili.enabled', True)
douyin_enabled = config.get('platforms.douyin.enabled', False)

# 获取平台凭证
douyin_creds = {
    'app_id': config.get('platforms.douyin.app_id'),
    'app_secret': config.get('platforms.douyin.app_secret'),
    'access_token': config.get('platforms.douyin.access_token')
}
```

### 动态加载平台

```python
def get_uploader(platform_name: str):
    """根据平台名称获取上传器实例"""
    if platform_name == 'bilibili':
        from uploader import BilibiliUploader
        return BilibiliUploader(config.get_bilibili_credentials())
    
    elif platform_name == 'douyin':
        from platforms.douyin import DouyinUploader
        return DouyinUploader(config.get('platforms.douyin'))
    
    elif platform_name == 'xigua':
        from platforms.xigua import XiguaUploader
        return XiguaUploader(config.get('platforms.xigua'))
    
    else:
        raise ValueError(f"不支持的平台: {platform_name}")
```

---

## 5. 内容审核API集成

### 选项1：百度内容审核

#### 安装SDK

```bash
pip install baidu-aip
```

#### 创建 `content_safety.py`

```python
from aip import AipContentCensor
from loguru import logger

class ContentSafetyChecker:
    def __init__(self, app_id: str, api_key: str, secret_key: str):
        self.client = AipContentCensor(app_id, api_key, secret_key)
    
    def check_video_safety(self, video_path: str) -> dict:
        """
        检查视频安全性
        
        Returns:
            {
                'is_safe': bool,
                'conclusion': str,  # '合规', '不合规', '疑似'
                'details': list
            }
        """
        try:
            # 读取视频文件
            with open(video_path, 'rb') as f:
                video_data = f.read()
            
            # 调用API
            result = self.client.videoAudit(video_data)
            
            # 解析结果
            conclusion = result.get('conclusion')
            is_safe = conclusion == '合规'
            
            return {
                'is_safe': is_safe,
                'conclusion': conclusion,
                'details': result.get('data', [])
            }
        
        except Exception as e:
            logger.error(f"内容审核失败: {e}")
            return {'is_safe': False, 'conclusion': '审核失败', 'details': []}
    
    def check_text_safety(self, text: str) -> dict:
        """检查文本安全性（标题、描述）"""
        try:
            result = self.client.textCensorUserDefined(text)
            
            conclusion = result.get('conclusion')
            is_safe = conclusion == '合规'
            
            return {
                'is_safe': is_safe,
                'conclusion': conclusion,
                'details': result.get('data', [])
            }
        
        except Exception as e:
            logger.error(f"文本审核失败: {e}")
            return {'is_safe': False, 'conclusion': '审核失败', 'details': []}
```

#### 配置

```json
{
  "content_safety": {
    "enabled": false,
    "provider": "baidu",
    "baidu": {
      "app_id": "your_app_id",
      "api_key": "your_api_key",
      "secret_key": "your_secret_key"
    }
  }
}
```

#### 使用方法

```python
from content_safety import ContentSafetyChecker
from utils import get_config

config = get_config()
safety_config = config.get('content_safety.baidu')

checker = ContentSafetyChecker(
    app_id=safety_config['app_id'],
    api_key=safety_config['api_key'],
    secret_key=safety_config['secret_key']
)

# 检查视频
result = checker.check_video_safety(video_path)
if not result['is_safe']:
    logger.warning(f"视频不合规: {result['conclusion']}")

# 检查文本
text_result = checker.check_text_safety(title + description)
if not text_result['is_safe']:
    logger.warning(f"文本不合规: {text_result['conclusion']}")
```

### 选项2：阿里云内容安全

参考文档：https://help.aliyun.com/product/28415.html

---

## 集成到主流程

### 修改 `main.py`

```python
# 在下载后、上传前添加内容审核
if config.get('content_safety.enabled'):
    from content_safety import ContentSafetyChecker
    
    checker = ContentSafetyChecker(...)
    
    # 检查视频安全
    safety_result = checker.check_video_safety(video_path)
    if not safety_result['is_safe']:
        logger.error(f"视频内容不合规: {safety_result['conclusion']}")
        return 1
    
    # 检查文本安全
    text_result = checker.check_text_safety(
        bilibili_metadata['title'] + bilibili_metadata['desc']
    )
    if not text_result['is_safe']:
        logger.error(f"文本内容不合规: {text_result['conclusion']}")
        return 1
    
    logger.success("✓ 内容审核通过")
```

---

## 总结

所有扩展功能的实现框架已经准备完毕：

1. ✅ 平台抽象层已创建（`platforms/base.py`）
2. ✅ 配置系统支持多平台（`config.json`）
3. 📝 具体平台实现需要API密钥和文档
4. 📝 React前端需要Node.js环境
5. 📝 内容审核需要第三方服务API

根据实际需求选择性实现这些扩展功能。核心功能已经完整，这些是锦上添花的功能。

