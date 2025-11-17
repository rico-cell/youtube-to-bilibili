"""
视频处理API
处理YouTube视频下载、字幕生成等操作
"""

from flask import Blueprint, request, jsonify
from loguru import logger
import uuid
import sys
import os

# 添加父目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from downloader import YouTubeDownloader
from subtitle_translator import WhisperSubtitleGenerator
from utils import get_config
from parallel_processor import ParallelProcessor
from uploader import BilibiliUploader
from metadata_processor import MetadataProcessor
import threading

video_bp = Blueprint('video', __name__)

# 全局并行处理器实例
processor = None


def get_processor():
    """获取或创建处理器实例"""
    global processor
    if processor is None:
        config = get_config()
        max_workers = config.get('download.max_concurrent_downloads', 3)
        processor = ParallelProcessor(max_workers=max_workers, max_gpu_tasks=1)
    return processor


def start_task_async(task_id, youtube_url, options=None):
    """异步启动任务处理（完整自动化流程）"""
    from backend.app import socketio
    from backend.websocket import broadcast_progress, broadcast_complete, broadcast_error
    
    def run_task():
        try:
            config = get_config()
            options_dict = options or {}
            
            # 获取代理设置
            proxy = None
            if config.get('proxy.enabled'):
                proxy = config.get('proxy.http') or config.get('proxy.https')
            
            logger.info(f"[{task_id}] 开始完整自动化流程...")
            
            # ============ 阶段1: 下载视频和字幕 (0-25%) ============
            broadcast_progress(socketio, task_id, 0.0, 'downloading', '正在下载YouTube视频...')
            
            downloader = YouTubeDownloader(
                output_dir=config.get('download.output_dir', './downloads'),
                quality='best',
                format='mp4',
                proxy=proxy
            )
            
            download_result = downloader.download_video(
                youtube_url,
                download_subtitles=True  # 下载原始字幕
            )
            
            video_path = download_result['video_path']
            thumbnail_path = download_result.get('thumbnail_path')
            yt_metadata = download_result['metadata']
            
            logger.success(f"[{task_id}] 视频下载完成: {video_path}")
            broadcast_progress(socketio, task_id, 0.25, 'downloading', '视频下载完成')
            
            # ============ 阶段2: 生成/翻译字幕 (25-70%) ============
            broadcast_progress(socketio, task_id, 0.25, 'processing', '正在处理字幕...')
            
            from local_translator import ArgosTranslator
            from subtitle_translator import WhisperSubtitleGenerator
            from pathlib import Path
            
            video_file = Path(video_path)
            video_dir = video_file.parent
            video_stem = video_file.stem
            
            # 检查是否有字幕文件
            subtitle_files = list(video_dir.glob(f"{video_stem}*.srt"))
            english_subtitle = None
            
            for sub_file in subtitle_files:
                if '.en.' in sub_file.name or sub_file.suffix == '.srt':
                    english_subtitle = str(sub_file)
                    break
            
            # 如果没有英文字幕，使用Whisper生成
            if not english_subtitle:
                logger.info(f"[{task_id}] 没有找到字幕，使用Whisper生成...")
                broadcast_progress(socketio, task_id, 0.30, 'processing', '正在使用Whisper生成英文字幕...')
                
                whisper_model = options_dict.get('whisper_model', 'base')
                generator = WhisperSubtitleGenerator(model_size=whisper_model)
                
                english_subtitle = str(video_dir / f"{video_stem}.en.srt")
                generator.generate(video_path, english_subtitle, language='en', task='transcribe')
                
                logger.success(f"[{task_id}] 英文字幕生成完成")
            else:
                logger.info(f"[{task_id}] 找到英文字幕: {english_subtitle}")
            
            broadcast_progress(socketio, task_id, 0.50, 'processing', '正在翻译成中文字幕...')
            
            # 翻译成中文（使用Argos本地翻译）
            from local_translator import ArgosTranslator
            
            translator = ArgosTranslator()
            chinese_subtitle = str(video_dir / f"{video_stem}.zh.srt")
            
            logger.info(f"[{task_id}] 开始翻译字幕: 英文 → 中文（Argos本地翻译）")
            translator.translate_subtitle_file(english_subtitle, chinese_subtitle, 'en', 'zh')
            
            logger.success(f"[{task_id}] 中文字幕翻译完成: {chinese_subtitle}")
            broadcast_progress(socketio, task_id, 0.70, 'processing', '中文字幕翻译完成')
            
            # ============ 阶段3: 生成中文配音 (70-75%) ============
            broadcast_progress(socketio, task_id, 0.70, 'processing', '正在生成中文配音...')
            
            from edge_tts_dubber import EdgeTTSDubber
            import asyncio
            
            logger.info(f"[{task_id}] 开始生成中文配音（Edge TTS）...")
            
            # Edge TTS直接连接（无需代理）
            dubber = EdgeTTSDubber(voice='yunxi')
            
            # 生成中文语音
            chinese_audio = str(video_dir / f"{video_stem}_zh.mp3")
            
            logger.info(f"[{task_id}] 使用Edge TTS生成中文语音（分段处理）...")
            asyncio.run(dubber.generate_audio_from_subtitle(chinese_subtitle, chinese_audio))
            logger.success(f"[{task_id}] 中文配音生成完成: {chinese_audio}")
            
            broadcast_progress(socketio, task_id, 0.75, 'processing', '中文配音生成完成')
            
            # ============ 阶段4: 合成视频（替换音频+嵌入字幕） (75-85%) ============
            broadcast_progress(socketio, task_id, 0.75, 'processing', '正在合成中文配音视频...')
            
            import subprocess
            import platform
            
            logger.info(f"[{task_id}] 开始合成最终视频...")
            
            # 生成最终视频文件名
            final_video = str(video_dir / f"{video_stem}_中文配音.mp4")
            
            logger.info(f"  视频: {video_path}")
            logger.info(f"  音频: {chinese_audio}")
            logger.info(f"  字幕: {chinese_subtitle}")
            logger.info(f"  输出: {final_video}")
            
            # FFmpeg命令：替换音频 + 嵌入字幕
            video_path_abs = os.path.abspath(video_path).replace('\\', '/')
            audio_path_abs = os.path.abspath(chinese_audio).replace('\\', '/')
            subtitle_path_abs = os.path.abspath(chinese_subtitle).replace('\\', '/')
            final_video_abs = os.path.abspath(final_video).replace('\\', '/')
            
            # Windows上需要转义字幕路径
            if platform.system() == 'Windows':
                subtitle_escaped = subtitle_path_abs.replace(':', '\\\\:')
            else:
                subtitle_escaped = subtitle_path_abs
            
            cmd = [
                'ffmpeg',
                '-i', video_path_abs,      # 输入视频
                '-i', audio_path_abs,       # 输入音频（中文配音）
                '-vf', f"subtitles={subtitle_escaped}",  # 嵌入字幕
                '-map', '0:v:0',            # 使用第一个输入的视频流
                '-map', '1:a:0',            # 使用第二个输入的音频流
                '-c:v', 'libx264',          # 视频编码
                '-preset', 'fast',          # 编码速度
                '-crf', '23',               # 质量
                '-c:a', 'aac',              # 音频编码
                '-b:a', '192k',             # 音频比特率
                final_video_abs,
                '-y'
            ]
            
            logger.info("执行FFmpeg合成中文配音视频...")
            
            # 使用Popen实时显示进度
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='utf-8',
                errors='ignore',
                bufsize=1,
                universal_newlines=True
            )
            
            # 实时读取FFmpeg输出并显示进度
            import re
            last_progress = 0
            
            while True:
                line = process.stderr.readline()
                if not line and process.poll() is not None:
                    break
                
                if line:
                    # 解析FFmpeg进度信息
                    # 示例: frame= 1234 fps=45 time=00:01:23.45 bitrate=1234.5kbits/s speed=1.23x
                    time_match = re.search(r'time=(\d{2}):(\d{2}):(\d{2})', line)
                    if time_match:
                        hours, minutes, seconds = map(int, time_match.groups())
                        current_time = hours * 3600 + minutes * 60 + seconds
                        
                        # 获取视频总时长（从元数据）
                        total_duration = yt_metadata.get('duration', 0)
                        
                        if total_duration > 0:
                            progress = min(current_time / total_duration, 1.0)
                            progress_percent = int(progress * 100)
                            
                            # 每增长5%显示一次
                            if progress_percent >= last_progress + 5:
                                last_progress = progress_percent
                                logger.info(f"  FFmpeg合成进度: {progress_percent}%")
                                
                                # 广播进度（75-85%之间）
                                overall_progress = 0.75 + (progress * 0.10)
                                broadcast_progress(socketio, task_id, overall_progress, 'processing', 
                                                 f'正在合成视频...({progress_percent}%)')
            
            # 等待进程完成
            process.wait()
            
            if process.returncode != 0 or not os.path.exists(final_video):
                stderr_output = process.stderr.read() if process.stderr else ""
                logger.error(f"FFmpeg合成失败: {stderr_output[:500]}")
                raise Exception(f"视频合成失败")
            
            logger.success(f"[{task_id}] ✅ 中文配音视频合成完成！")
            video_to_upload = final_video
            
            logger.success(f"[{task_id}] 最终视频准备完成: {video_to_upload}")
            broadcast_progress(socketio, task_id, 0.85, 'processing', '视频合成完成')
            
            # 使用最终视频进行上传
            # video_to_upload 变量已设置
            
            # ============ 阶段5: 处理元数据 (85-88%) ============
            broadcast_progress(socketio, task_id, 0.85, 'processing', '正在处理元数据...')
            
            metadata_processor = MetadataProcessor(config.config)
            bilibili_metadata = metadata_processor.process_metadata(yt_metadata)
            
            logger.info(f"[{task_id}] 元数据处理完成")
            broadcast_progress(socketio, task_id, 0.88, 'processing', '元数据处理完成')
            
            # ============ 阶段6: 上传到Bilibili (88-100%) ============
            broadcast_progress(socketio, task_id, 0.88, 'uploading', '正在上传中文配音视频到Bilibili...')
            
            uploader = BilibiliUploader(config.get_bilibili_credentials())
            
            # 验证凭证
            if not uploader.verify_credentials():
                raise Exception("Bilibili凭证无效")
            
            # 上传带中文字幕的视频
            upload_result = uploader.upload_video(
                video_to_upload,  # 使用嵌入字幕后的视频
                bilibili_metadata,
                cover_path=thumbnail_path
            )
            
            # ============ 完成 ============
            logger.success(f"[{task_id}] 任务完成！")
            logger.success(f"=" * 60)
            logger.success(f"✅ 视频已成功上传到Bilibili（中文配音+中文字幕）")
            logger.info(f"  标题: {bilibili_metadata['title']}")
            logger.info(f"  BV号: {upload_result.get('bvid')}")
            logger.info(f"  链接: https://www.bilibili.com/video/{upload_result.get('bvid')}")
            logger.info(f"  原始视频: {video_path}")
            logger.info(f"  最终视频: {video_to_upload}")
            logger.info(f"  英文字幕: {english_subtitle}")
            logger.info(f"  中文字幕: {chinese_subtitle}")
            logger.info(f"  中文配音: {chinese_audio}")
            logger.info(f"  说明: 完整的中文配音视频（画面+中文语音+中文字幕）")
            logger.success(f"=" * 60)
            
            result_data = {
                **upload_result,
                'title': bilibili_metadata['title'],
                'original_video': video_path,
                'final_video': video_to_upload,
                'english_subtitle': english_subtitle,
                'chinese_subtitle': chinese_subtitle,
                'chinese_audio': chinese_audio,
                'has_chinese_dubbing': True
            }
            
            broadcast_complete(socketio, task_id, result_data)
            
            # n8n webhook 回调
            callback_url = options_dict.get('callback_url')
            if callback_url:
                try:
                    import requests
                    logger.info(f"[{task_id}] 调用 webhook 回调: {callback_url}")
                    requests.post(callback_url, json={
                        'task_id': task_id,
                        'status': 'completed',
                        'result': result_data
                    }, timeout=10)
                    logger.success(f"[{task_id}] Webhook 回调成功")
                except Exception as webhook_error:
                    logger.warning(f"[{task_id}] Webhook 回调失败: {webhook_error}")
            
        except Exception as e:
            logger.error(f"[{task_id}] 任务执行失败: {e}")
            import traceback
            traceback.print_exc()
            broadcast_error(socketio, task_id, str(e))
            
            # n8n webhook 回调（失败情况）
            callback_url = options_dict.get('callback_url')
            if callback_url:
                try:
                    import requests
                    logger.info(f"[{task_id}] 调用失败 webhook 回调: {callback_url}")
                    requests.post(callback_url, json={
                        'task_id': task_id,
                        'status': 'failed',
                        'error': str(e)
                    }, timeout=10)
                except Exception as webhook_error:
                    logger.warning(f"[{task_id}] Webhook 回调失败: {webhook_error}")
    
    # 在新线程中启动任务
    thread = threading.Thread(target=run_task, daemon=True)
    thread.start()


