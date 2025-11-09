"""
数据验证Schema
使用Pydantic进行请求/响应数据验证
"""

from pydantic import BaseModel, Field, HttpUrl
from typing import Optional, List
from datetime import datetime
from enum import Enum


class TaskStatus(str, Enum):
    """任务状态枚举"""
    PENDING = "pending"
    DOWNLOADING = "downloading"
    PROCESSING = "processing"
    UPLOADING = "uploading"
    COMPLETED = "completed"
    FAILED = "failed"


class DownloadRequest(BaseModel):
    """下载请求"""
    url: HttpUrl = Field(..., description="YouTube视频URL")
    download_subtitles: bool = Field(True, description="是否下载字幕")
    quality: str = Field("best", description="视频质量")


class VideoInfoRequest(BaseModel):
    """视频信息请求"""
    url: HttpUrl = Field(..., description="YouTube视频URL")


class SubtitleGenerateRequest(BaseModel):
    """字幕生成请求"""
    video_path: str = Field(..., description="视频文件路径")
    language: str = Field("en", description="目标语言")
    model: str = Field("base", description="Whisper模型大小")


class UploadRequest(BaseModel):
    """上传请求"""
    video_path: str = Field(..., description="视频文件路径")
    title: str = Field(..., description="视频标题", min_length=1, max_length=80)
    desc: Optional[str] = Field("", description="视频描述", max_length=2000)
    tags: List[str] = Field(default_factory=list, description="标签列表", max_items=10)
    tid: int = Field(171, description="分区ID")
    cover_path: Optional[str] = Field(None, description="封面图片路径")
    source: Optional[str] = Field("", description="转载来源")
    dynamic: Optional[str] = Field("", description="动态")


class MetadataProcessRequest(BaseModel):
    """元数据处理请求"""
    youtube_metadata: dict = Field(..., description="YouTube元数据")


class BatchProcessRequest(BaseModel):
    """批量处理请求"""
    urls: List[HttpUrl] = Field(..., description="YouTube URL列表", min_items=1)
    options: Optional[dict] = Field(default_factory=dict, description="处理选项")


class SettingsUpdateRequest(BaseModel):
    """设置更新请求"""
    section: str = Field(..., description="配置部分")
    key: str = Field(..., description="配置键")
    value: any = Field(..., description="配置值")


class ProxySettingsRequest(BaseModel):
    """代理设置请求"""
    enabled: bool = Field(..., description="是否启用代理")
    http: Optional[str] = Field(None, description="HTTP代理地址")
    https: Optional[str] = Field(None, description="HTTPS代理地址")


class TaskResponse(BaseModel):
    """任务响应"""
    task_id: str
    status: TaskStatus
    progress: float = Field(0.0, ge=0.0, le=1.0)
    error: Optional[str] = None
    elapsed_time: Optional[float] = None


class VideoRecordResponse(BaseModel):
    """视频记录响应"""
    id: int
    youtube_id: str
    youtube_url: str
    bilibili_bvid: Optional[str]
    title: Optional[str]
    status: str
    created_at: Optional[datetime]
    completed_at: Optional[datetime]


class ApiResponse(BaseModel):
    """通用API响应"""
    success: bool
    message: Optional[str] = None
    data: Optional[any] = None
    error: Optional[str] = None


class PaginationResponse(BaseModel):
    """分页响应"""
    records: List[any]
    total: int
    page: int
    per_page: int


class StatisticsResponse(BaseModel):
    """统计响应"""
    total: int
    completed: int
    failed: int
    processing: int
    success_rate: float

