"""
字幕翻译模块
支持字幕生成、翻译和嵌入
集成 OpenAI Whisper 和多种翻译服务
"""

import os
import re
from typing import Optional, Dict, List
from pathlib import Path
from loguru import logger


class SubtitleTranslator:
    """字幕翻译器"""
    
    def __init__(self, translator_type: str = 'google', api_key: Optional[str] = None):
        """
        初始化字幕翻译器
        
        Args:
            translator_type: 翻译器类型 (google, baidu, openai, deepl, local)
            api_key: API 密钥（某些翻译器需要）
        """
        self.translator_type = translator_type
        self.api_key = api_key
        
        logger.info(f"字幕翻译器初始化完成 - 类型: {translator_type}")
    
    def generate_subtitle_with_whisper(self, video_path: str, output_path: Optional[str] = None,
                                      language: str = 'zh', model: str = 'base', device: Optional[str] = None) -> str:
        """
        使用 OpenAI Whisper 生成字幕（支持GPU加速）
        
        Args:
            video_path: 视频文件路径
            output_path: 输出字幕路径
            language: 目标语言 (zh, en, ja, ko, etc.)
            model: Whisper 模型大小 (tiny, base, small, medium, large)
            device: 计算设备 ('cuda', 'cpu', None=自动检测)
            
        Returns:
            生成的字幕文件路径
        """
        try:
            import whisper
            import torch
        except ImportError:
            logger.error("Whisper 未安装，请运行: pip install openai-whisper torch")
            raise
        
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"视频文件不存在: {video_path}")
        
        if output_path is None:
            video_file = Path(video_path)
            output_path = str(video_file.with_suffix('.srt'))
        
        # 自动检测设备
        if device is None:
            device = "cuda" if torch.cuda.is_available() else "cpu"
        
        logger.info(f"使用 Whisper 生成字幕 - 模型: {model}, 语言: {language}, 设备: {device.upper()}")
        logger.info(f"正在加载模型到 {device.upper()}...")
        
        import time
        start_time = time.time()
        
        # 加载 Whisper 模型到指定设备
        whisper_model = whisper.load_model(model, device=device)
        
        load_time = time.time() - start_time
        logger.info(f"模型加载完成 (耗时: {load_time:.2f}秒)")
        logger.info(f"正在识别语音...")
        
        transcribe_start = time.time()
        
        # 转录音频
        result = whisper_model.transcribe(
            video_path,
            language=language,
            task='transcribe',  # 'transcribe' 或 'translate'
            verbose=False
        )
        
        transcribe_time = time.time() - transcribe_start
        
        # 保存为 SRT 格式
        self._save_srt(result['segments'], output_path)
        
        logger.success(f"字幕生成成功: {output_path}")
        logger.info(f"识别耗时: {transcribe_time:.2f}秒 ({len(result['segments'])} 条字幕)")
        if device == "cuda":
            logger.info(f"⚡ GPU加速生效，速度提升约3-5倍")
        
        return output_path
    
    def translate_subtitle_file(self, subtitle_path: str, output_path: Optional[str] = None,
                               source_lang: str = 'en', target_lang: str = 'zh') -> str:
        """
        翻译字幕文件
        
        Args:
            subtitle_path: 输入字幕文件路径
            output_path: 输出字幕文件路径
            source_lang: 源语言代码
            target_lang: 目标语言代码
            
        Returns:
            翻译后的字幕文件路径
        """
        if not os.path.exists(subtitle_path):
            raise FileNotFoundError(f"字幕文件不存在: {subtitle_path}")
        
        if output_path is None:
            subtitle_file = Path(subtitle_path)
            output_path = str(subtitle_file.with_stem(f"{subtitle_file.stem}.{target_lang}"))
        
        logger.info(f"翻译字幕: {source_lang} → {target_lang}")
        
        # 读取字幕
        subtitles = self._parse_srt(subtitle_path)
        
        # 翻译每一条字幕
        translated_subtitles = []
        total = len(subtitles)
        
        for idx, sub in enumerate(subtitles, 1):
            if idx % 10 == 0:
                logger.info(f"翻译进度: {idx}/{total}")
            
            try:
                translated_text = self._translate_text(sub['text'], source_lang, target_lang)
                translated_subtitles.append({
                    'index': sub['index'],
                    'start': sub['start'],
                    'end': sub['end'],
                    'text': translated_text
                })
            except Exception as e:
                logger.warning(f"翻译字幕 {idx} 失败: {e}, 保留原文")
                translated_subtitles.append(sub)
        
        # 保存翻译后的字幕
        self._save_srt(translated_subtitles, output_path)
        
        logger.success(f"字幕翻译完成: {output_path}")
        return output_path
    
    def _translate_text(self, text: str, source_lang: str, target_lang: str) -> str:
        """
        翻译文本
        
        Args:
            text: 原文
            source_lang: 源语言
            target_lang: 目标语言
            
        Returns:
            翻译后的文本
        """
        if self.translator_type == 'google':
            return self._translate_google(text, source_lang, target_lang)
        elif self.translator_type == 'baidu':
            return self._translate_baidu(text, source_lang, target_lang)
        elif self.translator_type == 'openai':
            return self._translate_openai(text, source_lang, target_lang)
        elif self.translator_type == 'deepl':
            return self._translate_deepl(text, source_lang, target_lang)
        else:
            logger.warning(f"未知的翻译器类型: {self.translator_type}, 返回原文")
            return text
    
    def _translate_google(self, text: str, source: str, target: str) -> str:
        """使用 Google 翻译（免费，使用 deep-translator 库）"""
        try:
            from deep_translator import GoogleTranslator
            translator = GoogleTranslator(source=source, target=target)
            return translator.translate(text)
        except ImportError:
            logger.error("deep-translator 未安装，请运行: pip install deep-translator")
            return text
        except Exception as e:
            logger.warning(f"Google 翻译失败: {e}")
            return text
    
    def _translate_baidu(self, text: str, source: str, target: str) -> str:
        """使用百度翻译（需要 API 密钥）"""
        try:
            from deep_translator import BaiduTranslator
            if not self.api_key:
                logger.error("百度翻译需要 API 密钥")
                return text
            
            # API key 格式: "appid,secret_key"
            appid, secret_key = self.api_key.split(',')
            translator = BaiduTranslator(appid=appid, appkey=secret_key, source=source, target=target)
            return translator.translate(text)
        except Exception as e:
            logger.warning(f"百度翻译失败: {e}")
            return text
    
    def _translate_openai(self, text: str, source: str, target: str) -> str:
        """使用 OpenAI API 翻译"""
        try:
            import openai
            if not self.api_key:
                logger.error("OpenAI 翻译需要 API 密钥")
                return text
            
            openai.api_key = self.api_key
            
            response = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": f"You are a translator. Translate from {source} to {target}."},
                    {"role": "user", "content": text}
                ],
                temperature=0.3
            )
            
            return response.choices[0].message.content
        except Exception as e:
            logger.warning(f"OpenAI 翻译失败: {e}")
            return text
    
    def _translate_deepl(self, text: str, source: str, target: str) -> str:
        """使用 DeepL 翻译（需要 API 密钥）"""
        try:
            from deep_translator import DeeplTranslator
            if not self.api_key:
                logger.error("DeepL 翻译需要 API 密钥")
                return text
            
            translator = DeeplTranslator(api_key=self.api_key, source=source, target=target)
            return translator.translate(text)
        except Exception as e:
            logger.warning(f"DeepL 翻译失败: {e}")
            return text
    
    def _parse_srt(self, srt_path: str) -> List[Dict]:
        """
        解析 SRT 字幕文件
        
        Args:
            srt_path: SRT 文件路径
            
        Returns:
            字幕列表
        """
        subtitles = []
        
        with open(srt_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 分割字幕块
        blocks = re.split(r'\n\n+', content.strip())
        
        for block in blocks:
            lines = block.strip().split('\n')
            if len(lines) >= 3:
                index = lines[0].strip()
                time_line = lines[1].strip()
                text = '\n'.join(lines[2:])
                
                # 解析时间
                time_match = re.match(r'(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})', time_line)
                if time_match:
                    subtitles.append({
                        'index': index,
                        'start': time_match.group(1),
                        'end': time_match.group(2),
                        'text': text
                    })
        
        return subtitles
    
    def _save_srt(self, segments: List[Dict], output_path: str) -> None:
        """
        保存为 SRT 格式
        
        Args:
            segments: 字幕段落列表
            output_path: 输出文件路径
        """
        with open(output_path, 'w', encoding='utf-8') as f:
            for idx, seg in enumerate(segments, 1):
                # 如果是 Whisper 格式
                if 'start' in seg and isinstance(seg['start'], (int, float)):
                    start_time = self._format_timestamp(seg['start'])
                    end_time = self._format_timestamp(seg['end'])
                    text = seg['text'].strip()
                else:
                    # 如果已经是 SRT 格式
                    start_time = seg.get('start', '00:00:00,000')
                    end_time = seg.get('end', '00:00:00,000')
                    text = seg.get('text', '').strip()
                
                f.write(f"{idx}\n")
                f.write(f"{start_time} --> {end_time}\n")
                f.write(f"{text}\n\n")
    
    def _format_timestamp(self, seconds: float) -> str:
        """
        将秒数转换为 SRT 时间格式
        
        Args:
            seconds: 秒数
            
        Returns:
            SRT 时间格式字符串 (HH:MM:SS,mmm)
        """
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"
    
    def embed_subtitle_to_video(self, video_path: str, subtitle_path: str, 
                               output_path: Optional[str] = None) -> str:
        """
        将字幕嵌入到视频中
        
        Args:
            video_path: 视频文件路径
            subtitle_path: 字幕文件路径
            output_path: 输出视频路径
            
        Returns:
            输出视频路径
        """
        if output_path is None:
            video_file = Path(video_path)
            output_path = str(video_file.with_stem(f"{video_file.stem}_with_subtitle"))
        
        logger.info(f"嵌入字幕到视频...")
        logger.info(f"  输入视频: {video_path}")
        logger.info(f"  字幕文件: {subtitle_path}")
        logger.info(f"  输出视频: {output_path}")
        
        # 转换路径格式以兼容 ffmpeg
        # Windows 路径需要转义反斜杠或转换为正斜杠
        import platform
        import subprocess
        
        # 将所有路径转换为绝对路径并使用正斜杠（兼容 Windows 和 Linux）
        video_path_abs = os.path.abspath(video_path).replace('\\', '/')
        subtitle_path_abs = os.path.abspath(subtitle_path).replace('\\', '/')
        output_path_abs = os.path.abspath(output_path).replace('\\', '/')
        
        # Windows 上 subtitles filter 需要转义冒号和反斜杠
        if platform.system() == 'Windows':
            # 转义特殊字符
            subtitle_path_escaped = subtitle_path_abs.replace(':', '\\\\:')
        else:
            subtitle_path_escaped = subtitle_path_abs
        
        cmd = [
            'ffmpeg',
            '-i', video_path_abs,
            '-vf', f"subtitles={subtitle_path_escaped}",
            '-c:a', 'copy',
            output_path_abs,
            '-y'
        ]
        
        logger.info(f"执行 ffmpeg 命令...")
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='ignore')
            
            if result.returncode == 0:
                if os.path.exists(output_path):
                    file_size = os.path.getsize(output_path) / (1024 * 1024)  # MB
                    logger.success(f"✓ 字幕嵌入成功: {output_path} ({file_size:.2f} MB)")
                    return output_path
                else:
                    logger.error("ffmpeg 执行成功但输出文件不存在")
                    logger.error(f"stdout: {result.stdout}")
                    logger.error(f"stderr: {result.stderr}")
                    raise Exception("输出文件不存在")
            else:
                logger.error(f"ffmpeg 执行失败 (返回码: {result.returncode})")
                logger.error(f"错误信息: {result.stderr}")
                raise Exception(f"ffmpeg 执行失败: {result.stderr[:200]}")
                
        except FileNotFoundError:
            logger.error("ffmpeg 未安装或不在 PATH 中")
            logger.info("请安装 ffmpeg: https://ffmpeg.org/download.html")
            raise Exception("ffmpeg 未找到")