@video_bp.route('/download', methods=['POST'])
def download_video():
    """
    下载YouTube视频
    
    Body:
        {
            "url": "YouTube URL",
            "download_subtitles": true,
            "quality": "best"
        }
    
    Returns:
        {
            "task_id": "unique-task-id",
            "status": "pending",
            "message": "Task created"
        }
    """
    try:
        data = request.get_json()
        
        if not data or 'url' not in data:
            return jsonify({'error': 'Missing required field: url'}), 400
        
        youtube_url = data['url']
        download_subtitles = data.get('download_subtitles', True)
        quality = data.get('quality', 'best')
        whisper_model = data.get('whisper_model', 'base')
        force = data.get('force', False)
        
        # 生成任务ID
        task_id = str(uuid.uuid4())
        
        # 添加到处理队列
        proc = get_processor()
        task = proc.add_task(task_id, youtube_url)
        
        logger.info(f"创建完整自动化任务: {task_id} - {youtube_url}")
        logger.info(f"  下载字幕: {download_subtitles}")
        logger.info(f"  Whisper模型: {whisper_model}")
        logger.info(f"  强制处理: {force}")
        
        # 保存任务到数据库
        from backend.models.database import Session, Task as TaskModel
        session = Session()
        try:
            db_task = TaskModel(
                task_id=task_id,
                youtube_url=youtube_url,
                status='pending',
                progress=0,
                message='任务已创建，等待处理...'
            )
            session.add(db_task)
            session.commit()
            logger.info(f"任务已保存到数据库: {task_id}")
        except Exception as e:
            logger.error(f"保存任务到数据库失败: {e}")
            session.rollback()
        finally:
            session.close()
        
        # 准备选项
        options = {
            'download_subtitles': download_subtitles,
            'quality': quality,
            'whisper_model': whisper_model,
            'force': force
        }
        
        # 立即启动任务处理（异步，包含完整的字幕生成和翻译流程）
        start_task_async(task_id, youtube_url, options)
        
        return jsonify({
            'task_id': task_id,
            'status': 'pending',
            'message': 'Download task created successfully',
            'url': youtube_url
        }), 201
        
    except Exception as e:
        logger.error(f"下载视频失败: {e}")
        return jsonify({'error': str(e)}), 500


