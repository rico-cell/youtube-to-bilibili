"""
去重系统
包含本地数据库去重和Bilibili API去重
"""

import os
import hashlib
from typing import Dict, Optional, Tuple
from loguru import logger
from Levenshtein import ratio as levenshtein_ratio

from backend.models.database import get_db_session, VideoRecord, DuplicateCache
from utils import get_config, get_file_hash


class DeduplicationChecker:
    """去重检查器"""
    
    def __init__(self, config: Dict = None):
        """
        初始化去重检查器
        
        Args:
            config: 配置字典
        """
        if config is None:
            from utils import get_config
            config = get_config().config
        
        self.config = config
        self.check_local = config.get('deduplication', {}).get('check_local', True)
        self.check_bilibili = config.get('deduplication', {}).get('check_bilibili', True)
        self.similarity_threshold = config.get('deduplication', {}).get('similarity_threshold', 0.85)
        
        logger.info(f"去重检查器初始化 - 本地: {self.check_local}, B站: {self.check_bilibili}")
    
    def check_duplicate(self, youtube_id: str, youtube_url: str, 
                       video_info: Dict = None) -> Tuple[bool, str]:
        """
        检查视频是否重复
        
        Args:
            youtube_id: YouTube视频ID
            youtube_url: YouTube URL
            video_info: 视频信息（可选）
            
        Returns:
            (is_duplicate, reason)
        """
        # 检查缓存
        cache_result = self._check_cache(youtube_id)
        if cache_result[0] is not None:
            return cache_result
        
        # 1. 本地数据库检查
        if self.check_local:
            local_result = self.check_local_duplicate(youtube_id)
            if local_result[0]:
                self._save_to_cache(youtube_id, youtube_url, video_info, True, local_result[1])
                return local_result
        
        # 2. Bilibili API检查
        if self.check_bilibili and video_info:
            bili_result = self.check_bilibili_duplicate(
                video_info.get('title', ''),
                video_info.get('duration', 0)
            )
            if bili_result[0]:
                self._save_to_cache(youtube_id, youtube_url, video_info, True, bili_result[1])
                return bili_result
        
        # 未发现重复
        self._save_to_cache(youtube_id, youtube_url, video_info, False, None)
        return False, ""
    
    def check_local_duplicate(self, youtube_id: str) -> Tuple[bool, str]:
        """
        检查本地数据库是否已存在
        
        Args:
            youtube_id: YouTube视频ID
            
        Returns:
            (is_duplicate, reason)
        """
        try:
            session = get_db_session()
            
            # 查询是否已处理过
            record = session.query(VideoRecord).filter(
                VideoRecord.youtube_id == youtube_id
            ).first()
            
            session.close()
            
            if record:
                if record.status == 'completed':
                    reason = f"本地数据库已存在（已完成）- BV号: {record.bilibili_bvid}"
                    return True, reason
                elif record.status == 'processing':
                    reason = "本地数据库已存在（处理中）"
                    return True, reason
            
            return False, ""
            
        except Exception as e:
            logger.error(f"本地去重检查失败: {e}")
            return False, ""
    
    def check_bilibili_duplicate(self, title: str, duration: int) -> Tuple[bool, str]:
        """
        检查Bilibili是否已存在相似视频
        
        Args:
            title: 视频标题
            duration: 视频时长（秒）
            
        Returns:
            (is_duplicate, reason)
        """
        try:
            # 使用Bilibili搜索API
            from bilibili_api import search
            import asyncio
            
            async def search_videos():
                # 搜索标题
                result = await search.search(title, search_type=search.SearchObjectType.VIDEO)
                
                if not result or 'result' not in result:
                    return None
                
                videos = result.get('result', [])
                
                # 检查相似度
                for video in videos[:10]:  # 只检查前10个结果
                    video_title = video.get('title', '')
                    video_duration = video.get('duration', 0)
                    
                    # 计算标题相似度（使用Levenshtein距离）
                    similarity = levenshtein_ratio(title.lower(), video_title.lower())
                    
                    # 时长相似度（误差在5%以内）
                    if duration > 0 and video_duration > 0:
                        duration_diff = abs(duration - video_duration) / duration
                        duration_similar = duration_diff < 0.05
                    else:
                        duration_similar = False
                    
                    # 判断是否重复
                    if similarity >= self.similarity_threshold and duration_similar:
                        return video
                
                return None
            
            # 运行异步搜索
            duplicate_video = asyncio.run(search_videos())
            
            if duplicate_video:
                bvid = duplicate_video.get('bvid', 'Unknown')
                reason = f"B站已存在相似视频 - BV号: {bvid}, 相似度: {similarity:.2%}"
                logger.warning(reason)
                return True, reason
            
            return False, ""
            
        except Exception as e:
            logger.error(f"B站去重检查失败: {e}")
            return False, ""
    
    def check_file_hash_duplicate(self, file_path: str) -> Tuple[bool, str]:
        """
        通过文件哈希检查重复
        
        Args:
            file_path: 视频文件路径
            
        Returns:
            (is_duplicate, reason)
        """
        try:
            if not os.path.exists(file_path):
                return False, ""
            
            # 计算文件MD5
            file_hash = get_file_hash(file_path, 'md5')
            
            session = get_db_session()
            
            # 查询相同哈希的缓存
            cache = session.query(DuplicateCache).filter(
                DuplicateCache.file_hash == file_hash
            ).first()
            
            session.close()
            
            if cache and cache.is_duplicate:
                reason = f"文件哈希重复 - 哈希: {file_hash[:16]}..."
                return True, reason
            
            return False, ""
            
        except Exception as e:
            logger.error(f"文件哈希去重检查失败: {e}")
            return False, ""
    
    def _check_cache(self, youtube_id: str) -> Tuple[Optional[bool], str]:
        """
        检查去重缓存
        
        Args:
            youtube_id: YouTube视频ID
            
        Returns:
            (is_duplicate, reason) - is_duplicate为None表示缓存未命中
        """
        try:
            session = get_db_session()
            
            cache = session.query(DuplicateCache).filter(
                DuplicateCache.youtube_id == youtube_id
            ).first()
            
            session.close()
            
            if cache:
                logger.info(f"去重缓存命中: {youtube_id}")
                return cache.is_duplicate, cache.duplicate_reason or ""
            
            return None, ""
            
        except Exception as e:
            logger.error(f"检查去重缓存失败: {e}")
            return None, ""
    
    def _save_to_cache(self, youtube_id: str, youtube_url: str, 
                      video_info: Dict, is_duplicate: bool, reason: str):
        """
        保存到去重缓存
        
        Args:
            youtube_id: YouTube视频ID
            youtube_url: YouTube URL
            video_info: 视频信息
            is_duplicate: 是否重复
            reason: 重复原因
        """
        try:
            session = get_db_session()
            
            # 检查是否已存在
            cache = session.query(DuplicateCache).filter(
                DuplicateCache.youtube_id == youtube_id
            ).first()
            
            if cache:
                # 更新
                cache.is_duplicate = is_duplicate
                cache.duplicate_reason = reason
            else:
                # 新建
                cache = DuplicateCache(
                    youtube_id=youtube_id,
                    youtube_url=youtube_url,
                    title=video_info.get('title', '') if video_info else None,
                    duration=video_info.get('duration', 0) if video_info else None,
                    is_duplicate=is_duplicate,
                    duplicate_reason=reason
                )
                session.add(cache)
            
            session.commit()
            session.close()
            
            logger.debug(f"保存去重缓存: {youtube_id} - 重复: {is_duplicate}")
            
        except Exception as e:
            logger.error(f"保存去重缓存失败: {e}")
    
    def add_to_whitelist(self, youtube_id: str):
        """
        添加到白名单（允许处理即使检测到重复）
        
        Args:
            youtube_id: YouTube视频ID
        """
        try:
            session = get_db_session()
            
            cache = session.query(DuplicateCache).filter(
                DuplicateCache.youtube_id == youtube_id
            ).first()
            
            if cache:
                cache.is_duplicate = False
                cache.duplicate_reason = "已添加到白名单"
                session.commit()
            
            session.close()
            
            logger.info(f"添加到白名单: {youtube_id}")
            
        except Exception as e:
            logger.error(f"添加白名单失败: {e}")
    
    def clear_cache(self, youtube_id: Optional[str] = None):
        """
        清除去重缓存
        
        Args:
            youtube_id: YouTube视频ID，为None时清除所有
        """
        try:
            session = get_db_session()
            
            if youtube_id:
                session.query(DuplicateCache).filter(
                    DuplicateCache.youtube_id == youtube_id
                ).delete()
                logger.info(f"清除去重缓存: {youtube_id}")
            else:
                session.query(DuplicateCache).delete()
                logger.info("清除所有去重缓存")
            
            session.commit()
            session.close()
            
        except Exception as e:
            logger.error(f"清除去重缓存失败: {e}")


# 全局去重检查器实例
_dedup_checker: Optional[DeduplicationChecker] = None


def get_dedup_checker() -> DeduplicationChecker:
    """
    获取全局去重检查器实例（单例模式）
    
    Returns:
        去重检查器对象
    """
    global _dedup_checker
    if _dedup_checker is None:
        _dedup_checker = DeduplicationChecker()
    return _dedup_checker


if __name__ == '__main__':
    # 测试去重功能
    checker = DeduplicationChecker()
    
    # 测试本地去重
    is_dup, reason = checker.check_local_duplicate("test_video_id")
    print(f"本地去重: {is_dup}, 原因: {reason}")
    
    # 测试B站去重
    is_dup, reason = checker.check_bilibili_duplicate("测试视频标题", 300)
    print(f"B站去重: {is_dup}, 原因: {reason}")

