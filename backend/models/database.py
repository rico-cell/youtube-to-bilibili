"""
数据库模型
使用SQLAlchemy ORM
"""

from sqlalchemy import create_engine, Column, Integer, String, DateTime, Boolean, Text, BigInteger
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, scoped_session
from datetime import datetime
import os

Base = declarative_base()

# 数据库文件路径
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'data', 'app.db')

# 确保目录存在
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

# 创建数据库引擎
engine = create_engine(f'sqlite:///{DB_PATH}', echo=False)

# 创建会话工厂
SessionFactory = sessionmaker(bind=engine)
Session = scoped_session(SessionFactory)


class VideoRecord(Base):
    """视频处理记录"""
    __tablename__ = 'video_records'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    youtube_id = Column(String(50), unique=True, index=True, nullable=False)
    youtube_url = Column(String(500), nullable=False)
    bilibili_bvid = Column(String(50), index=True)
    bilibili_aid = Column(BigInteger)
    
    title = Column(String(500))
    duration = Column(Integer)  # 秒数
    file_size = Column(BigInteger)  # 字节
    
    status = Column(String(20), default='pending')  # pending, processing, completed, failed
    error_message = Column(Text)
    
    video_path = Column(String(1000))
    thumbnail_path = Column(String(1000))
    subtitle_path = Column(String(1000))
    
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime)
    
    def __repr__(self):
        return f"<VideoRecord(id={self.id}, youtube_id={self.youtube_id}, status={self.status})>"


class UploadHistory(Base):
    """上传历史记录"""
    __tablename__ = 'upload_history'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    video_record_id = Column(Integer, index=True)
    
    platform = Column(String(50), nullable=False)  # bilibili, douyin, xigua
    platform_video_id = Column(String(100))
    
    status = Column(String(20), default='pending')
    error_message = Column(Text)
    
    uploaded_at = Column(DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f"<UploadHistory(id={self.id}, platform={self.platform}, status={self.status})>"


class DuplicateCache(Base):
    """去重缓存"""
    __tablename__ = 'duplicate_cache'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    youtube_id = Column(String(50), unique=True, index=True, nullable=False)
    youtube_url = Column(String(500))
    
    title = Column(String(500))
    duration = Column(Integer)
    file_hash = Column(String(64))  # MD5哈希
    
    is_duplicate = Column(Boolean, default=False)
    duplicate_reason = Column(Text)
    
    checked_at = Column(DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f"<DuplicateCache(youtube_id={self.youtube_id}, is_duplicate={self.is_duplicate})>"


class Task(Base):
    """任务队列表"""
    __tablename__ = 'tasks'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(String(50), unique=True, index=True, nullable=False)
    youtube_url = Column(String(500), nullable=False)
    
    status = Column(String(20), default='pending')  # pending, downloading, processing, uploading, completed, failed
    progress = Column(Integer, default=0)  # 0-100
    message = Column(Text)
    error = Column(Text)
    
    # 任务结果
    result_json = Column(Text)  # JSON格式存储结果（如BV号等）
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    completed_at = Column(DateTime)
    
    def __repr__(self):
        return f"<Task(task_id={self.task_id}, status={self.status}, progress={self.progress}%)>"
    
    def to_dict(self):
        """转换为字典格式"""
        import json
        result = None
        if self.result_json:
            try:
                result = json.loads(self.result_json)
            except:
                pass
        
        return {
            'task_id': self.task_id,
            'url': self.youtube_url,
            'status': self.status,
            'progress': self.progress / 100.0,  # 转换为0-1的浮点数
            'message': self.message,
            'error': self.error,
            'result': result,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None
        }


def init_db():
    """初始化数据库，创建所有表"""
    Base.metadata.create_all(engine)
    print(f"数据库初始化完成: {DB_PATH}")


def get_db_session():
    """获取数据库会话"""
    return Session()


def close_db_session():
    """关闭数据库会话"""
    Session.remove()


if __name__ == '__main__':
    # 初始化数据库
    init_db()
    print("数据库表创建成功!")