@video_bp.route('/info', methods=['POST'])
def get_video_info():
    """
    获取YouTube视频信息（不下载）
    
    Body:
        {
            "url": "YouTube URL"
        }
    
    Returns:
        {
            "title": "...",
            "duration": 123,
            "views": 1000,
            "likes": 100,
            ...
        }
    """
    try:
        data = request.get_json()
        
        if not data or 'url' not in data:
            return jsonify({'error': 'Missing required field: url'}), 400
        
        youtube_url = data['url']
        
        config = get_config()
        proxy = None
        if config.get('proxy.enabled'):
            proxy = config.get('proxy.http')
        
        downloader = YouTubeDownloader(
            output_dir='./temp',
            proxy=proxy
        )
        
        video_info = downloader.get_video_info(youtube_url)
        
        return jsonify({
            'success': True,
            'data': video_info
        })
        
    except Exception as e:
        logger.error(f"获取视频信息失败: {e}")
        return jsonify({'error': str(e)}), 500


@video_bp.route('/subtitle/generate', methods=['POST'])
def generate_subtitle():
    """
    生成视频字幕
    
    Body:
        {
            "video_path": "/path/to/video.mp4",
            "language": "en",
            "model": "base"
        }
    
    Returns:
        {
            "success": true,
            "subtitle_path": "/path/to/subtitle.srt"
        }
    """
    try:
        data = request.get_json()
        
        if not data or 'video_path' not in data:
            return jsonify({'error': 'Missing required field: video_path'}), 400
        
        video_path = data['video_path']
        language = data.get('language', 'en')
        model = data.get('model', 'base')
        
        # 检查文件是否存在
        if not os.path.exists(video_path):
            return jsonify({'error': 'Video file not found'}), 404
        
        # 使用GPU加速生成字幕
        generator = WhisperSubtitleGenerator(model_size=model)
        subtitle_path = generator.generate(video_path, language=language)
        
        return jsonify({
            'success': True,
            'subtitle_path': subtitle_path,
            'message': 'Subtitle generated successfully'
        })
        
    except Exception as e:
        logger.error(f"生成字幕失败: {e}")
        return jsonify({'error': str(e)}), 500


