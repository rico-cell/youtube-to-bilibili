"""
本地翻译模块
使用 Argos Translate 进行完全离线的字幕翻译
"""

from typing import List, Dict
from pathlib import Path
from loguru import logger
import re


class ArgosTranslator:
    """Argos 本地翻译器"""
    
    def __init__(self):
        """初始化 Argos 翻译器"""
        try:
            import argostranslate.package
            import argostranslate.translate
            
            self.argos_package = argostranslate.package
            self.argos_translate = argostranslate.translate
            
            logger.info("Argos 本地翻译器初始化完成")
            logger.info("完全离线运行，不需要网络连接")
            
        except ImportError:
            logger.error("argostranslate 未安装")
            logger.info("安装: pip install argostranslate")
            raise
    
    def ensure_translation_package(self, from_code: str = "en", to_code: str = "zh") -> None:
        """
        确保翻译包已安装
        
        Args:
            from_code: 源语言代码
            to_code: 目标语言代码
        """
        logger.info(f"检查翻译包: {from_code} → {to_code}")
        
        # 检查是否已安装
        installed_languages = self.argos_translate.get_installed_languages()
        
        # 检查是否有对应的翻译包
        has_package = False
        for lang in installed_languages:
            if lang.code == from_code:
                translations = lang.translations_from
                for trans in translations:
                    # 修复：兼容新版本 argostranslate API
                    # CachedTranslation 对象可能使用 to_lang 而不是 to_code
                    try:
                        target_code = trans.to_code if hasattr(trans, 'to_code') else trans.to_lang.code
                    except AttributeError:
                        # 如果都没有，尝试直接访问 to_lang
                        target_code = getattr(trans, 'to_lang', None)
                        if target_code and hasattr(target_code, 'code'):
                            target_code = target_code.code
                        else:
                            continue
                    
                    if target_code == to_code:
                        has_package = True
                        logger.info(f"✓ 翻译包已安装: {from_code} → {to_code}")
                        break
        
        if not has_package:
            logger.warning(f"翻译包未安装，开始下载...")
            self._download_package(from_code, to_code)
    
    def _download_package(self, from_code: str, to_code: str) -> None:
        """下载翻译包"""
        logger.info("更新翻译包索引...")
        
        try:
            self.argos_package.update_package_index()
            available_packages = self.argos_package.get_available_packages()
            
            logger.info(f"查找 {from_code} → {to_code} 翻译包...")
            
            # 查找对应的翻译包
            package_to_install = None
            for pkg in available_packages:
                if pkg.from_code == from_code and pkg.to_code == to_code:
                    package_to_install = pkg
                    break
            
            if not package_to_install:
                raise Exception(f"未找到 {from_code} → {to_code} 翻译包")
            
            logger.info(f"下载翻译包: {package_to_install.package_version}")
            logger.info("首次使用需要下载，请稍候...（约 200MB）")
            
            # 下载并安装
            download_path = package_to_install.download()
            self.argos_package.install_from_path(download_path)
            
            logger.success(f"✓ 翻译包安装成功!")
            
        except Exception as e:
            logger.error(f"下载翻译包失败: {e}")
            logger.info("\n请检查:")
            logger.info("  1. 网络连接（首次下载需要）")
            logger.info("  2. 磁盘空间（约 200MB）")
            raise
    
    def translate_text(self, text: str, from_lang: str = "en", to_lang: str = "zh") -> str:
        """
        翻译文本
        
        Args:
            text: 原文
            from_lang: 源语言
            to_lang: 目标语言
            
        Returns:
            译文
        """
        try:
            translated = self.argos_translate.translate(text, from_lang, to_lang)
            return translated
        except Exception as e:
            logger.warning(f"翻译失败: {e}，返回原文")
            return text
    
    def translate_subtitle_file(self, subtitle_path: str, output_path: str = None,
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
        if output_path is None:
            subtitle_file = Path(subtitle_path)
            output_path = str(subtitle_file.with_stem(f"{subtitle_file.stem}.{target_lang}"))
        
        logger.info(f"翻译字幕: {source_lang} → {target_lang} (本地处理)")
        logger.info(f"输入: {subtitle_path}")
        
        # 确保翻译包已安装
        self.ensure_translation_package(source_lang, target_lang)
        
        # 读取字幕
        subtitles = self._parse_srt(subtitle_path)
        
        logger.info(f"字幕数量: {len(subtitles)} 条")
        logger.info("开始翻译（本地 Argos Translate）...")
        
        # 翻译每一条字幕
        translated_subtitles = []
        total = len(subtitles)
        
        for idx, sub in enumerate(subtitles, 1):
            if idx % 20 == 0:
                logger.info(f"翻译进度: {idx}/{total}")
            
            try:
                translated_text = self.translate_text(sub['text'], source_lang, target_lang)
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
        
        logger.success(f"✓ 字幕翻译完成: {output_path}")
        logger.info(f"  成功翻译: {len(translated_subtitles)} 条")
        
        return output_path
    
    def _parse_srt(self, srt_path: str) -> List[Dict]:
        """解析 SRT 字幕文件"""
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
    
    def _save_srt(self, subtitles: List[Dict], output_path: str) -> None:
        """保存为 SRT 格式"""
        with open(output_path, 'w', encoding='utf-8') as f:
            for sub in subtitles:
                f.write(f"{sub['index']}\n")
                f.write(f"{sub['start']} --> {sub['end']}\n")
                f.write(f"{sub['text']}\n\n")


if __name__ == "__main__":
    import sys
    
    print("=" * 60)
    print("Argos Translate 本地翻译测试")
    print("=" * 60)
    
    if len(sys.argv) > 1:
        subtitle_file = sys.argv[1]
        
        translator = ArgosTranslator()
        
        try:
            output_file = translator.translate_subtitle_file(
                subtitle_file,
                source_lang='en',
                target_lang='zh'
            )
            print(f"\n✅ 成功！译文: {output_file}")
        except Exception as e:
            print(f"\n❌ 失败: {e}")
            import traceback
            traceback.print_exc()
    else:
        # 简单测试
        try:
            translator = ArgosTranslator()
            
            # 确保翻译包已安装
            translator.ensure_translation_package("en", "zh")
            
            # 测试翻译
            test_texts = [
                "Hello World",
                "This is a test",
                "Cursor 2.0 brings a completely new approach to coding with AI.",
            ]
            
            print("\n测试翻译:")
            for text in test_texts:
                result = translator.translate_text(text, "en", "zh")
                print(f"  英文: {text}")
                print(f"  中文: {result}\n")
            
            print("✅ Argos Translate 工作正常!")
            print("\n用法:")
            print("  python local_translator.py <subtitle.en.srt>")
            
        except Exception as e:
            print(f"\n❌ 测试失败: {e}")
            print("\n请确保:")
            print("  1. 已安装: pip install argostranslate")
            print("  2. 首次使用需要网络下载翻译包（约200MB）")

