"""
内容优化模块
使用AI优化标题、封面、标签和描述
"""

import os
import re
from typing import Dict, List, Optional, Tuple
from loguru import logger
from PIL import Image, ImageDraw, ImageFont
import jieba.analyse
from utils import get_config


class ContentOptimizer:
    """内容优化器"""
    
    def __init__(self, config: Dict = None):
        """
        初始化内容优化器
        
        Args:
            config: 配置字典
        """
        if config is None:
            from utils import get_config
            config = get_config().config
        
        self.config = config.get('ai_optimization', {})
        self.enabled = self.config.get('enabled', False)
        self.provider = self.config.get('provider', 'openai')
        self.api_key = self.config.get('api_key', '')
        
        logger.info(f"内容优化器初始化 - 启用: {self.enabled}, 提供商: {self.provider}")
    
    def optimize_title(self, original_title: str, video_info: Dict = None) -> str:
        """
        优化标题（使用AI）
        
        Args:
            original_title: 原始标题
            video_info: 视频信息（可选）
            
        Returns:
            优化后的标题
        """
        if not self.enabled or not self.config.get('optimize_title', True):
            return original_title
        
        try:
            if self.provider == 'openai':
                return self._optimize_title_openai(original_title, video_info)
            elif self.provider == 'claude':
                return self._optimize_title_claude(original_title, video_info)
            else:
                logger.warning(f"不支持的AI提供商: {self.provider}")
                return original_title
        except Exception as e:
            logger.error(f"标题优化失败: {e}")
            return original_title
    
    def _optimize_title_openai(self, title: str, video_info: Dict = None) -> str:
        """使用OpenAI优化标题"""
        try:
            from openai import OpenAI
            
            client = OpenAI(api_key=self.api_key)
            
            prompt = f"""将以下YouTube标题改写为适合Bilibili的标题：
- 保持原意，增强吸引力
- 符合中文用户习惯
- 长度控制在20-40字
- 可适当添加emoji
- 避免敏感词汇

原标题：{title}

请直接输出优化后的标题，不要其他说明。"""
            
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "你是一个专业的视频标题优化专家。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=100
            )
            
            optimized_title = response.choices[0].message.content.strip()
            logger.info(f"标题优化: {title[:30]}... → {optimized_title}")
            
            return optimized_title
            
        except Exception as e:
            logger.error(f"OpenAI标题优化失败: {e}")
            return title
    
    def _optimize_title_claude(self, title: str, video_info: Dict = None) -> str:
        """使用Claude优化标题"""
        try:
            from anthropic import Anthropic
            
            client = Anthropic(api_key=self.api_key)
            
            message = client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=100,
                messages=[
                    {"role": "user", "content": f"将这个YouTube标题改写为适合Bilibili的中文标题（20-40字，吸引人）：{title}"}
                ]
            )
            
            optimized_title = message.content[0].text.strip()
            logger.info(f"标题优化: {title[:30]}... → {optimized_title}")
            
            return optimized_title
            
        except Exception as e:
            logger.error(f"Claude标题优化失败: {e}")
            return title
    
    def extract_best_frame(self, video_path: str, output_path: str = None) -> str:
        """
        提取视频最佳帧作为封面
        
        Args:
            video_path: 视频文件路径
            output_path: 输出图片路径
            
        Returns:
            封面图片路径
        """
        try:
            import cv2
            
            if output_path is None:
                output_path = video_path.rsplit('.', 1)[0] + '_cover.jpg'
            
            # 打开视频
            cap = cv2.VideoCapture(video_path)
            
            if not cap.isOpened():
                logger.error(f"无法打开视频: {video_path}")
                return None
            
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            
            # 选择视频1/3处的帧（通常画面比较稳定）
            target_frame = total_frames // 3
            
            cap.set(cv2.CAP_PROP_POS_FRAMES, target_frame)
            ret, frame = cap.read()
            
            if ret:
                # 保存帧
                cv2.imwrite(output_path, frame)
                logger.info(f"提取封面成功: {output_path}")
            else:
                logger.error("提取帧失败")
                output_path = None
            
            cap.release()
            return output_path
            
        except Exception as e:
            logger.error(f"提取封面失败: {e}")
            return None
    
    def add_title_watermark(self, image_path: str, title: str, output_path: str = None) -> str:
        """
        在封面上添加中文标题水印
        
        Args:
            image_path: 原始图片路径
            title: 标题文字
            output_path: 输出图片路径
            
        Returns:
            处理后的图片路径
        """
        try:
            if output_path is None:
                output_path = image_path.rsplit('.', 1)[0] + '_watermarked.jpg'
            
            # 打开图片
            img = Image.open(image_path)
            draw = ImageDraw.Draw(img)
            
            # 尝试加载中文字体
            font_size = max(30, img.width // 25)
            try:
                # Windows字体路径
                font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", font_size)
            except:
                try:
                    # Linux字体路径
                    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", font_size)
                except:
                    font = ImageFont.load_default()
            
            # 计算文本位置（底部居中）
            bbox = draw.textbbox((0, 0), title, font=font)
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]
            
            x = (img.width - text_width) / 2
            y = img.height - text_height - 40
            
            # 绘制半透明背景
            padding = 20
            draw.rectangle(
                [(x - padding, y - padding), 
                 (x + text_width + padding, y + text_height + padding)],
                fill=(0, 0, 0, 180)
            )
            
            # 绘制文字
            draw.text((x, y), title, font=font, fill=(255, 255, 255))
            
            # 保存
            img.save(output_path, quality=95)
            logger.info(f"添加水印成功: {output_path}")
            
            return output_path
            
        except Exception as e:
            logger.error(f"添加水印失败: {e}")
            return image_path
    
    def generate_tags(self, title: str, description: str = "") -> List[str]:
        """
        生成SEO标签
        
        Args:
            title: 标题
            description: 描述
            
        Returns:
            标签列表
        """
        try:
            # 合并文本
            text = f"{title} {description}"
            
            # 使用jieba提取关键词
            keywords = jieba.analyse.extract_tags(text, topK=10, withWeight=False)
            
            # 过滤和清理
            tags = []
            for kw in keywords:
                if len(kw) >= 2 and len(kw) <= 20:
                    tags.append(kw)
            
            logger.info(f"生成标签: {tags}")
            return tags[:10]  # 最多10个
            
        except Exception as e:
            logger.error(f"生成标签失败: {e}")
            return []
    
    def optimize_description(self, original_desc: str, video_info: Dict = None) -> str:
        """
        优化描述
        
        Args:
            original_desc: 原始描述
            video_info: 视频信息
            
        Returns:
            优化后的描述
        """
        if not self.enabled or not self.config.get('optimize_description', True):
            return original_desc
        
        # 限制长度
        max_length = 2000
        if len(original_desc) > max_length:
            original_desc = original_desc[:max_length-50]
        
        return original_desc


# 全局优化器实例
_content_optimizer = None


def get_content_optimizer() -> ContentOptimizer:
    """获取全局内容优化器实例"""
    global _content_optimizer
    if _content_optimizer is None:
        _content_optimizer = ContentOptimizer()
    return _content_optimizer