@video_bp.route('/progress/<task_id>', methods=['GET'])
def get_task_progress(task_id):
    """
    查询任务进度
    
    Args:
        task_id: 任务ID
    
    Returns:
        {
            "task_id": "...",
            "status": "downloading|processing|uploading|completed|failed",
            "progress": 0.5,
            "error": null
        }
    """
    try:
        proc = get_processor()
        task = proc.get_task(task_id)
        
        if not task:
            return jsonify({'error': 'Task not found'}), 404
        
        return jsonify({
            'task_id': task.task_id,
            'status': task.status.value,
            'progress': task.progress,
            'error': task.error,
            'elapsed_time': task.elapsed_time()
        })
        
    except Exception as e:
        logger.error(f"查询任务进度失败: {e}")
        return jsonify({'error': str(e)}), 500


@video_bp.route('/tasks', methods=['GET'])
def list_tasks():
    """
    列出所有任务
    
    Returns:
        {
            "tasks": [...]
        }
    """
    try:
        proc = get_processor()
        tasks = proc.get_all_tasks()
        
        task_list = []
        for task in tasks:
            task_list.append({
                'task_id': task.task_id,
                'youtube_url': task.youtube_url,
                'status': task.status.value,
                'progress': task.progress,
                'error': task.error,
                'elapsed_time': task.elapsed_time()
            })
        
        return jsonify({
            'tasks': task_list,
            'total': len(task_list)
        })
        
    except Exception as e:
        logger.error(f"列出任务失败: {e}")
        return jsonify({'error': str(e)}), 500


