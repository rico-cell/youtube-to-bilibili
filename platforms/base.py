"""
平台上传基类
定义统一的平台上传接口
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional


class PlatformUploader(ABC):
    """平台上传器基类"""
    
    @abstractmethod
    def verify_credentials(self) -> bool:
        """
        验证凭证是否有效
        
        Returns:
            凭证是否有效
        """
        pass
    
    @abstractmethod
    def upload_video(self, video_path: str, metadata: Dict[str, Any], 
                    cover_path: Optional[str] = None) -> Dict[str, Any]:
        """
        上传视频
        
        Args:
            video_path: 视频文件路径
            metadata: 视频元数据
            cover_path: 封面图片路径
            
        Returns:
            上传结果字典
        """
        pass
    
    @abstractmethod
    def get_video_info(self, video_id: str) -> Dict[str, Any]:
        """
        获取视频信息
        
        Args:
            video_id: 视频ID
            
        Returns:
            视频信息字典
        """
        pass
    
    @abstractmethod
    def check_duplicate(self, title: str, duration: int) -> bool:
        """
        检查是否重复
        
        Args:
            title: 视频标题
            duration: 视频时长（秒）
            
        Returns:
            是否重复
        """
        pass
    
    @abstractmethod
    def get_platform_name(self) -> str:
        """
        获取平台名称
        
        Returns:
            平台名称
        """
        pass

