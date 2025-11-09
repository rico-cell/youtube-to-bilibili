"""
内容过滤模块
智能评估视频质量，过滤不符合要求的内容
"""

from typing import Dict, Tuple, List
from loguru import logger
from utils import get_config


class ContentFilter:
    """内容过滤器"""
    
    def __init__(self, config: Dict = None):
        """
        初始化内容过滤器
        
        Args:
            config: 配置字典
        """
        if config is None:
            from utils import get_config
            config = get_config().config
        
        self.config = config.get('content_filter', {})
        self.enabled = self.config.get('enabled', False)
        self.min_views = self.config.get('min_views', 10000)
        self.min_like_rate = self.config.get('min_like_rate', 0.02)
        self.min_duration = self.config.get('min_duration', 180)
        self.max_duration = self.config.get('max_duration', 1200)
        self.blacklist_channels = set(self.config.get('blacklist_channels', []))
        self.blacklist_keywords = set(self.config.get('blacklist_keywords', []))
        
        logger.info(f"内容过滤器初始化 - 启用: {self.enabled}")
    
    def check_video(self, video_info: Dict) -> Tuple[bool, int, str]:
        """
        检查视频是否通过过滤
        
        Args:
            video_info: 视频信息字典
            
        Returns:
            (is_pass, score, reason)
        """
        if not self.enabled:
            return True, 100, "过滤器未启用"
        
        score = 100
        reasons = []
        
        # 1. 观看量检查
        views = video_info.get('view_count', 0)
        if views < self.min_views:
            score -= 30
            reasons.append(f"观看量不足（{views} < {self.min_views}）")
        
        # 2. 点赞率检查
        likes = video_info.get('like_count', 0)
        if views > 0:
            like_rate = likes / views
            if like_rate < self.min_like_rate:
                score -= 20
                reasons.append(f"点赞率过低（{like_rate:.2%} < {self.min_like_rate:.2%}）")
        
        # 3. 时长检查
        duration = video_info.get('duration', 0)
        if duration < self.min_duration:
            score -= 20
            reasons.append(f"时长过短（{duration}秒 < {self.min_duration}秒）")
        elif duration > self.max_duration:
            score -= 15
            reasons.append(f"时长过长（{duration}秒 > {self.max_duration}秒）")
        
        # 4. 频道黑名单检查
        channel = video_info.get('channel', '') or video_info.get('uploader', '')
        if channel in self.blacklist_channels:
            score = 0
            reasons.append(f"频道在黑名单中（{channel}）")
        
        # 5. 关键词黑名单检查
        title = video_info.get('title', '').lower()
        for keyword in self.blacklist_keywords:
            if keyword.lower() in title:
                score -= 25
                reasons.append(f"标题包含黑名单关键词（{keyword}）")
        
        # 判断是否通过
        is_pass = score >= 50
        reason = "; ".join(reasons) if reasons else "通过所有检查"
        
        return is_pass, score, reason
    
    def check_duration(self, duration: int) -> bool:
        """
        检查时长是否符合要求
        
        Args:
            duration: 时长（秒）
            
        Returns:
            是否符合要求
        """
        return self.min_duration <= duration <= self.max_duration
    
    def add_to_blacklist(self, channel: str = None, keyword: str = None):
        """
        添加到黑名单
        
        Args:
            channel: 频道名
            keyword: 关键词
        """
        if channel:
            self.blacklist_channels.add(channel)
            logger.info(f"添加频道到黑名单: {channel}")
        
        if keyword:
            self.blacklist_keywords.add(keyword)
            logger.info(f"添加关键词到黑名单: {keyword}")


class DecisionEngine:
    """自动化决策引擎"""
    
    def __init__(self):
        """初始化决策引擎"""
        self.content_filter = ContentFilter()
    
    def evaluate(self, video_info: Dict) -> Dict[str, any]:
        """
        综合评估视频
        
        Args:
            video_info: 视频信息
            
        Returns:
            评估结果
        """
        # 内容过滤
        is_pass, score, reason = self.content_filter.check_video(video_info)
        
        # 计算推荐度
        recommendation = "强烈推荐" if score >= 80 else "推荐" if score >= 60 else "不推荐" if score >= 40 else "拒绝"
        
        return {
            'score': score,
            'is_pass': is_pass,
            'reason': reason,
            'recommendation': recommendation,
            'details': {
                'views': video_info.get('view_count', 0),
                'likes': video_info.get('like_count', 0),
                'duration': video_info.get('duration', 0),
                'channel': video_info.get('channel', 'Unknown')
            }
        }


# 全局过滤器实例
_content_filter = None


def get_content_filter() -> ContentFilter:
    """获取全局内容过滤器实例"""
    global _content_filter
    if _content_filter is None:
        _content_filter = ContentFilter()
    return _content_filter