class WhisperSubtitleGenerator:
    """使用 Whisper 生成字幕（支持GPU加速）"""
    
    def __init__(self, model_size: str = 'base', device: Optional[str] = None):
        """
        初始化 Whisper 字幕生成器
        
        Args:
            model_size: 模型大小 (tiny, base, small, medium, large)
                - tiny: 最快，准确率较低
                - base: 平衡（推荐）
                - small: 较准确
                - medium: 很准确，较慢
                - large: 最准确，最慢
            device: 计算设备 ('cuda', 'cpu', None=自动检测)
        """
        self.model_size = model_size
        self.model = None
        self.device = self._detect_device(device)
        
        logger.info(f"Whisper 字幕生成器初始化 - 模型: {model_size}, 设备: {self.device}")
    
    def _detect_device(self, device: Optional[str] = None) -> str:
        """
        检测并选择计算设备
        
        Args:
            device: 指定设备或None自动检测
            
        Returns:
            选择的设备 ('cuda' 或 'cpu')
        """
        if device is not None:
            return device
        
        # 尝试导入torch检测CUDA
        try:
            import torch
            if torch.cuda.is_available():
                gpu_name = torch.cuda.get_device_name(0)
                logger.success(f"✓ 检测到GPU: {gpu_name}")
                logger.info(f"  CUDA版本: {torch.version.cuda}")
                logger.info(f"  GPU显存: {torch.cuda.get_device_properties(0).total_memory / 1024**3:.1f} GB")
                return "cuda"
            else:
                logger.warning("CUDA不可用，使用CPU模式")
                return "cpu"
        except ImportError:
            logger.warning("torch未安装，使用CPU模式")
            logger.info("安装GPU支持: pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu118")
            return "cpu"
    
    def generate(self, video_path: str, output_path: Optional[str] = None,
                language: Optional[str] = None, task: str = 'transcribe') -> str:
        """
        生成字幕
        
        Args:
            video_path: 视频文件路径
            output_path: 输出字幕路径
            language: 语言代码 (zh, en, ja, ko 等)，None 表示自动检测
            task: 'transcribe' (转录) 或 'translate' (翻译成英文)
            
        Returns:
            字幕文件路径
        """
        try:
            import whisper
        except ImportError:
            logger.error("Whisper 未安装")
            logger.info("安装方法:")
            logger.info("  pip install openai-whisper")
            logger.info("  或访问: https://github.com/openai/whisper")
            raise
        
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"视频文件不存在: {video_path}")
        
        if output_path is None:
            video_file = Path(video_path)
            lang_suffix = f".{language}" if language else ""
            output_path = str(video_file.parent / f"{video_file.stem}{lang_suffix}.srt")
        
        logger.info(f"=" * 60)
        logger.info(f"使用 Whisper 生成字幕")
        logger.info(f"视频: {os.path.basename(video_path)}")
        logger.info(f"模型: {self.model_size}")
        logger.info(f"任务: {task}")
        logger.info(f"=" * 60)
        
        # 加载模型（如果还未加载）
        if self.model is None:
            logger.info(f"正在加载 Whisper 模型到 {self.device.upper()} （首次使用会下载模型，请稍候）...")
            import time
            start_time = time.time()
            self.model = whisper.load_model(self.model_size, device=self.device)
            load_time = time.time() - start_time
            logger.success(f"模型加载完成 (耗时: {load_time:.2f}秒)")
        
        # 转录参数
        transcribe_options = {
            'task': task,
            'verbose': False,
        }
        
        if language:
            transcribe_options['language'] = language
        
        logger.info("正在识别语音...")
        
        # 执行转录
        result = self.model.transcribe(video_path, **transcribe_options)
        
        # 保存为 SRT 格式
        self._save_as_srt(result['segments'], output_path)
        
        detected_lang = result.get('language', 'unknown')
        logger.success(f"字幕生成成功!")
        logger.info(f"  检测语言: {detected_lang}")
        logger.info(f"  字幕数量: {len(result['segments'])} 条")
        logger.info(f"  保存位置: {output_path}")
        
        return output_path
    
    def _save_as_srt(self, segments: List[Dict], output_path: str) -> None:
        """保存为 SRT 格式"""
        with open(output_path, 'w', encoding='utf-8') as f:
            for idx, segment in enumerate(segments, 1):
                start = self._format_timestamp(segment['start'])
                end = self._format_timestamp(segment['end'])
                text = segment['text'].strip()
                
                f.write(f"{idx}\n")
                f.write(f"{start} --> {end}\n")
                f.write(f"{text}\n\n")
    
    def _format_timestamp(self, seconds: float) -> str:
        """格式化时间戳为 SRT 格式"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def quick_translate_subtitle(video_path: str, translator: str = 'google') -> str:
    """
    快速生成并翻译字幕
    
    Args:
        video_path: 视频文件路径
        translator: 翻译器类型
        
    Returns:
        中文字幕文件路径
    """
    video_file = Path(video_path)
    video_dir = video_file.parent
    
    logger.info("=" * 60)
    logger.info("快速字幕生成和翻译流程")
    logger.info("=" * 60)
    
    # Step 1: 使用 Whisper 生成英文字幕
    logger.info("Step 1/2: 生成字幕...")
    generator = WhisperSubtitleGenerator(model_size='base')
    
    en_subtitle = str(video_dir / f"{video_file.stem}.en.srt")
    generator.generate(str(video_path), en_subtitle, language='en', task='transcribe')
    
    # Step 2: 翻译成中文
    logger.info("Step 2/2: 翻译字幕...")
    translator_obj = SubtitleTranslator(translator_type=translator)
    
    zh_subtitle = str(video_dir / f"{video_file.stem}.zh.srt")
    translator_obj.translate_subtitle_file(en_subtitle, zh_subtitle, source_lang='en', target_lang='zh')
    
    logger.success("=" * 60)
    logger.success("字幕生成和翻译完成！")
    logger.success(f"英文字幕: {en_subtitle}")
    logger.success(f"中文字幕: {zh_subtitle}")
    logger.success("=" * 60)
    
    return zh_subtitle


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        video_path = sys.argv[1]
        translator = sys.argv[2] if len(sys.argv) > 2 else 'google'
        
        try:
            zh_subtitle = quick_translate_subtitle(video_path, translator)
            print(f"\n✅ 成功！中文字幕: {zh_subtitle}")
            
            # 询问是否嵌入字幕
            print("\n是否将字幕硬编码到视频中? (y/n): ", end='')
            response = input().strip().lower()
            
            if response == 'y':
                st = SubtitleTranslator()
                output_video = st.embed_subtitle_to_video(video_path, zh_subtitle)
                print(f"\n✅ 字幕已嵌入: {output_video}")
            
        except Exception as e:
            print(f"\n❌ 失败: {e}")
            import traceback
            traceback.print_exc()
    else:
        print("用法: python subtitle_translator.py <video_path> [translator]")
        print("\n翻译器选项:")
        print("  google  - Google 翻译（免费，默认）")
        print("  baidu   - 百度翻译（需要 API）")
        print("  openai  - OpenAI GPT（需要 API）")
        print("  deepl   - DeepL（需要 API）")
        print("\n示例:")
        print('  python subtitle_translator.py "video.mp4"')
        print('  python subtitle_translator.py "video.mp4" google')