@video_bp.route('/batch', methods=['POST'])
def batch_process():
    """
    批量处理视频
    
    Body:
        {
            "urls": ["url1", "url2", ...],
            "options": {...}
        }
    
    Returns:
        {
            "task_ids": ["id1", "id2", ...],
            "message": "Batch tasks created"
        }
    """
    try:
        data = request.get_json()
        
        if not data or 'urls' not in data:
            return jsonify({'error': 'Missing required field: urls'}), 400
        
        urls = data['urls']
        if not isinstance(urls, list) or len(urls) == 0:
            return jsonify({'error': 'urls must be a non-empty list'}), 400
        
        task_ids = []
        proc = get_processor()
        
        from backend.models.database import Session, Task as TaskModel
        session = Session()
        
        for url in urls:
            task_id = str(uuid.uuid4())
            proc.add_task(task_id, url)
            task_ids.append(task_id)
            
            # 保存任务到数据库
            try:
                db_task = TaskModel(
                    task_id=task_id,
                    youtube_url=url,
                    status='pending',
                    progress=0,
                    message='任务已创建，等待处理...'
                )
                session.add(db_task)
                session.commit()
            except Exception as e:
                logger.error(f"保存任务到数据库失败: {e}")
                session.rollback()
            
            # 启动异步任务处理
            start_task_async(task_id, url, data.get('options', {}))
        
        session.close()
        logger.info(f"创建批量任务: {len(task_ids)} 个")
        
        return jsonify({
            'task_ids': task_ids,
            'total': len(task_ids),
            'message': f'Created {len(task_ids)} batch tasks successfully'
        }), 201
        
    except Exception as e:
        logger.error(f"批量处理失败: {e}")
        return jsonify({'error': str(e)}), 500

