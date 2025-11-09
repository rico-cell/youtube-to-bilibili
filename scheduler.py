"""
定时任务调度模块
监控 YouTube 频道并自动同步新视频
"""

import time
import schedule
from typing import List, Dict, Any, Set
from datetime import datetime
from loguru import logger
from downloader import YouTubeDownloader
from uploader import BilibiliUploader
from metadata_processor import MetadataProcessor
from utils import (
    get_config, 
    load_processed_videos, 
    save_processed_videos,
    ensure_dir
)


class VideoSyncScheduler:
    """视频同步调度器"""
    
    def __init__(self, config_path: str = "config.json"):
        """
        初始化调度器
        
        Args:
            config_path: 配置文件路径
        """
        self.config = get_config(config_path)
        
        # 初始化各个模块
        self.downloader = YouTubeDownloader(
            output_dir=self.config.get('download.output_dir', './downloads'),
            quality=self.config.get('download.quality', 'best'),
            format=self.config.get('download.format', 'mp4'),
            proxy=self.config.get('proxy.http') if self.config.get('proxy.enabled') else None
        )
        
        self.uploader = BilibiliUploader(
            self.config.get_bilibili_credentials()
        )
        
        self.metadata_processor = MetadataProcessor(self.config.config)
        
        # 加载已处理的视频ID
        self.processed_videos: Set[str] = load_processed_videos()
        
        # 获取订阅的频道列表
        self.channels: List[str] = self.config.get('schedule.channels', [])
        self.interval_hours = self.config.get('schedule.interval_hours', 24)
        
        logger.info(f"调度器初始化完成 - 订阅频道数: {len(self.channels)}")
        logger.info(f"检查间隔: {self.interval_hours} 小时")
    
    def add_channel(self, channel_url: str) -> None:
        """
        添加订阅频道
        
        Args:
            channel_url: 频道 URL
        """
        if channel_url not in self.channels:
            self.channels.append(channel_url)
            self.config.set('schedule.channels', self.channels)
            self.config.save()
            logger.info(f"已添加订阅频道: {channel_url}")
        else:
            logger.warning(f"频道已存在: {channel_url}")
    
    def remove_channel(self, channel_url: str) -> None:
        """
        移除订阅频道
        
        Args:
            channel_url: 频道 URL
        """
        if channel_url in self.channels:
            self.channels.remove(channel_url)
            self.config.set('schedule.channels', self.channels)
            self.config.save()
            logger.info(f"已移除订阅频道: {channel_url}")
        else:
            logger.warning(f"频道不存在: {channel_url}")
    
    def list_channels(self) -> List[str]:
        """
        列出所有订阅频道
        
        Returns:
            频道 URL 列表
        """
        return self.channels.copy()
    
    def check_new_videos(self) -> List[Dict[str, Any]]:
        """
        检查所有订阅频道的新视频
        
        Returns:
            新视频列表
        """
        logger.info("开始检查新视频...")
        new_videos = []
        
        for channel_url in self.channels:
            try:
                logger.info(f"检查频道: {channel_url}")
                videos = self.downloader.get_channel_latest_videos(channel_url, max_videos=5)
                
                for video in videos:
                    video_id = video.get('id')
                    if video_id and video_id not in self.processed_videos:
                        new_videos.append(video)
                        logger.info(f"发现新视频: {video.get('title', 'Unknown')} ({video_id})")
                
            except Exception as e:
                logger.error(f"检查频道失败 {channel_url}: {e}")
        
        logger.info(f"检查完成，发现 {len(new_videos)} 个新视频")
        return new_videos
    
    def process_video(self, video_info: Dict[str, Any]) -> bool:
        """
        处理单个视频：下载、转换元数据、上传
        
        Args:
            video_info: 视频信息
            
        Returns:
            是否成功
        """
        video_url = video_info.get('url')
        video_id = video_info.get('id')
        
        logger.info(f"开始处理视频: {video_info.get('title', 'Unknown')}")
        
        try:
            # 1. 下载视频
            logger.info("正在下载视频...")
            download_result = self.downloader.download_video(video_url)
            video_path = download_result['video_path']
            thumbnail_path = download_result.get('thumbnail_path')
            yt_metadata = download_result['metadata']
            
            # 2. 转换元数据
            logger.info("正在处理元数据...")
            bilibili_metadata = self.metadata_processor.process_metadata(yt_metadata)
            
            # 验证元数据
            if not self.metadata_processor.validate_metadata(bilibili_metadata):
                logger.error("元数据验证失败")
                return False
            
            # 3. 上传到 Bilibili
            logger.info("正在上传到 Bilibili...")
            upload_result = self.uploader.upload_with_retry(
                video_path,
                bilibili_metadata,
                thumbnail_path
            )
            
            if upload_result.get('success'):
                logger.success(f"视频上传成功: {upload_result.get('url')}")
                
                # 记录已处理的视频
                self.processed_videos.add(video_id)
                save_processed_videos([video_id])
                
                # 清理下载的文件（可选）
                if self.config.get('download.cleanup_after_upload', True):
                    self._cleanup_files(video_path, thumbnail_path)
                
                return True
            else:
                logger.error(f"视频上传失败: {upload_result.get('message')}")
                return False
                
        except Exception as e:
            logger.error(f"处理视频失败: {e}")
            return False
    
    def _cleanup_files(self, *file_paths) -> None:
        """
        清理文件
        
        Args:
            file_paths: 文件路径列表
        """
        import os
        for file_path in file_paths:
            if file_path and os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    logger.debug(f"已删除文件: {file_path}")
                except Exception as e:
                    logger.warning(f"删除文件失败 {file_path}: {e}")
    
    def sync_all_new_videos(self) -> Dict[str, int]:
        """
        同步所有新视频
        
        Returns:
            同步统计信息
        """
        logger.info("=" * 60)
        logger.info(f"开始同步任务 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info("=" * 60)
        
        # 检查新视频
        new_videos = self.check_new_videos()
        
        if not new_videos:
            logger.info("没有发现新视频")
            return {'total': 0, 'success': 0, 'failed': 0}
        
        # 处理新视频
        success_count = 0
        failed_count = 0
        
        for idx, video in enumerate(new_videos, 1):
            logger.info(f"处理进度: {idx}/{len(new_videos)}")
            
            if self.process_video(video):
                success_count += 1
            else:
                failed_count += 1
            
            # 添加延迟，避免频繁上传
            if idx < len(new_videos):
                delay = self.config.get('upload.delay_between', 60)
                logger.info(f"等待 {delay} 秒后继续...")
                time.sleep(delay)
        
        stats = {
            'total': len(new_videos),
            'success': success_count,
            'failed': failed_count
        }
        
        logger.info("=" * 60)
        logger.info(f"同步任务完成 - 总计: {stats['total']}, 成功: {stats['success']}, 失败: {stats['failed']}")
        logger.info("=" * 60)
        
        return stats
    
    def run_once(self) -> None:
        """运行一次同步任务"""
        try:
            self.sync_all_new_videos()
        except Exception as e:
            logger.error(f"同步任务异常: {e}")
    
    def start(self) -> None:
        """
        启动定时调度器（阻塞运行）
        """
        if not self.channels:
            logger.warning("没有订阅的频道，请先添加频道")
            return
        
        # 验证 Bilibili 凭证
        logger.info("验证 Bilibili 凭证...")
        if not self.uploader.verify_credentials():
            logger.error("Bilibili 凭证无效，请检查配置文件")
            return
        
        logger.info("凭证验证通过")
        
        # 立即执行一次
        logger.info("立即执行首次同步...")
        self.run_once()
        
        # 设置定时任务
        schedule.every(self.interval_hours).hours.do(self.run_once)
        
        logger.info(f"定时调度器已启动，将每 {self.interval_hours} 小时检查一次新视频")
        logger.info("按 Ctrl+C 停止...")
        
        try:
            while True:
                schedule.run_pending()
                time.sleep(60)  # 每分钟检查一次待执行任务
        except KeyboardInterrupt:
            logger.info("调度器已停止")
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取统计信息
        
        Returns:
            统计信息字典
        """
        return {
            'channels_count': len(self.channels),
            'processed_videos_count': len(self.processed_videos),
            'interval_hours': self.interval_hours,
        }


def manual_sync(channel_url: str, max_videos: int = 5) -> None:
    """
    手动同步指定频道
    
    Args:
        channel_url: 频道 URL
        max_videos: 最多同步几个视频
    """
    logger.info(f"手动同步频道: {channel_url}")
    
    scheduler = VideoSyncScheduler()
    
    # 临时添加频道
    if channel_url not in scheduler.channels:
        scheduler.channels.append(channel_url)
    
    # 获取视频
    videos = scheduler.downloader.get_channel_latest_videos(channel_url, max_videos)
    
    # 过滤已处理的视频
    new_videos = [v for v in videos if v.get('id') not in scheduler.processed_videos]
    
    logger.info(f"找到 {len(new_videos)} 个未处理的视频")
    
    # 处理视频
    for idx, video in enumerate(new_videos, 1):
        logger.info(f"处理进度: {idx}/{len(new_videos)}")
        scheduler.process_video(video)
        
        if idx < len(new_videos):
            time.sleep(60)  # 延迟


if __name__ == "__main__":
    # 测试代码
    import sys
    
    if len(sys.argv) > 1:
        if sys.argv[1] == "start":
            # 启动调度器
            scheduler = VideoSyncScheduler()
            scheduler.start()
        elif sys.argv[1] == "add" and len(sys.argv) > 2:
            # 添加频道
            scheduler = VideoSyncScheduler()
            scheduler.add_channel(sys.argv[2])
        elif sys.argv[1] == "list":
            # 列出频道
            scheduler = VideoSyncScheduler()
            channels = scheduler.list_channels()
            print(f"订阅的频道 ({len(channels)}):")
            for ch in channels:
                print(f"  - {ch}")
        else:
            print("用法:")
            print("  python scheduler.py start              # 启动调度器")
            print("  python scheduler.py add <channel_url>  # 添加频道")
            print("  python scheduler.py list               # 列出频道")
    else:
        print("请指定操作: start, add, list")

