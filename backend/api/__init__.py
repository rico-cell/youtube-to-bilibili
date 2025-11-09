"""
API模块初始化
"""

from .video import video_bp
from .upload import upload_bp
from .history import history_bp
from .settings import settings_bp

__all__ = ['video_bp', 'upload_bp', 'history_bp', 'settings_bp']

