"""
Edge TTS 配音模块
使用微软 Edge TTS 生成高质量中文语音
"""

import os
import asyncio
import subprocess
from pathlib import Path
from loguru import logger
import re

try:
    import edge_tts
except ImportError:
    logger.error("edge-tts 未安装")
    logger.info("安装: pip install edge-tts")
    raise


class EdgeTTSDubber:
    """Edge TTS 配音器 - 高质量自然语音"""
    
    # 可用的中文语音
    VOICES = {
        'xiaoxiao': 'zh-CN-XiaoxiaoNeural',  # 晓晓（女）- 通用推荐
        'yunxi': 'zh-CN-YunxiNeural',        # 云希（男）- 教程讲解
        'yunyang': 'zh-CN-YunyangNeural',    # 云扬（男）- 新闻播报
        'xiaoyi': 'zh-CN-XiaoyiNeural',      # 晓伊（女）- 温柔故事
        'yunjian': 'zh-CN-YunjianNeural',    # 云健（男）- 专业严肃
    }
    
    def __init__(self, voice: str = 'xiaoxiao'):
        """
        初始化 Edge TTS 配音器
        
        Args:
            voice: 语音名称（xiaoxiao, yunxi, yunyang, xiaoyi, yunjian）
        """
        self.voice_name = self.VOICES.get(voice, self.VOICES['xiaoxiao'])
        logger.info(f"Edge TTS 配音器初始化 - 语音: {self.voice_name}")
        logger.info("使用微软神经语音，质量自然流畅")
    
    def parse_srt(self, subtitle_path: str) -> list:
        """解析 SRT 字幕文件"""
        with open(subtitle_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 分割字幕条目
        entries = re.split(r'\n\s*\n', content.strip())
        subtitles = []
        
        for entry in entries:
            lines = entry.strip().split('\n')
            if len(lines) >= 3:
                # 提取时间码和文本
                time_line = lines[1]
                text = ' '.join(lines[2:])
                
                # 解析时间
                time_match = re.match(r'(\d{2}:\d{2}:\d{2},\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2},\d{3})', time_line)
                if time_match:
                    start, end = time_match.groups()
                    subtitles.append({
                        'start': start,
                        'end': end,
                        'text': text.strip()
                    })
        
        return subtitles
    
    async def generate_audio_from_subtitle(self, subtitle_path: str, 
                                          output_audio_path: str = None) -> str:
        """
        从字幕生成语音
        
        Args:
            subtitle_path: 字幕文件路径
            output_audio_path: 输出音频路径
            
        Returns:
            生成的音频文件路径
        """
        logger.info("=" * 60)
        logger.info("使用 Edge TTS 生成语音（在线处理）")
        logger.info("=" * 60)
        
        # 解析字幕
        subtitle_file = Path(subtitle_path)
        logger.info(f"\n字幕文件: {subtitle_path}")
        
        subtitles = self.parse_srt(subtitle_path)
        logger.info(f"字幕数量: {len(subtitles)} 条")
        
        # 输出路径
        if not output_audio_path:
            output_audio_path = str(subtitle_file.parent / f"{subtitle_file.stem}_edgetts.mp3")
        
        logger.info(f"\n正在生成语音...")
        logger.info(f"  语音: {self.voice_name}")
        logger.info(f"  输出: {output_audio_path}")
        logger.info(f"  策略: 分段处理（避免超时）")
        
        try:
            # 创建临时目录存储分段音频
            temp_dir = subtitle_file.parent / "temp_audio_chunks"
            temp_dir.mkdir(exist_ok=True)
            
            # 分段处理（每批30条字幕）
            chunk_size = 30
            audio_chunks = []
            total_chunks = (len(subtitles) + chunk_size - 1) // chunk_size
            
            logger.info(f"\n开始分段生成（共{total_chunks}批）...")
            
            for i in range(0, len(subtitles), chunk_size):
                chunk_num = i // chunk_size + 1
                chunk_subtitles = subtitles[i:i + chunk_size]
                chunk_text = ' '.join([sub['text'] for sub in chunk_subtitles])
                
                logger.info(f"  [{chunk_num}/{total_chunks}] 生成{len(chunk_subtitles)}条字幕的语音...")
                
                # 生成临时音频
                temp_audio = temp_dir / f"chunk_{chunk_num:03d}.mp3"
                
                communicate = edge_tts.Communicate(chunk_text, self.voice_name)
                await communicate.save(str(temp_audio))
                
                if os.path.exists(temp_audio):
                    audio_chunks.append(str(temp_audio))
                    logger.info(f"  ✓ 第{chunk_num}批完成")
                else:
                    raise Exception(f"第{chunk_num}批音频生成失败")
            
            # 合并所有音频片段
            logger.info(f"\n合并{len(audio_chunks)}个音频片段...")
            self._merge_audio_files(audio_chunks, output_audio_path)
            
            # 清理临时文件
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)
            logger.info("清理临时文件完成")
            
            # 检查最终文件
            if os.path.exists(output_audio_path):
                size_mb = os.path.getsize(output_audio_path) / (1024 * 1024)
                logger.success(f"✓ 语音生成成功: {output_audio_path}")
                logger.info(f"  音频大小: {size_mb:.2f} MB")
                logger.info(f"  共处理: {len(subtitles)} 条字幕，{total_chunks} 批")
                return output_audio_path
            else:
                raise Exception("音频文件未生成")
                
        except Exception as e:
            logger.error(f"Edge TTS 生成失败: {e}")
            logger.warning("可能的原因:")
            logger.warning("  1. 网络连接问题")
            logger.warning("  2. 微软服务暂时不可用")
            logger.warning("  3. 需要配置代理")
            logger.warning("  4. 文本过长（已使用分段处理）")
            raise
    
    def _merge_audio_files(self, audio_files: list, output_path: str):
        """
        合并多个音频文件
        
        Args:
            audio_files: 音频文件列表
            output_path: 输出文件路径
        """
        import subprocess
        
        # 创建文件列表
        list_file = Path(output_path).parent / "audio_list.txt"
        with open(list_file, 'w', encoding='utf-8') as f:
            for audio_file in audio_files:
                abs_path = os.path.abspath(audio_file).replace('\\', '/')
                f.write(f"file '{abs_path}'\n")
        
        # 使用FFmpeg合并
        output_abs = os.path.abspath(output_path).replace('\\', '/')
        list_abs = os.path.abspath(list_file).replace('\\', '/')
        
        cmd = [
            'ffmpeg',
            '-f', 'concat',
            '-safe', '0',
            '-i', list_abs,
            '-c', 'copy',
            output_abs,
            '-y'
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='ignore')
        
        # 清理列表文件
        list_file.unlink(missing_ok=True)
        
        if result.returncode != 0:
            raise Exception(f"音频合并失败: {result.stderr[:200]}")
    
    def replace_video_audio(self, video_path: str, audio_path: str,
                           output_path: str = None) -> str:
        """
        替换视频音频
        
        Args:
            video_path: 视频文件路径
            audio_path: 音频文件路径
            output_path: 输出视频路径
            
        Returns:
            输出视频路径
        """
        logger.info("\n" + "=" * 60)
        logger.info("替换视频音频...")
        logger.info("=" * 60)
        
        video_file = Path(video_path)
        
        if not output_path:
            output_path = str(video_file.parent / f"{video_file.stem}_edgetts配音.mp4")
        
        logger.info(f"  视频: {video_file.name}")
        logger.info(f"  音频: {Path(audio_path).name}")
        logger.info(f"  输出: {Path(output_path).name}")
        
        # FFmpeg 命令
        cmd = [
            'ffmpeg',
            '-i', video_path,
            '-i', audio_path,
            '-c:v', 'copy',  # 复制视频流
            '-map', '0:v:0',  # 使用第一个输入的视频
            '-map', '1:a:0',  # 使用第二个输入的音频
            '-shortest',  # 以最短的流为准
            output_path,
            '-y'
        ]
        
        logger.info("\n执行 FFmpeg...")
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0:
            if os.path.exists(output_path):
                size_mb = os.path.getsize(output_path) / (1024 * 1024)
                logger.success(f"\n✓ 视频生成成功！")
                logger.success(f"  文件: {output_path}")
                logger.success(f"  大小: {size_mb:.2f} MB")
                return output_path
            else:
                raise Exception("输出文件未生成")
        else:
            logger.error("FFmpeg 执行失败")
            logger.error(result.stderr)
            raise Exception("FFmpeg 执行失败")


