"""
视频配音模块
将英文视频配上中文语音
使用 Piper TTS 本地语音合成（完全离线，不需要网络）
"""

import os
import asyncio
from typing import Optional, List, Dict
from pathlib import Path
from loguru import logger


class PiperTTSDubber:
    """Piper TTS 本地配音器"""
    
    def __init__(self, model_name: str = 'zh_CN-huayan-medium'):
        """
        初始化 Piper TTS 配音器
        
        Args:
            model_name: 模型名称
                - zh_CN-huayan-medium: 华研（女声，推荐）
                - zh_CN-huayan-x_low: 华研（低质量，更快）
        """
        self.model_name = model_name
        self.model_path = None
        
        logger.info(f"Piper TTS 配音器初始化 - 模型: {model_name}")
        logger.info("完全本地运行，不需要网络连接")
        
        # 检查是否已安装 piper-tts
        try:
            import piper
            self.piper = piper
        except ImportError:
            logger.error("piper-tts 未安装")
            logger.info("安装: pip install piper-tts")
            raise
    
    def generate_audio_from_subtitle(self, subtitle_path: str,
                                    output_audio_path: Optional[str] = None) -> str:
        """
        从字幕生成语音（使用 Piper TTS）
        
        Args:
            subtitle_path: 字幕文件路径
            output_audio_path: 输出音频路径
            
        Returns:
            生成的音频文件路径
        """
        try:
            from piper.voice import PiperVoice
        except ImportError:
            logger.error("无法导入 PiperVoice")
            logger.info("请确保已安装: pip install piper-tts")
            raise
        
        if output_audio_path is None:
            subtitle_file = Path(subtitle_path)
            output_audio_path = str(subtitle_file.with_name(f"{subtitle_file.stem}_配音.wav"))
        
        logger.info(f"使用 Piper TTS 生成语音（本地处理）")
        logger.info(f"字幕文件: {subtitle_path}")
        
        # 解析字幕
        subtitles = self._parse_srt(subtitle_path)
        
        # 合并所有文本
        full_text = ' '.join([sub['text'] for sub in subtitles])
        
        logger.info(f"字幕数量: {len(subtitles)} 条")
        logger.info(f"文本长度: {len(full_text)} 字符")
        
        # 检查并下载模型
        model_path = self._get_or_download_model()
        
        logger.info("正在生成语音（本地 Piper TTS）...")
        
        # 加载模型
        try:
            voice = PiperVoice.load(model_path)
            logger.success("模型加载成功")
        except Exception as e:
            logger.error(f"加载 Piper 模型失败: {e}")
            logger.info("请检查模型文件是否完整")
            raise
        
        # 生成语音
        import wave
        import io
        
        try:
            # 使用 WAV 文件对象
            logger.info("正在合成语音...")
            
            # 打开 WAV 文件准备写入
            with wave.open(output_audio_path, 'wb') as wav_file:
                # 设置 WAV 文件参数
                wav_file.setnchannels(1)  # 单声道
                wav_file.setsampwidth(2)  # 16-bit
                wav_file.setframerate(22050)  # 采样率
                
                # 生成音频数据并写入
                for audio_bytes in voice.synthesize_stream_raw(full_text):
                    wav_file.writeframes(audio_bytes)
            
            logger.success("✓ 语音合成完成")
            
        except AttributeError:
            # 如果没有 synthesize_stream_raw 方法，使用其他方式
            logger.info("尝试备用方案...")
            
            try:
                # 方案 2：先生成到内存，再保存
                audio_data = []
                sample_rate = 22050
                
                for audio_bytes in voice.synthesize(full_text):
                    audio_data.append(audio_bytes)
                
                # 合并音频数据
                import numpy as np
                audio_array = np.concatenate(audio_data)
                
                # 保存为 WAV
                import scipy.io.wavfile as wavfile
                wavfile.write(output_audio_path, sample_rate, audio_array)
                
                logger.success("✓ 语音合成完成（备用方案）")
                
            except Exception as e2:
                logger.error(f"备用方案失败: {e2}")
                logger.info("尝试使用命令行工具...")
                
                # 方案 3：使用命令行
                self._generate_with_cli(full_text, output_audio_path)
                
        except Exception as e:
            logger.error(f"语音合成失败: {e}")
            raise
        
        if os.path.exists(output_audio_path):
            file_size = os.path.getsize(output_audio_path)
            logger.success(f"语音生成成功: {output_audio_path}")
            logger.info(f"音频文件大小: {file_size / 1024 / 1024:.2f} MB")
            return output_audio_path
        else:
            raise Exception("Piper TTS 生成失败")
    
    def _generate_with_cli(self, text: str, output_path: str) -> None:
        """使用命令行工具生成语音（备用方案）"""
        logger.info("使用 piper 命令行工具...")
        
        # 检查模型文件是否存在
        model_path = Path(f"./models/{self.model_name}.onnx")
        if not model_path.exists():
            raise Exception(f"模型文件不存在: {model_path}")
        
        # 创建临时文本文件
        temp_text_file = "temp_text.txt"
        try:
            with open(temp_text_file, 'w', encoding='utf-8') as f:
                f.write(text)
            
            # 使用 piper 命令行
            cmd = f'piper --model "{model_path}" --output_file "{output_path}" < "{temp_text_file}"'
            
            logger.info(f"执行命令: {cmd}")
            result = os.system(cmd)
            
            if result == 0 and os.path.exists(output_path) and os.path.getsize(output_path) > 0:
                logger.success("✓ 命令行生成成功")
            else:
                raise Exception("命令行生成失败或文件无效")
        finally:
            if os.path.exists(temp_text_file):
                os.remove(temp_text_file)
    
    def _get_or_download_model(self) -> str:
        """获取或下载 Piper 模型"""
        models_dir = Path("./models")
        models_dir.mkdir(exist_ok=True)
        
        model_file = models_dir / f"{self.model_name}.onnx"
        config_file = models_dir / f"{self.model_name}.onnx.json"
        
        if model_file.exists() and config_file.exists():
            logger.info(f"✓ 找到本地模型: {model_file.name}")
            return str(model_file)
        
        # 尝试自动下载
        logger.warning(f"模型文件不存在，开始下载...")
        logger.info(f"模型: {self.model_name}")
        
        # Piper 模型下载地址（从 Hugging Face）
        # 使用正确的文件路径
        model_url = f"https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/zh/zh_CN/huayan/medium/{self.model_name}.onnx"
        config_url = f"https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/zh/zh_CN/huayan/medium/{self.model_name}.onnx.json"
        
        try:
            import requests
            from tqdm import tqdm
            
            logger.info(f"下载模型文件... (约 63MB)")
            logger.info(f"URL: {model_url}")
            
            response = requests.get(model_url, stream=True)
            response.raise_for_status()
            
            total_size = int(response.headers.get('content-length', 0))
            
            with open(model_file, 'wb') as f:
                with tqdm(total=total_size, unit='B', unit_scale=True, desc='下载模型') as pbar:
                    for chunk in response.iter_content(chunk_size=8192):
                        f.write(chunk)
                        pbar.update(len(chunk))
            
            logger.info(f"下载配置文件...")
            response = requests.get(config_url)
            response.raise_for_status()
            
            with open(config_file, 'w', encoding='utf-8') as f:
                f.write(response.text)
            
            logger.success(f"✓ 模型下载成功!")
            logger.info(f"   模型文件: {model_file}")
            logger.info(f"   配置文件: {config_file}")
            return str(model_file)
            
        except Exception as e:
            logger.error(f"自动下载失败: {e}")
            logger.info("\n手动下载步骤:")
            logger.info(f"1. 访问: https://github.com/rhasspy/piper/releases/tag/v1.2.0")
            logger.info(f"2. 下载: {self.model_name}.onnx (约63MB)")
            logger.info(f"3. 下载: {self.model_name}.onnx.json")
            logger.info(f"4. 放到目录: {models_dir.absolute()}")
            raise
    
    def _parse_srt(self, srt_path: str) -> List[Dict]:
        """解析 SRT 字幕文件"""
        import re
        
        subtitles = []
        with open(srt_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        blocks = re.split(r'\n\n+', content.strip())
        
        for block in blocks:
            lines = block.strip().split('\n')
            if len(lines) >= 3:
                index = lines[0].strip()
                time_line = lines[1].strip()
                text = '\n'.join(lines[2:])
                
                time_match = re.match(r'(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})', time_line)
                if time_match:
                    subtitles.append({
                        'index': index,
                        'start': time_match.group(1),
                        'end': time_match.group(2),
                        'text': text
                    })
        
        return subtitles
    
    def replace_video_audio(self, video_path: str, audio_path: str,
                           output_path: Optional[str] = None) -> str:
        """替换视频音频"""
        if output_path is None:
            video_file = Path(video_path)
            output_path = str(video_file.parent / f"{video_file.stem}_中文配音.mp4")
        
        logger.info("替换视频音频...")
        logger.info(f"  视频: {os.path.basename(video_path)}")
        logger.info(f"  音频: {os.path.basename(audio_path)}")
        
        cmd = f'ffmpeg -i "{video_path}" -i "{audio_path}" -c:v copy -map 0:v:0 -map 1:a:0 -shortest "{output_path}" -y'
        
        result = os.system(cmd)
        
        if result == 0 and os.path.exists(output_path):
            file_size = os.path.getsize(output_path)
            logger.success(f"✓ 音频替换成功!")
            logger.info(f"   输出: {os.path.basename(output_path)}")
            logger.info(f"   大小: {file_size / 1024 / 1024:.2f} MB")
            return output_path
        else:
            logger.error("音频替换失败")
            raise Exception("ffmpeg 执行失败")


async def dub_video_with_chinese_voice(video_path: str, zh_subtitle_path: str,
                                       model_name: str = 'zh_CN-huayan-medium') -> str:
    """
    使用 Piper TTS 为视频配上中文语音（本地处理）
    
    Args:
        video_path: 视频文件路径
        zh_subtitle_path: 中文字幕文件路径
        model_name: Piper 模型名称
        
    Returns:
        配音后的视频路径
    """
    logger.info("=" * 60)
    logger.info("🎙️ 视频配音流程（Piper TTS 本地处理）")
    logger.info("完全离线，不需要网络连接")
    logger.info("=" * 60)
    
    dubber = PiperTTSDubber(model_name=model_name)
    
    # Step 1: 生成中文语音
    logger.info("\n【Step 1/2】生成中文语音...")
    logger.info("-" * 60)
    
    video_file = Path(video_path)
    audio_path = str(video_file.parent / f"{video_file.stem}_中文语音.wav")
    
    dubber.generate_audio_from_subtitle(zh_subtitle_path, audio_path)
    
    # Step 2: 替换视频音频
    logger.info("\n【Step 2/2】替换视频音频...")
    logger.info("-" * 60)
    
    output_video = dubber.replace_video_audio(video_path, audio_path)
    
    logger.success("\n" + "=" * 60)
    logger.success("🎉 配音完成！")
    logger.success("=" * 60)
    logger.success(f"原视频: {video_path}")
    logger.success(f"配音视频: {output_video}")
    logger.success(f"中文语音: {audio_path}")
    logger.success("=" * 60)
    
    return output_video


def dub_video_simple(video_path: str, zh_subtitle_path: str) -> str:
    """
    简化版配音函数（同步版本）
    
    Args:
        video_path: 视频路径
        zh_subtitle_path: 中文字幕路径
        
    Returns:
        配音后的视频路径
    """
    return asyncio.run(dub_video_with_chinese_voice(video_path, zh_subtitle_path))


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 3:
        print("=" * 60)
        print("Piper TTS 本地配音工具")
        print("=" * 60)
        print("\n用法: python voice_dubbing.py <video_path> <zh_subtitle_path>")
        print("\n说明:")
        print("  使用 Piper TTS 本地语音合成")
        print("  完全离线运行，不需要网络连接")
        print("  首次使用会自动下载中文模型（约 63MB）")
        print("\n示例:")
        print('  python voice_dubbing.py "video.mp4" "video.zh.srt"')
        print("\n模型:")
        print("  - zh_CN-huayan-medium (默认，推荐)")
        print("=" * 60)
        sys.exit(1)
    
    video_path = sys.argv[1]
    zh_subtitle = sys.argv[2]
    
    try:
        output_video = dub_video_simple(video_path, zh_subtitle)
        print(f"\n✅ 成功！配音视频: {output_video}")
        print("\n现在可以上传到 Bilibili:")
        print(f'  python main.py single "YouTube_URL"')
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ 失败: {e}")
        print("\n如果是首次使用，请确保:")
        print("  1. 已安装 piper-tts: pip install piper-tts")
        print("  2. 网络可以访问 GitHub (下载模型)")
        print("  3. 有足够磁盘空间 (约 70MB)")
        import traceback
        traceback.print_exc()
        sys.exit(1)

