"""
YouTube 视频下载模块
使用 yt-dlp 下载视频并提取元数据
"""

import os
import yt_dlp
from typing import Dict, List, Optional, Any
from loguru import logger
from utils import sanitize_filename, ensure_dir, format_size, retry_on_failure


class YouTubeDownloader:
    """YouTube 视频下载器"""
    
    def __init__(self, output_dir: str = "./downloads", quality: str = "best", 
                 format: str = "mp4", proxy: Optional[str] = None):
        """
        初始化下载器
        
        Args:
            output_dir: 输出目录
            quality: 质量设置 (best, 1080p, 720p, 480p)
            format: 输出格式
            proxy: 代理地址
        """
        self.output_dir = output_dir
        self.quality = quality
        self.format = format
        self.proxy = proxy
        
        ensure_dir(self.output_dir)
        logger.info(f"YouTube 下载器初始化完成 - 输出目录: {self.output_dir}")
    
    def _get_ydl_opts(self, output_template: str, download_subtitles: bool = True) -> Dict[str, Any]:
        """
        获取 yt-dlp 选项
        
        Args:
            output_template: 输出文件名模板
            download_subtitles: 是否下载字幕
            
        Returns:
            yt-dlp 选项字典
        """
        # 根据质量设置选择格式
        format_selector = self._get_format_selector()
        
        opts = {
            'format': format_selector,
            'outtmpl': output_template,
            'writesubtitles': download_subtitles,  # 下载字幕
            'writeautomaticsub': download_subtitles,  # 下载自动生成的字幕
            'subtitleslangs': ['zh-Hans', 'zh-Hant', 'zh-CN', 'zh-TW', 'zh', 'en'],  # 优先中文字幕
            'writethumbnail': True,  # 下载缩略图
            'keepvideo': True,  # 保留原始视频文件
            'ignoreerrors': True,  # 忽略字幕下载错误，继续下载视频
            'no_warnings': False,
            'extract_flat': False,
            'postprocessors': [{
                'key': 'FFmpegVideoConvertor',
                'preferedformat': self.format,
            }, {
                'key': 'FFmpegMetadata',
                'add_metadata': True,
            }, {
                'key': 'FFmpegThumbnailsConvertor',
                'format': 'jpg',  # 转换封面为 jpg 格式
            }, {
                'key': 'EmbedThumbnail',
                'already_have_thumbnail': True,  # 使用已有的缩略图
            }],
            'postprocessor_args': {
                'EmbedThumbnail': ['-write_thumbnail'],  # 保留原始缩略图
            },
        }
        
        # 如果要下载字幕，添加字幕嵌入后处理器（但即使失败也不要中断）
        if download_subtitles:
            opts['postprocessors'].append({
                'key': 'FFmpegEmbedSubtitle',
                'already_have_subtitle': False
            })
            # 即使字幕下载失败也继续
            opts['skip_download'] = False
        
        # 添加代理设置
        if self.proxy:
            opts['proxy'] = self.proxy
            logger.info(f"使用代理: {self.proxy}")
        
        return opts
    
    def _get_format_selector(self) -> str:
        """
        根据质量设置获取格式选择器
        
        Returns:
            格式选择器字符串
        """
        if self.quality == "best":
            # 选择最高质量的视频+音频
            return "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best"
        elif self.quality == "1080p":
            return "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080][ext=mp4]/best"
        elif self.quality == "720p":
            return "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best"
        elif self.quality == "480p":
            return "bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/best[height<=480][ext=mp4]/best"
        else:
            return "best"
    
    @retry_on_failure(max_attempts=3, delay=5)
    def download_video(self, url: str, custom_filename: Optional[str] = None, 
                      download_subtitles: bool = True) -> Dict[str, Any]:
        """
        下载单个视频
        
        Args:
            url: YouTube 视频 URL
            custom_filename: 自定义文件名（不含扩展名）
            download_subtitles: 是否下载中文字幕
            
        Returns:
            包含视频信息的字典：
            {
                'video_path': 视频文件路径,
                'thumbnail_path': 缩略图路径,
                'subtitle_path': 字幕文件路径,
                'has_chinese_subtitle': 是否有中文字幕,
                'metadata': 元数据字典
            }
        """
        logger.info(f"开始下载视频: {url}")
        
        # 先获取视频信息
        video_info = self.get_video_info(url)
        
        # 检查是否有中文字幕
        has_chinese_subtitle = self._check_chinese_subtitle(video_info)
        if download_subtitles:
            if has_chinese_subtitle:
                logger.info("✓ 检测到中文字幕")
            else:
                logger.warning("⚠ 未检测到中文字幕，将尝试下载英文字幕")
        
        # 生成输出文件名
        if custom_filename:
            filename = sanitize_filename(custom_filename)
        else:
            filename = sanitize_filename(video_info['title'])
        
        # 为每个视频创建独立的文件夹
        video_dir = os.path.join(self.output_dir, filename)
        ensure_dir(video_dir)
        logger.info(f"视频保存目录: {video_dir}")
        
        output_template = os.path.join(video_dir, f"{filename}.%(ext)s")
        
        # 下载视频
        ydl_opts = self._get_ydl_opts(output_template, download_subtitles)
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                try:
                    ydl.download([url])
                except Exception as e:
                    # 如果是字幕下载错误，尝试只下载视频
                    if '429' in str(e) or 'subtitle' in str(e).lower():
                        logger.warning(f"字幕下载失败: {e}")
                        logger.info("尝试仅下载视频，不下载字幕...")
                        
                        # 禁用字幕重新下载
                        ydl_opts_no_sub = self._get_ydl_opts(output_template, download_subtitles=False)
                        with yt_dlp.YoutubeDL(ydl_opts_no_sub) as ydl2:
                            ydl2.download([url])
                    else:
                        raise
            
            # 确定实际的视频文件路径（在视频专属文件夹中）
            video_path = os.path.join(video_dir, f"{filename}.{self.format}")
            
            # 检查文件是否存在
            if not os.path.exists(video_path):
                # 尝试查找其他可能的文件名（包括带格式代码的）
                import glob
                possible_patterns = [
                    os.path.join(video_dir, f"{filename}.f*.{self.format}"),  # 如 .f401.mp4
                    os.path.join(video_dir, f"{filename}.*.{self.format}"),
                    os.path.join(video_dir, f"{filename}.mkv"),
                    os.path.join(video_dir, f"{filename}.webm"),
                    os.path.join(video_dir, f"{filename}.f*.mkv"),
                    os.path.join(video_dir, f"{filename}.f*.webm"),
                ]
                
                found = False
                for pattern in possible_patterns:
                    matches = glob.glob(pattern)
                    if matches:
                        video_path = matches[0]  # 使用第一个匹配的文件
                        found = True
                        logger.info(f"找到视频文件: {os.path.basename(video_path)}")
                        break
                
                if not found:
                    raise FileNotFoundError(f"下载完成但找不到视频文件: {video_path}")
            
            # 缩略图路径（在视频专属文件夹中）
            thumbnail_path = os.path.join(video_dir, f"{filename}.jpg")
            if not os.path.exists(thumbnail_path):
                png_path = os.path.join(video_dir, f"{filename}.png")
                if os.path.exists(png_path):
                    thumbnail_path = png_path
            if not os.path.exists(thumbnail_path):
                webp_path = os.path.join(video_dir, f"{filename}.webp")
                if os.path.exists(webp_path):
                    thumbnail_path = webp_path
            if not os.path.exists(thumbnail_path):
                jpeg_path = os.path.join(video_dir, f"{filename}.jpeg")
                thumbnail_path = jpeg_path if os.path.exists(jpeg_path) else None
            
            # 查找字幕文件（在视频专属文件夹中）
            subtitle_path = self._find_subtitle_file_in_dir(filename, video_dir)
            
            file_size = os.path.getsize(video_path)
            logger.success(f"视频下载成功: {video_path} ({format_size(file_size)})")
            
            # 确保封面文件存在且被记录，并备份以防被删除
            if thumbnail_path and os.path.exists(thumbnail_path):
                logger.success(f"封面文件: {thumbnail_path}")
                
                # 立即备份封面为多种格式，防止 ffmpeg 处理时删除
                import shutil
                backup_paths = []
                
                # 备份为 .jpg
                jpg_path = os.path.join(video_dir, f"{filename}.jpg")
                if thumbnail_path != jpg_path and not os.path.exists(jpg_path):
                    try:
                        shutil.copy(thumbnail_path, jpg_path)
                        backup_paths.append(jpg_path)
                        logger.info(f"已备份封面: {os.path.basename(jpg_path)}")
                    except Exception as e:
                        logger.warning(f"备份 jpg 封面失败: {e}")
                
                # 备份为 .png
                png_path = os.path.join(video_dir, f"{filename}.png")
                if thumbnail_path != png_path and not os.path.exists(png_path):
                    try:
                        shutil.copy(thumbnail_path, png_path)
                        backup_paths.append(png_path)
                        logger.info(f"已备份封面: {os.path.basename(png_path)}")
                    except Exception as e:
                        logger.warning(f"备份 png 封面失败: {e}")
                
                # 备份原始封面为 cover.jpg（永久保留）
                cover_backup = os.path.join(video_dir, "cover.jpg")
                if not os.path.exists(cover_backup):
                    try:
                        shutil.copy(thumbnail_path, cover_backup)
                        backup_paths.append(cover_backup)
                        logger.info(f"已创建永久封面备份: cover.jpg")
                    except Exception as e:
                        logger.warning(f"备份 cover 封面失败: {e}")
                
                # 【新增】集中备份封面到 covers 文件夹（以视频名称命名的子文件夹）
                covers_root = os.path.join(self.output_dir, "covers")
                video_covers_dir = os.path.join(covers_root, filename)
                try:
                    ensure_dir(video_covers_dir)
                    
                    # 获取封面文件的扩展名
                    cover_ext = os.path.splitext(thumbnail_path)[1]
                    if not cover_ext:
                        cover_ext = '.jpg'  # 默认使用 .jpg
                    
                    # 在 covers/视频名称/ 文件夹中保存封面
                    centralized_cover = os.path.join(video_covers_dir, f"cover{cover_ext}")
                    
                    if not os.path.exists(centralized_cover):
                        shutil.copy(thumbnail_path, centralized_cover)
                        logger.success(f"✓ 封面已备份到集中存储: covers/{filename}/cover{cover_ext}")
                    
                    # 同时保存一份 jpg 格式（如果原始不是 jpg）
                    if cover_ext.lower() not in ['.jpg', '.jpeg']:
                        jpg_centralized = os.path.join(video_covers_dir, "cover.jpg")
                        if os.path.exists(jpg_path):
                            shutil.copy(jpg_path, jpg_centralized)
                        elif os.path.exists(cover_backup):
                            shutil.copy(cover_backup, jpg_centralized)
                        logger.info(f"  └─ 同时保存 JPG 格式: covers/{filename}/cover.jpg")
                    
                except Exception as e:
                    logger.warning(f"集中备份封面失败: {e}")
                
                # 更新 thumbnail_path 为备份的 jpg 文件
                if os.path.exists(jpg_path):
                    thumbnail_path = jpg_path
                elif os.path.exists(cover_backup):
                    thumbnail_path = cover_backup
            else:
                logger.warning("未找到封面文件")
            
            if subtitle_path:
                logger.success(f"字幕文件: {subtitle_path}")
            
            # 提取元数据
            metadata = self.extract_metadata(video_info)
            
            return {
                'video_path': video_path,
                'thumbnail_path': thumbnail_path,
                'subtitle_path': subtitle_path,
                'has_chinese_subtitle': has_chinese_subtitle,
                'metadata': metadata,
                'video_id': video_info.get('id', '')
            }
            
        except Exception as e:
            logger.error(f"下载视频失败: {e}")
            raise
    
    def _check_chinese_subtitle(self, video_info: Dict[str, Any]) -> bool:
        """
        检查视频是否有中文字幕
        
        Args:
            video_info: 视频信息
            
        Returns:
            是否有中文字幕
        """
        subtitles = video_info.get('subtitles', {})
        automatic_captions = video_info.get('automatic_captions', {})
        
        # 检查手动字幕
        chinese_codes = ['zh', 'zh-Hans', 'zh-Hant', 'zh-CN', 'zh-TW', 'zh-HK']
        for code in chinese_codes:
            if code in subtitles:
                return True
        
        # 检查自动生成的字幕
        for code in chinese_codes:
            if code in automatic_captions:
                return True
        
        return False
    
    def _find_subtitle_file(self, filename: str) -> Optional[str]:
        """
        查找下载的字幕文件（向后兼容，在根目录查找）
        
        Args:
            filename: 基础文件名
            
        Returns:
            字幕文件路径，如果没有则返回 None
        """
        return self._find_subtitle_file_in_dir(filename, self.output_dir)
    
    def _find_subtitle_file_in_dir(self, filename: str, search_dir: str) -> Optional[str]:
        """
        在指定目录查找下载的字幕文件
        
        Args:
            filename: 基础文件名
            search_dir: 搜索目录
            
        Returns:
            字幕文件路径，如果没有则返回 None
        """
        # 可能的字幕扩展名
        subtitle_exts = ['.zh-Hans.srt', '.zh-Hant.srt', '.zh-Hans.vtt', '.zh-Hant.vtt',
                        '.zh-CN.srt', '.zh-TW.srt', '.zh.srt', '.en.srt', '.srt', 
                        '.zh-CN.vtt', '.zh-TW.vtt', '.zh.vtt', '.en.vtt', '.vtt']
        
        for ext in subtitle_exts:
            subtitle_path = os.path.join(search_dir, f"{filename}{ext}")
            if os.path.exists(subtitle_path):
                return subtitle_path
        
        return None
    
    def get_video_info(self, url: str) -> Dict[str, Any]:
        """
        获取视频信息（不下载）
        
        Args:
            url: YouTube 视频 URL
            
        Returns:
            视频信息字典
        """
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': False,
        }
        
        if self.proxy:
            ydl_opts['proxy'] = self.proxy
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
            return info
        except Exception as e:
            logger.error(f"获取视频信息失败: {e}")
            raise
    
    def extract_metadata(self, video_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        从视频信息中提取元数据
        
        Args:
            video_info: yt-dlp 返回的视频信息
            
        Returns:
            清理后的元数据字典
        """
        metadata = {
            'title': video_info.get('title', ''),
            'description': video_info.get('description', ''),
            'uploader': video_info.get('uploader', ''),
            'uploader_id': video_info.get('uploader_id', ''),
            'channel': video_info.get('channel', ''),
            'channel_id': video_info.get('channel_id', ''),
            'duration': video_info.get('duration', 0),
            'view_count': video_info.get('view_count', 0),
            'like_count': video_info.get('like_count', 0),
            'upload_date': video_info.get('upload_date', ''),
            'tags': video_info.get('tags', []),
            'categories': video_info.get('categories', []),
            'thumbnail': video_info.get('thumbnail', ''),
            'webpage_url': video_info.get('webpage_url', ''),
            'id': video_info.get('id', ''),
        }
        
        logger.debug(f"提取元数据: {metadata['title']}")
        return metadata
    
    def download_playlist(self, playlist_url: str, max_videos: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        下载播放列表中的所有视频
        
        Args:
            playlist_url: YouTube 播放列表 URL
            max_videos: 最大下载数量限制
            
        Returns:
            下载结果列表
        """
        logger.info(f"开始下载播放列表: {playlist_url}")
        
        # 获取播放列表信息
        playlist_info = self.get_playlist_info(playlist_url)
        video_entries = playlist_info.get('entries', [])
        
        if max_videos:
            video_entries = video_entries[:max_videos]
        
        logger.info(f"播放列表包含 {len(video_entries)} 个视频")
        
        results = []
        for idx, entry in enumerate(video_entries, 1):
            video_url = entry.get('url') or f"https://www.youtube.com/watch?v={entry['id']}"
            logger.info(f"下载进度: {idx}/{len(video_entries)} - {entry.get('title', 'Unknown')}")
            
            try:
                result = self.download_video(video_url)
                results.append(result)
            except Exception as e:
                logger.error(f"下载视频 {video_url} 失败: {e}")
                results.append({
                    'video_path': None,
                    'metadata': {'title': entry.get('title', 'Unknown')},
                    'error': str(e)
                })
        
        logger.success(f"播放列表下载完成: 成功 {sum(1 for r in results if r.get('video_path'))} / 总计 {len(results)}")
        return results
    
    def get_playlist_info(self, playlist_url: str) -> Dict[str, Any]:
        """
        获取播放列表信息
        
        Args:
            playlist_url: 播放列表 URL
            
        Returns:
            播放列表信息
        """
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': True,  # 只提取列表，不提取每个视频的详细信息
        }
        
        if self.proxy:
            ydl_opts['proxy'] = self.proxy
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(playlist_url, download=False)
            return info
        except Exception as e:
            logger.error(f"获取播放列表信息失败: {e}")
            raise
    
    def get_channel_latest_videos(self, channel_url: str, max_videos: int = 10) -> List[Dict[str, Any]]:
        """
        获取频道最新视频列表
        
        Args:
            channel_url: 频道 URL
            max_videos: 最大获取数量
            
        Returns:
            视频信息列表
        """
        logger.info(f"获取频道最新视频: {channel_url}")
        
        ydl_opts = {
            'quiet': True,
            'extract_flat': True,
            'playlistend': max_videos,
        }
        
        if self.proxy:
            ydl_opts['proxy'] = self.proxy
        
        try:
            # 频道 URL 通常需要转换为视频列表 URL
            if '/@' in channel_url or '/c/' in channel_url or '/channel/' in channel_url:
                # 添加 /videos 获取视频列表
                if not channel_url.endswith('/videos'):
                    channel_url = channel_url.rstrip('/') + '/videos'
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(channel_url, download=False)
            
            entries = info.get('entries', [])
            logger.info(f"找到 {len(entries)} 个视频")
            
            videos = []
            for entry in entries[:max_videos]:
                videos.append({
                    'id': entry.get('id'),
                    'title': entry.get('title'),
                    'url': entry.get('url') or f"https://www.youtube.com/watch?v={entry['id']}",
                    'upload_date': entry.get('upload_date'),
                })
            
            return videos
            
        except Exception as e:
            logger.error(f"获取频道视频失败: {e}")
            raise
    
    def cleanup_temp_files(self) -> None:
        """清理临时文件"""
        logger.info("清理临时文件...")
        temp_extensions = ['.part', '.ytdl', '.temp']
        
        for filename in os.listdir(self.output_dir):
            for ext in temp_extensions:
                if filename.endswith(ext):
                    file_path = os.path.join(self.output_dir, filename)
                    try:
                        os.remove(file_path)
                        logger.debug(f"删除临时文件: {filename}")
                    except Exception as e:
                        logger.warning(f"删除临时文件失败 {filename}: {e}")


if __name__ == "__main__":
    # 测试代码
    from utils import get_config
    
    config = get_config()
    downloader = YouTubeDownloader(
        output_dir=config.get('download.output_dir', './downloads'),
        quality=config.get('download.quality', 'best'),
        format=config.get('download.format', 'mp4')
    )
    
    # 测试下载单个视频
    test_url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    result = downloader.download_video(test_url)
    print(f"下载完成: {result['video_path']}")