async def dub_video_with_edge_tts(video_path: str, subtitle_path: str,
                                  voice: str = 'xiaoxiao',
                                  output_path: str = None) -> str:
    """
    使用 Edge TTS 为视频配音
    
    Args:
        video_path: 视频文件路径
        subtitle_path: 中文字幕文件路径
        voice: 语音名称（xiaoxiao, yunxi, yunyang 等）
        output_path: 输出视频路径
        
    Returns:
        输出视频路径
    """
    logger.info("\n" + "=" * 60)
    logger.info("🎙️  Edge TTS 中文配音")
    logger.info("=" * 60)
    
    # 初始化
    dubber = EdgeTTSDubber(voice)
    
    # 生成音频
    audio_path = await dubber.generate_audio_from_subtitle(subtitle_path)
    
    # 替换音频
    output_video = dubber.replace_video_audio(video_path, audio_path, output_path)
    
    logger.info("\n" + "=" * 60)
    logger.success("✨ 配音完成！")
    logger.info("=" * 60)
    logger.success(f"📹 输出视频: {output_video}")
    logger.info("\n💡 提示:")
    logger.info("  - Edge TTS 语音自然流畅")
    logger.info("  - 如需更换语音，可使用不同的 voice 参数")
    logger.info("  - 可选: xiaoxiao(女), yunxi(男), yunyang(男新闻风)")
    
    return output_video


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 3:
        print("用法: python edge_tts_dubber.py <视频路径> <中文字幕路径> [语音名称]")
        print("\n语音选项:")
        print("  xiaoxiao - 晓晓（女声，通用推荐）")
        print("  yunxi    - 云希（男声，教程讲解）")
        print("  yunyang  - 云扬（男声，新闻播报）")
        print("  xiaoyi   - 晓伊（女声，温柔故事）")
        print("  yunjian  - 云健（男声，专业严肃）")
        print("\n示例:")
        print('  python edge_tts_dubber.py "video.mp4" "subtitle.zh.srt"')
        print('  python edge_tts_dubber.py "video.mp4" "subtitle.zh.srt" yunxi')
        sys.exit(1)
    
    video = sys.argv[1]
    subtitle = sys.argv[2]
    voice = sys.argv[3] if len(sys.argv) > 3 else 'xiaoxiao'
    
    asyncio.run(dub_video_with_edge_tts(video, subtitle, voice))







