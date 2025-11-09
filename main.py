#!/usr/bin/env python3
"""
YouTube to Bilibili 视频同步工具 - 主程序
提供命令行接口用于单个视频、批量处理和定时同步
"""

import sys
import argparse
import os
from typing import Optional
from loguru import logger

from utils import get_config, load_url_list, ensure_dir
from downloader import YouTubeDownloader
from uploader import BilibiliUploader, BatchUploader
from metadata_processor import MetadataProcessor
from scheduler import VideoSyncScheduler
from deduplication import get_dedup_checker
from pathlib import Path


class VideoSyncCLI:
    """命令行接口"""
    
    def __init__(self):
        """初始化 CLI"""
        self.config = get_config()
        logger.info("YouTube to Bilibili 视频同步工具")
        logger.info("=" * 60)
    
    def cmd_single(self, args) -> int:
        """
        处理单个视频
        
        Args:
            args: 命令行参数
            
        Returns:
            退出码
        """
        youtube_url = args.url
        logger.info(f"单个视频模式: {youtube_url}")
        
        try:
            # 初始化模块
            # 获取代理设置
            proxy = None
            if self.config.get('proxy.enabled'):
                proxy = self.config.get('proxy.http') or self.config.get('proxy.https')
                if proxy:
                    logger.info(f"YouTube 下载使用代理: {proxy}")
            
            downloader = YouTubeDownloader(
                output_dir=self.config.get('download.output_dir', './downloads'),
                quality=self.config.get('download.quality', 'best'),
                format=self.config.get('download.format', 'mp4'),
                proxy=proxy
            )
            
            uploader = BilibiliUploader(self.config.get_bilibili_credentials())
            metadata_processor = MetadataProcessor(self.config.config)
            
            # 验证凭证
            if not uploader.verify_credentials():
                logger.error("Bilibili 凭证无效，请检查配置文件")
                return 1
            
            # 检查去重（除非使用--force参数）
            if not getattr(args, 'force', False):
                # 首先获取视频信息用于去重检查
                logger.info("正在获取视频信息...")
                video_info = downloader.get_video_info(youtube_url)
                youtube_id = video_info.get('id', '')
                
                # 去重检查
                dedup_checker = get_dedup_checker()
                is_duplicate, reason = dedup_checker.check_duplicate(youtube_id, youtube_url, video_info)
                
                if is_duplicate:
                    logger.warning(f"⚠ 检测到重复视频: {reason}")
                    logger.warning("跳过处理。使用 --force 参数可强制处理。")
                    return 0
                else:
                    logger.success("✓ 去重检查通过，视频未重复")
            else:
                video_info = None
                logger.info("使用 --force 参数，跳过去重检查")
            
            # 检查是否只处理有中文字幕的视频
            if args.chinese_only:
                if video_info is None:
                    video_info = downloader.get_video_info(youtube_url)
                logger.info("检查视频是否有中文字幕...")
                if not downloader._check_chinese_subtitle(video_info):
                    logger.warning("该视频没有中文字幕，跳过处理")
                    return 0
                logger.success("✓ 检测到中文字幕，继续处理")
            
            # 1. 下载视频
            logger.info("Step 1/3: 下载视频...")
            download_subtitles = not args.no_subtitles
            download_result = downloader.download_video(youtube_url, download_subtitles=download_subtitles)
            
            video_path = download_result['video_path']
            thumbnail_path = download_result.get('thumbnail_path')
            yt_metadata = download_result['metadata']
            
            logger.success(f"视频下载完成: {video_path}")
            
            # 2. 处理元数据
            logger.info("Step 2/3: 处理元数据...")
            bilibili_metadata = metadata_processor.process_metadata(yt_metadata)
            
            # 允许用户自定义分区
            if args.tid:
                bilibili_metadata['tid'] = args.tid
                logger.info(f"使用自定义分区: {args.tid}")
            
            # 允许用户添加自定义标签
            if args.tags:
                custom_tags = args.tags.split(',')
                metadata_processor.add_custom_tags(bilibili_metadata, custom_tags)
                logger.info(f"添加自定义标签: {custom_tags}")
            
            # 验证元数据
            if not metadata_processor.validate_metadata(bilibili_metadata):
                logger.error("元数据验证失败")
                return 1
            
            logger.success("元数据处理完成")
            
            # 3. 上传到 Bilibili
            logger.info("Step 3/3: 上传到 Bilibili...")
            
            # 确保 thumbnail_path 有效，如果没有则不传
            cover = thumbnail_path if thumbnail_path and os.path.exists(thumbnail_path) else None
            
            upload_result = uploader.upload_with_retry(
                video_path,
                bilibili_metadata,
                cover
            )
            
            if upload_result.get('success'):
                logger.success("=" * 60)
                logger.success("视频上传成功！")
                logger.success(f"标题: {bilibili_metadata['title']}")
                logger.success(f"BV号: {upload_result.get('bvid')}")
                logger.success(f"链接: {upload_result.get('url')}")
                logger.success("=" * 60)
                return 0
            else:
                logger.error("视频上传失败")
                return 1
                
        except Exception as e:
            logger.error(f"处理失败: {e}")
            import traceback
            traceback.print_exc()
            return 1
    
    def cmd_batch(self, args) -> int:
        """
        批量处理视频
        
        Args:
            args: 命令行参数
            
        Returns:
            退出码
        """
        urls_file = args.file
        logger.info(f"批量处理模式: {urls_file}")
        
        if not os.path.exists(urls_file):
            logger.error(f"文件不存在: {urls_file}")
            return 1
        
        try:
            # 加载 URL 列表
            urls = load_url_list(urls_file)
            logger.info(f"加载了 {len(urls)} 个 URL")
            
            # 初始化模块
            # 获取代理设置
            proxy = None
            if self.config.get('proxy.enabled'):
                proxy = self.config.get('proxy.http') or self.config.get('proxy.https')
                if proxy:
                    logger.info(f"批量下载使用代理: {proxy}")
            
            downloader = YouTubeDownloader(
                output_dir=self.config.get('download.output_dir', './downloads'),
                quality=self.config.get('download.quality', 'best'),
                format=self.config.get('download.format', 'mp4'),
                proxy=proxy
            )
            
            uploader = BilibiliUploader(self.config.get_bilibili_credentials())
            batch_uploader = BatchUploader(uploader)
            metadata_processor = MetadataProcessor(self.config.config)
            
            # 验证凭证
            if not uploader.verify_credentials():
                logger.error("Bilibili 凭证无效，请检查配置文件")
                return 1
            
            # 处理每个视频
            success_count = 0
            
            for idx, url in enumerate(urls, 1):
                logger.info("=" * 60)
                logger.info(f"处理视频 {idx}/{len(urls)}: {url}")
                logger.info("=" * 60)
                
                try:
                    # 下载
                    download_result = downloader.download_video(url)
                    video_path = download_result['video_path']
                    thumbnail_path = download_result.get('thumbnail_path')
                    yt_metadata = download_result['metadata']
                    
                    # 处理元数据
                    bilibili_metadata = metadata_processor.process_metadata(yt_metadata)
                    
                    # 添加到批量上传队列
                    batch_uploader.add_task(video_path, bilibili_metadata, thumbnail_path)
                    success_count += 1
                    
                except Exception as e:
                    logger.error(f"处理视频 {url} 失败: {e}")
            
            # 批量上传
            if success_count > 0:
                logger.info("=" * 60)
                logger.info("开始批量上传...")
                logger.info("=" * 60)
                
                delay = self.config.get('upload.delay_between', 60)
                results = batch_uploader.upload_all(delay_between=delay)
                
                # 统计
                upload_success = sum(1 for r in results if r.get('success'))
                
                logger.info("=" * 60)
                logger.info(f"批量处理完成:")
                logger.info(f"  下载成功: {success_count}/{len(urls)}")
                logger.info(f"  上传成功: {upload_success}/{success_count}")
                logger.info("=" * 60)
                
                return 0 if upload_success > 0 else 1
            else:
                logger.error("没有成功下载的视频")
                return 1
                
        except Exception as e:
            logger.error(f"批量处理失败: {e}")
            import traceback
            traceback.print_exc()
            return 1
    
    def cmd_subscribe(self, args) -> int:
        """
        添加订阅频道
        
        Args:
            args: 命令行参数
            
        Returns:
            退出码
        """
        channel_url = args.channel
        logger.info(f"添加订阅频道: {channel_url}")
        
        try:
            scheduler = VideoSyncScheduler()
            scheduler.add_channel(channel_url)
            
            logger.success(f"频道已添加到订阅列表")
            logger.info(f"当前订阅频道数: {len(scheduler.list_channels())}")
            
            return 0
        except Exception as e:
            logger.error(f"添加订阅失败: {e}")
            return 1
    
    def cmd_unsubscribe(self, args) -> int:
        """
        移除订阅频道
        
        Args:
            args: 命令行参数
            
        Returns:
            退出码
        """
        channel_url = args.channel
        logger.info(f"移除订阅频道: {channel_url}")
        
        try:
            scheduler = VideoSyncScheduler()
            scheduler.remove_channel(channel_url)
            
            logger.success(f"频道已从订阅列表移除")
            logger.info(f"当前订阅频道数: {len(scheduler.list_channels())}")
            
            return 0
        except Exception as e:
            logger.error(f"移除订阅失败: {e}")
            return 1
    
    def cmd_list_channels(self, args) -> int:
        """
        列出订阅频道
        
        Args:
            args: 命令行参数
            
        Returns:
            退出码
        """
        try:
            scheduler = VideoSyncScheduler()
            channels = scheduler.list_channels()
            
            logger.info("=" * 60)
            logger.info(f"订阅的频道 (共 {len(channels)} 个):")
            logger.info("=" * 60)
            
            if channels:
                for idx, channel in enumerate(channels, 1):
                    logger.info(f"{idx}. {channel}")
            else:
                logger.info("暂无订阅频道")
            
            logger.info("=" * 60)
            
            return 0
        except Exception as e:
            logger.error(f"获取订阅列表失败: {e}")
            return 1
    
    def cmd_scheduler(self, args) -> int:
        """
        启动定时任务
        
        Args:
            args: 命令行参数
            
        Returns:
            退出码
        """
        logger.info("启动定时调度器...")
        
        try:
            scheduler = VideoSyncScheduler()
            
            # 显示统计信息
            stats = scheduler.get_statistics()
            logger.info("=" * 60)
            logger.info("调度器配置:")
            logger.info(f"  订阅频道数: {stats['channels_count']}")
            logger.info(f"  已处理视频: {stats['processed_videos_count']}")
            logger.info(f"  检查间隔: {stats['interval_hours']} 小时")
            logger.info("=" * 60)
            
            # 启动调度器
            scheduler.start()
            
            return 0
        except KeyboardInterrupt:
            logger.info("调度器已停止")
            return 0
        except Exception as e:
            logger.error(f"调度器运行失败: {e}")
            import traceback
            traceback.print_exc()
            return 1
    
    def cmd_config(self, args) -> int:
        """
        配置向导
        
        Args:
            args: 命令行参数
            
        Returns:
            退出码
        """
        logger.info("配置向导")
        logger.info("=" * 60)
        
        try:
            # 显示当前配置
            logger.info("当前配置:")
            logger.info(f"  下载目录: {self.config.get('download.output_dir')}")
            logger.info(f"  视频质量: {self.config.get('download.quality')}")
            logger.info(f"  视频格式: {self.config.get('download.format')}")
            
            credentials = self.config.get_bilibili_credentials()
            has_credentials = bool(credentials.get('sessdata') and credentials.get('bili_jct'))
            logger.info(f"  Bilibili 凭证: {'已配置' if has_credentials else '未配置'}")
            
            logger.info("=" * 60)
            
            # 交互式配置
            print("\n是否要修改配置？(y/n): ", end='')
            response = input().strip().lower()
            
            if response == 'y':
                # 下载目录
                print(f"下载目录 (当前: {self.config.get('download.output_dir')}): ", end='')
                output_dir = input().strip()
                if output_dir:
                    self.config.set('download.output_dir', output_dir)
                    ensure_dir(output_dir)
                
                # 视频质量
                print("视频质量 (best/1080p/720p/480p, 当前: {}): ".format(
                    self.config.get('download.quality')), end='')
                quality = input().strip()
                if quality:
                    self.config.set('download.quality', quality)
                
                # 保存配置
                self.config.save()
                logger.success("配置已保存")
            else:
                logger.info("配置未修改")
            
            # 验证凭证
            if has_credentials:
                print("\n是否验证 Bilibili 凭证？(y/n): ", end='')
                response = input().strip().lower()
                
                if response == 'y':
                    uploader = BilibiliUploader(credentials)
                    if uploader.verify_credentials():
                        user_info = uploader.get_user_info()
                        logger.success(f"凭证有效 - 用户: {user_info.get('name')} (UID: {user_info.get('uid')})")
                    else:
                        logger.error("凭证无效")
            else:
                logger.warning("请编辑 config.json 文件填入 Bilibili 凭证")
                logger.info("参考 README.md 了解如何获取凭证")
            
            return 0
            
        except Exception as e:
            logger.error(f"配置失败: {e}")
            return 1
    
    def cmd_auto(self, args) -> int:
        """
        自动化完整流程：下载 → 生成字幕 → 翻译 → 上传
        
        Args:
            args: 命令行参数
            
        Returns:
            退出码
        """
        youtube_url = args.url
        logger.info("=" * 60)
        logger.info("🚀 自动化完整流程")
        logger.info("下载 → 生成字幕 → 翻译 → 上传")
        logger.info("=" * 60)
        
        try:
            # 初始化模块
            # 获取代理设置（优先使用命令行参数，否则使用配置文件）
            proxy = args.proxy if hasattr(args, 'proxy') and args.proxy else None
            if not proxy and self.config.get('proxy.enabled'):
                proxy = self.config.get('proxy.http') or self.config.get('proxy.https')
                if proxy:
                    logger.info(f"使用配置文件中的代理: {proxy}")
            
            downloader = YouTubeDownloader(
                output_dir=self.config.get('download.output_dir', './downloads'),
                quality=self.config.get('download.quality', 'best'),
                format=self.config.get('download.format', 'mp4'),
                proxy=proxy
            )
            
            uploader = BilibiliUploader(self.config.get_bilibili_credentials())
            metadata_processor = MetadataProcessor(self.config.config)
            
            # 验证凭证
            if not uploader.verify_credentials():
                logger.error("Bilibili 凭证无效，请检查配置文件")
                return 1
            
            # Step 1: 下载视频
            logger.info("\n【Step 1/5】下载 YouTube 视频...")
            logger.info("-" * 60)
            
            download_result = downloader.download_video(youtube_url, download_subtitles=False)
            
            video_path = download_result['video_path']
            thumbnail_path = download_result.get('thumbnail_path')
            yt_metadata = download_result['metadata']
            
            logger.success(f"✓ 视频下载完成: {video_path}")
            
            video_file = Path(video_path)
            
            # Step 2: 生成英文字幕
            logger.info("\n【Step 2/5】生成英文字幕...")
            logger.info("-" * 60)
            
            en_subtitle_path = str(video_file.parent / f"{video_file.stem}.en.srt")
            
            if not args.no_whisper:
                try:
                    from subtitle_translator import WhisperSubtitleGenerator
                    
                    logger.info(f"使用 Whisper 模型: {args.whisper_model}")
                    generator = WhisperSubtitleGenerator(model_size=args.whisper_model)
                    generator.generate(str(video_path), en_subtitle_path, language='en', task='transcribe')
                    logger.success(f"✓ 英文字幕生成完成: {en_subtitle_path}")
                    
                except ImportError:
                    logger.error("Whisper 未安装！")
                    logger.info("安装: pip install openai-whisper")
                    logger.info("或使用 --no-whisper 跳过字幕生成")
                    return 1
                except Exception as e:
                    logger.error(f"生成字幕失败: {e}")
                    logger.error("如果不需要字幕，请使用 --no-whisper 参数")
                    if not args.skip_on_error:
                        return 1
                    logger.warning("使用 --skip-on-error 参数，继续上传...")
            else:
                logger.info("跳过 Whisper 字幕生成")
            
            # Step 3: 翻译成中文
            zh_subtitle_path = None
            
            if os.path.exists(en_subtitle_path):
                logger.info("\n【Step 3/5】翻译字幕成中文...")
                logger.info("-" * 60)
                
                zh_subtitle_path = str(video_file.parent / f"{video_file.stem}.zh.srt")
                
                try:
                    from local_translator import ArgosTranslator
                    
                    logger.info("使用 Argos Translate 本地翻译（完全离线）")
                    translator = ArgosTranslator()
                    translator.translate_subtitle_file(
                        en_subtitle_path,
                        zh_subtitle_path,
                        source_lang='en',
                        target_lang='zh'
                    )
                    logger.success(f"✓ 中文字幕翻译完成: {zh_subtitle_path}")
                    
                except Exception as e:
                    logger.error(f"翻译字幕失败: {e}")
                    logger.error("字幕翻译失败，请检查网络连接或使用 --skip-on-error 参数")
                    if not args.skip_on_error:
                        return 1
                    logger.warning("使用 --skip-on-error 参数，跳过字幕翻译，继续上传...")
            else:
                logger.info("\n【Step 3/5】跳过字幕翻译（没有英文字幕）")
            
            # Step 4: 生成中文配音或嵌入字幕（可选）
            final_video_path = video_path
            
            if args.dub and zh_subtitle_path and os.path.exists(zh_subtitle_path):
                logger.info("\n【Step 4/5】生成中文配音...")
                logger.info("-" * 60)
                
                try:
                    import asyncio
                    from edge_tts_dubber import dub_video_with_edge_tts
                    
                    logger.info("使用 Edge TTS 生成高质量中文配音（需要网络连接）")
                    
                    video_with_dub = asyncio.run(dub_video_with_edge_tts(
                        str(video_path),
                        zh_subtitle_path,
                        voice='xiaoxiao'  # 默认使用晓晓女声
                    ))
                    
                    logger.success(f"✓ 中文配音完成: {video_with_dub}")
                    final_video_path = video_with_dub
                    
                except ImportError:
                    logger.error("edge-tts 未安装！")
                    logger.info("安装: pip install edge-tts")
                    logger.error("配音功能需要 edge-tts，请先安装后再使用 --dub 参数")
                    return 1
                except Exception as e:
                    logger.error(f"配音失败: {e}")
                    logger.error("可能的原因：网络连接问题或微软服务暂时不可用")
                    logger.error("如果不需要配音，请移除 --dub 参数")
                    return 1
            
            elif args.embed and zh_subtitle_path and os.path.exists(zh_subtitle_path):
                logger.info("\n【Step 4/5】嵌入字幕到视频...")
                logger.info("-" * 60)
                
                video_with_sub = str(video_file.parent / f"{video_file.stem}_带字幕.mp4")
                
                try:
                    from subtitle_translator import SubtitleTranslator
                    st = SubtitleTranslator()
                    st.embed_subtitle_to_video(str(video_path), zh_subtitle_path, video_with_sub)
                    logger.success(f"✓ 字幕嵌入完成: {video_with_sub}")
                    final_video_path = video_with_sub
                except Exception as e:
                    logger.warning(f"字幕嵌入失败: {e}")
                    logger.info("将使用原视频上传")
            else:
                logger.info("\n【Step 4/5】跳过字幕嵌入和配音")
            
            # Step 5: 处理元数据并上传
            logger.info("\n【Step 5/5】上传到 Bilibili...")
            logger.info("-" * 60)
            
            bilibili_metadata = metadata_processor.process_metadata(yt_metadata)
            
            # 自定义参数
            if args.tid:
                bilibili_metadata['tid'] = args.tid
            if args.tags:
                custom_tags = args.tags.split(',')
                metadata_processor.add_custom_tags(bilibili_metadata, custom_tags)
            
            # 在描述中添加字幕说明
            if zh_subtitle_path and os.path.exists(zh_subtitle_path):
                if args.embed:
                    bilibili_metadata['desc'] += "\n\n✨ 本视频包含硬编码中文字幕（由 AI 自动生成和翻译）"
                else:
                    bilibili_metadata['desc'] += "\n\n⚠️ 字幕文件已生成但未嵌入视频，请在 Bilibili 创作中心手动上传字幕文件"
                    bilibili_metadata['desc'] += f"\n   字幕文件位置: {zh_subtitle_path}"
            
            # 验证元数据
            if not metadata_processor.validate_metadata(bilibili_metadata):
                logger.error("元数据验证失败")
                return 1
            
            # 上传
            cover = thumbnail_path if thumbnail_path and os.path.exists(thumbnail_path) else None
            upload_result = uploader.upload_with_retry(final_video_path, bilibili_metadata, cover)
            
            if upload_result.get('success'):
                logger.success("\n" + "=" * 60)
                logger.success("🎉 完整流程执行成功！")
                logger.success("=" * 60)
                logger.success(f"标题: {bilibili_metadata['title']}")
                logger.success(f"BV号: {upload_result.get('bvid')}")
                logger.success(f"链接: {upload_result.get('url')}")
                
                if en_subtitle_path and os.path.exists(en_subtitle_path):
                    logger.success(f"英文字幕: {en_subtitle_path}")
                if zh_subtitle_path and os.path.exists(zh_subtitle_path):
                    logger.success(f"中文字幕: {zh_subtitle_path}")
                
                logger.success("=" * 60)
                
                if not args.embed:
                    logger.info("\n💡 重要提示 - 关于字幕:")
                    logger.warning("  ⚠️  字幕文件已生成但未嵌入视频")
                    logger.info("  📝 方式1（推荐）：在 Bilibili 创作中心手动上传字幕文件")
                    logger.info(f"     字幕文件: {zh_subtitle_path}")
                    logger.info("  📝 方式2：使用 --embed 参数将字幕硬编码到视频")
                    logger.info("     命令示例: python main.py auto \"URL\" --embed")
                
                return 0
            else:
                logger.error("视频上传失败")
                return 1
                
        except Exception as e:
            logger.error(f"处理失败: {e}")
            import traceback
            traceback.print_exc()
            return 1
    
    def cmd_info(self, args) -> int:
        """
        显示视频信息（不下载）
        
        Args:
            args: 命令行参数
            
        Returns:
            退出码
        """
        youtube_url = args.url
        
        try:
            downloader = YouTubeDownloader()
            info = downloader.get_video_info(youtube_url)
            
            # 检查字幕
            has_chinese = downloader._check_chinese_subtitle(info)
            
            logger.info("=" * 60)
            logger.info("视频信息:")
            logger.info("=" * 60)
            logger.info(f"标题: {info.get('title')}")
            logger.info(f"作者: {info.get('uploader')}")
            logger.info(f"频道: {info.get('channel')}")
            logger.info(f"时长: {info.get('duration')} 秒")
            logger.info(f"观看数: {info.get('view_count')}")
            logger.info(f"上传日期: {info.get('upload_date')}")
            logger.info(f"标签: {', '.join(info.get('tags', [])[:5])}")
            
            # 字幕信息
            if has_chinese:
                logger.success("✓ 有中文字幕")
            else:
                logger.warning("✗ 无中文字幕")
            
            # 显示可用字幕语言
            subtitles = info.get('subtitles', {})
            auto_captions = info.get('automatic_captions', {})
            
            if subtitles or auto_captions:
                available_langs = list(subtitles.keys()) + list(auto_captions.keys())
                logger.info(f"可用字幕: {', '.join(set(available_langs))}")
            
            logger.info("=" * 60)
            
            return 0
        except Exception as e:
            logger.error(f"获取视频信息失败: {e}")
            return 1


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='YouTube to Bilibili 视频同步工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 🌟 一键完成所有操作（下载+字幕+上传）
  python main.py auto "https://www.youtube.com/watch?v=VIDEO_ID"
  
  # 下载并上传单个视频
  python main.py single "https://www.youtube.com/watch?v=VIDEO_ID"
  
  # 批量处理
  python main.py batch urls.txt
  
  # 添加订阅频道
  python main.py subscribe "https://www.youtube.com/@CHANNEL"
  
  # 启动定时任务
  python main.py scheduler
  
  # 配置向导
  python main.py config
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='子命令')
    
    # auto 命令（完整自动化流程）
    parser_auto = subparsers.add_parser('auto', help='自动化完整流程（下载+字幕+上传）')
    parser_auto.add_argument('url', help='YouTube 视频 URL')
    parser_auto.add_argument('--whisper-model', default='base',
                            choices=['tiny', 'base', 'small', 'medium', 'large'],
                            help='Whisper 模型大小（默认: base）')
    parser_auto.add_argument('--embed', action='store_true', help='将字幕硬编码到视频')
    parser_auto.add_argument('--dub', action='store_true', help='生成中文配音（使用 Edge TTS，质量更好更自然）')
    parser_auto.add_argument('--no-whisper', action='store_true', help='跳过 Whisper 字幕生成')
    parser_auto.add_argument('--skip-on-error', action='store_true', help='字幕失败时继续上传')
    parser_auto.add_argument('--tid', type=int, help='指定 Bilibili 分区 ID')
    parser_auto.add_argument('--tags', help='自定义标签（逗号分隔）')
    parser_auto.add_argument('--force', action='store_true', help='强制处理（跳过去重检查）')
    
    # single 命令
    parser_single = subparsers.add_parser('single', help='处理单个视频')
    parser_single.add_argument('url', help='YouTube 视频 URL')
    parser_single.add_argument('--tid', type=int, help='指定 Bilibili 分区 ID')
    parser_single.add_argument('--tags', help='自定义标签（逗号分隔）')
    parser_single.add_argument('--no-subtitles', action='store_true', help='不下载字幕')
    parser_single.add_argument('--chinese-only', action='store_true', help='仅处理有中文字幕的视频')
    parser_single.add_argument('--force', action='store_true', help='强制处理（跳过去重检查）')
    
    # batch 命令
    parser_batch = subparsers.add_parser('batch', help='批量处理视频')
    parser_batch.add_argument('file', help='URL 列表文件')
    
    # subscribe 命令
    parser_subscribe = subparsers.add_parser('subscribe', help='添加订阅频道')
    parser_subscribe.add_argument('channel', help='YouTube 频道 URL')
    
    # unsubscribe 命令
    parser_unsubscribe = subparsers.add_parser('unsubscribe', help='移除订阅频道')
    parser_unsubscribe.add_argument('channel', help='YouTube 频道 URL')
    
    # list 命令
    parser_list = subparsers.add_parser('list', help='列出订阅频道')
    
    # scheduler 命令
    parser_scheduler = subparsers.add_parser('scheduler', help='启动定时任务')
    
    # config 命令
    parser_config = subparsers.add_parser('config', help='配置向导')
    
    # info 命令
    parser_info = subparsers.add_parser('info', help='显示视频信息')
    parser_info.add_argument('url', help='YouTube 视频 URL')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 1
    
    # 创建 CLI 并执行命令
    cli = VideoSyncCLI()
    
    command_map = {
        'auto': cli.cmd_auto,
        'single': cli.cmd_single,
        'batch': cli.cmd_batch,
        'subscribe': cli.cmd_subscribe,
        'unsubscribe': cli.cmd_unsubscribe,
        'list': cli.cmd_list_channels,
        'scheduler': cli.cmd_scheduler,
        'config': cli.cmd_config,
        'info': cli.cmd_info,
    }
    
    cmd_func = command_map.get(args.command)
    if cmd_func:
        return cmd_func(args)
    else:
        logger.error(f"未知命令: {args.command}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

