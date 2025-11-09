"""
元数据处理模块
处理 YouTube 到 Bilibili 的元数据映射和转换
"""

from typing import Dict, List, Any, Optional
from loguru import logger
import re


class MetadataProcessor:
    """元数据处理器"""
    
    # Bilibili 分区映射（基于关键词）
    TID_MAPPING = {
        '游戏': 17,          # 单机游戏
        'game': 17,
        'gaming': 17,
        '音乐': 28,          # 原创音乐
        'music': 28,
        '翻唱': 31,          # 翻唱
        'cover': 31,
        '舞蹈': 20,          # 宅舞
        'dance': 20,
        '美食': 76,          # 美食圈
        'food': 76,
        'cooking': 76,
        '科技': 188,         # 科技
        'tech': 188,
        'technology': 188,
        '科普': 201,         # 科学科普
        'science': 201,
        '运动': 234,         # 运动
        'sports': 234,
        '汽车': 223,         # 汽车
        'car': 223,
        'automotive': 223,
        '动物': 217,         # 动物圈
        'animal': 217,
        'pets': 217,
        '生活': 160,         # 生活
        'vlog': 160,
        'lifestyle': 160,
        '搞笑': 138,         # 搞笑
        'funny': 138,
        'comedy': 138,
        '知识': 201,         # 科学科普
        'education': 201,
        'tutorial': 201,
        '影视': 182,         # 影视杂谈
        'movie': 182,
        'film': 182,
        '电竞': 171,         # 电子竞技
        'esports': 171,
        'competitive': 171,
    }
    
    def __init__(self, config: Dict[str, Any]):
        """
        初始化元数据处理器
        
        Args:
            config: 配置字典
        """
        self.preserve_tags = config.get('metadata', {}).get('preserve_tags', True)
        self.preserve_description = config.get('metadata', {}).get('preserve_description', True)
        self.max_description_length = config.get('metadata', {}).get('max_description_length', 2000)
        self.max_tags = config.get('metadata', {}).get('max_tags', 10)
        self.default_tid = config.get('metadata', {}).get('default_tid', 171)
        self.translate_tags = config.get('metadata', {}).get('translate_tags', False)
        self.translate_metadata = config.get('metadata', {}).get('translate_metadata', True)  # 新增：是否翻译元数据
        
        # 初始化翻译器（仅在需要时）
        self.translator = None
        if self.translate_metadata:
            try:
                from local_translator import ArgosTranslator
                self.translator = ArgosTranslator()
                logger.info("元数据处理器初始化完成 - 启用元数据翻译")
            except Exception as e:
                logger.warning(f"无法初始化翻译器: {e}，元数据将保留原文")
                self.translate_metadata = False
                logger.info("元数据处理器初始化完成 - 元数据翻译已禁用")
        else:
            logger.info("元数据处理器初始化完成")
    
    def process_metadata(self, yt_metadata: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理 YouTube 元数据，转换为 Bilibili 格式
        
        Args:
            yt_metadata: YouTube 元数据
            
        Returns:
            Bilibili 元数据
        """
        logger.info(f"处理元数据: {yt_metadata.get('title', 'Unknown')}")
        
        # 处理标题
        title = self._process_title(yt_metadata.get('title', ''))
        
        # 处理描述
        description = self._process_description(yt_metadata.get('description', ''))
        
        # 处理标签
        tags = self._process_tags(yt_metadata.get('tags', []))
        
        # 推断分区
        tid = self._infer_tid(yt_metadata)
        
        # 确保所有字段都有有效值
        bilibili_metadata = {
            'title': title or '无标题视频',
            'desc': description or '精彩视频内容，欢迎观看',
            'tag': ','.join(tags) if tags else '精选,推荐',
            'tid': tid,
            'copyright': 1,  # 1 表示原创
        }
        
        logger.debug(f"元数据处理完成 - 分区: {tid}, 标签数: {len(tags)}")
        return bilibili_metadata
    
    def _process_title(self, title: str) -> str:
        """
        处理标题
        
        Args:
            title: 原始标题
            
        Returns:
            处理后的标题
        """
        if not title:
            return "无标题视频"
        
        # 移除特殊字符
        title = self._clean_text(title)
        
        # 翻译标题（如果启用）
        if self.translate_metadata and self.translator:
            try:
                logger.info(f"翻译标题: {title[:50]}...")
                translated = self.translator.translate_text(title, from_lang='en', to_lang='zh')
                if translated and translated != title:
                    title = translated
                    logger.success(f"✓ 标题已翻译: {title[:50]}...")
            except Exception as e:
                logger.warning(f"标题翻译失败: {e}，使用原文")
        
        # 限制长度（Bilibili 标题最长 80 字符）
        max_length = 80
        if len(title) > max_length:
            title = title[:max_length - 3] + "..."
            logger.debug(f"标题过长，已截断: {title}")
        
        return title
    
    def _process_description(self, description: str) -> str:
        """
        处理描述
        
        Args:
            description: 原始描述
            
        Returns:
            处理后的描述
        """
        # 准备QQ群信息（始终添加）
        qq_group_info = "🎯 交流群：1072949174\n━━━━━━━━━━━━━━━━━━━━\n\n"
        
        if not self.preserve_description:
            return qq_group_info + "精彩视频内容，欢迎观看"
        
        if not description:
            return qq_group_info + "精彩视频内容，欢迎观看"
        
        # 过滤掉不需要的内容
        description = self._clean_description(description)
        
        # 限制长度（翻译前）- 太长会影响翻译速度
        original_description = description
        if len(description) > self.max_description_length:
            description = description[:self.max_description_length - 200]  # 留空间给翻译后的文本
            logger.debug("描述过长，翻译前已截断")
        
        # 翻译描述（如果启用）
        if self.translate_metadata and self.translator:
            try:
                logger.info("翻译简介...")
                # 分段翻译（按行）
                lines = description.split('\n')
                translated_lines = []
                
                for line in lines[:20]:  # 只翻译前20行
                    if line.strip():
                        # 跳过 URL 行
                        if line.strip().startswith('http'):
                            continue  # 完全跳过URL行，不添加到结果中
                        else:
                            try:
                                translated = self.translator.translate_text(line, from_lang='en', to_lang='zh')
                                translated_lines.append(translated if translated else line)
                            except:
                                translated_lines.append(line)
                    else:
                        translated_lines.append(line)
                
                description = '\n'.join(translated_lines)
                logger.success("✓ 简介已翻译")
            except Exception as e:
                logger.warning(f"简介翻译失败: {e}，使用原文")
        
        # 再次检查长度
        if len(description) > self.max_description_length - 50:
            description = description[:self.max_description_length - 50]
        
        # 清理空行
        description = re.sub(r'\n{3,}', '\n\n', description)
        description = description.strip()
        
        # 在开头添加QQ群信息（如果还没有的话）
        qq_group_info = "🎯 交流群：1072949174\n━━━━━━━━━━━━━━━━━━━━\n\n"
        if not description.startswith("🎯 交流群"):
            description = qq_group_info + description
        
        return description
    
    def _process_tags(self, tags: List[str]) -> List[str]:
        """
        处理标签
        
        Args:
            tags: 原始标签列表
            
        Returns:
            处理后的标签列表
        """
        if not self.preserve_tags or not tags:
            return ['精选', '推荐']
        
        processed_tags = []
        
        for tag in tags:
            # 清理标签
            tag = self._clean_text(tag)
            
            # 过滤过长的标签
            if len(tag) > 20:
                continue
            
            # 过滤空标签
            if not tag:
                continue
            
            # 过滤与YouTube相关的标签
            if tag.lower() in ['youtube', 'yt', '搬运', '转载']:
                continue
            
            # 翻译标签（简单处理）
            if self.translate_tags:
                tag = self._translate_tag(tag)
            
            processed_tags.append(tag)
            
            # 限制标签数量
            if len(processed_tags) >= self.max_tags:
                break
        
        # 如果没有标签，使用默认标签
        if not processed_tags:
            processed_tags = ['精选', '推荐']
        
        logger.debug(f"处理标签: {processed_tags}")
        return processed_tags[:self.max_tags]
    
    def _infer_tid(self, metadata: Dict[str, Any]) -> int:
        """
        推断 Bilibili 分区
        
        Args:
            metadata: 视频元数据
            
        Returns:
            分区 ID
        """
        # 从标题、标签、分类推断
        text_to_check = ' '.join([
            metadata.get('title', '').lower(),
            ' '.join(metadata.get('tags', [])).lower(),
            ' '.join(metadata.get('categories', [])).lower(),
        ])
        
        # 匹配关键词
        for keyword, tid in self.TID_MAPPING.items():
            if keyword.lower() in text_to_check:
                logger.info(f"根据关键词 '{keyword}' 推断分区: {tid}")
                return tid
        
        # 默认分区
        logger.info(f"使用默认分区: {self.default_tid}")
        return self.default_tid
    
    def _clean_description(self, description: str) -> str:
        """
        清理描述，移除不需要的内容
        
        Args:
            description: 原始描述
            
        Returns:
            清理后的描述
        """
        # 按行分割
        lines = description.split('\n')
        cleaned_lines = []
        
        for line in lines:
            line_stripped = line.strip()
            
            # 过滤所有包含http/https的链接行
            if 'http://' in line_stripped.lower() or 'https://' in line_stripped.lower():
                continue
            
            # 过滤YouTube链接
            if 'youtube.com' in line_stripped.lower() or 'youtu.be' in line_stripped.lower():
                continue
            
            # 过滤互联网档案馆信息
            if '互联网档案馆' in line_stripped or 'archive.org' in line_stripped.lower():
                continue
            if '存档' in line_stripped and '存档日期' in line_stripped:
                continue
            
            # 过滤转载声明
            if '本视频转载自' in line_stripped or '如有侵权' in line_stripped:
                continue
            if 'youtube' in line_stripped.lower() and ('转载' in line_stripped or '搬运' in line_stripped):
                continue
            
            # 过滤分隔线
            if line_stripped in ['---', '———', '===', '***']:
                continue
            
            cleaned_lines.append(line)
        
        return '\n'.join(cleaned_lines)
    
    def _clean_text(self, text: str) -> str:
        """
        清理文本，移除特殊字符
        
        Args:
            text: 原始文本
            
        Returns:
            清理后的文本
        """
        # 移除控制字符
        text = ''.join(char for char in text if ord(char) >= 32 or char == '\n')
        
        # 移除多余的空白
        text = re.sub(r'\s+', ' ', text)
        
        return text.strip()
    
    def _translate_tag(self, tag: str) -> str:
        """
        简单的标签翻译（可扩展）
        
        Args:
            tag: 英文标签
            
        Returns:
            翻译后的标签
        """
        # 简单的翻译映射
        translations = {
            'gaming': '游戏',
            'music': '音乐',
            'tutorial': '教程',
            'review': '评测',
            'gameplay': '游戏实况',
            'funny': '搞笑',
            'vlog': '生活',
            'cooking': '美食',
            'travel': '旅游',
            'tech': '科技',
            'news': '资讯',
        }
        
        return translations.get(tag.lower(), tag)
    
    def validate_metadata(self, metadata: Dict[str, Any]) -> bool:
        """
        验证元数据是否符合 Bilibili 要求
        
        Args:
            metadata: 元数据字典
            
        Returns:
            是否有效
        """
        # 检查必需字段
        required_fields = ['title', 'desc', 'tid']
        for field in required_fields:
            if field not in metadata or not metadata[field]:
                logger.error(f"元数据缺少必需字段: {field}")
                return False
        
        # 检查标题长度
        if len(metadata['title']) > 80:
            logger.error(f"标题过长: {len(metadata['title'])} > 80")
            return False
        
        # 检查描述长度
        if len(metadata['desc']) > 2000:
            logger.error(f"描述过长: {len(metadata['desc'])} > 2000")
            return False
        
        # 检查分区 ID
        if not isinstance(metadata['tid'], int) or metadata['tid'] <= 0:
            logger.error(f"分区 ID 无效: {metadata['tid']}")
            return False
        
        logger.debug("元数据验证通过")
        return True
    
    def add_custom_tags(self, metadata: Dict[str, Any], custom_tags: List[str]) -> Dict[str, Any]:
        """
        添加自定义标签
        
        Args:
            metadata: 元数据字典
            custom_tags: 自定义标签列表
            
        Returns:
            更新后的元数据
        """
        existing_tags = metadata.get('tag', '').split(',')
        existing_tags = [t.strip() for t in existing_tags if t.strip()]
        
        for tag in custom_tags:
            if tag not in existing_tags and len(existing_tags) < self.max_tags:
                existing_tags.append(tag)
        
        metadata['tag'] = ','.join(existing_tags[:self.max_tags])
        return metadata
    
    def set_tid(self, metadata: Dict[str, Any], tid: int) -> Dict[str, Any]:
        """
        设置分区 ID
        
        Args:
            metadata: 元数据字典
            tid: 分区 ID
            
        Returns:
            更新后的元数据
        """
        metadata['tid'] = tid
        logger.info(f"手动设置分区: {tid}")
        return metadata


def get_tid_by_name(name: str) -> Optional[int]:
    """
    根据分区名称获取 ID
    
    Args:
        name: 分区名称
        
    Returns:
        分区 ID，未找到返回 None
    """
    tid_names = {
        '电子竞技': 171,
        '单机游戏': 17,
        '网络游戏': 65,
        '手机游戏': 172,
        '原创音乐': 28,
        '翻唱': 31,
        '演奏': 59,
        '宅舞': 20,
        '街舞': 198,
        '美食': 76,
        '科技': 188,
        '数码': 95,
        '科普': 201,
        '运动': 234,
        '汽车': 223,
        '动物': 217,
        '生活': 160,
        '搞笑': 138,
        '影视': 182,
        '日常': 21,
    }
    
    return tid_names.get(name)


if __name__ == "__main__":
    # 测试代码
    config = {
        'metadata': {
            'preserve_tags': True,
            'preserve_description': True,
            'max_description_length': 2000,
            'max_tags': 10,
            'default_tid': 171,
            'translate_tags': False,
        }
    }
    
    processor = MetadataProcessor(config)
    
    # 测试元数据
    test_metadata = {
        'title': 'Amazing Gaming Montage - Epic Moments',
        'description': 'This is a test video with a long description...',
        'tags': ['gaming', 'montage', 'epic', 'gameplay'],
        'categories': ['Gaming'],
        'uploader': 'TestChannel',
        'webpage_url': 'https://www.youtube.com/watch?v=test',
    }
    
    result = processor.process_metadata(test_metadata)
    print("处理后的元数据:")
    print(result)
    
    # 验证
    is_valid = processor.validate_metadata(result)
    print(f"\n元数据有效: {is_valid}")

