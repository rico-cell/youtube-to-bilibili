"""
n8n 集成 API
提供 n8n 工作流友好的标准化接口
"""

from flask import Blueprint, request, jsonify
from loguru import logger
import uuid
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.models.database import Session, Task as TaskModel
from utils import get_config

n8n_bp = Blueprint('n8n', __name__)


@n8n_bp.route('/process_video', methods=['POST'])
def process_video():
    """
    n8n 专用：一键处理视频（下载→字幕→翻译→上传）
    
    Body:
        {
            "url": "YouTube URL",
            "whisper_model": "base",
            "callback_url": "http://n8n-webhook-url" (可选)
        }
    
    Returns:
        {
            "success": true,
            "task_id": "uuid",
            "status": "pending",
            "message": "Task created",
            "poll_url": "/api/n8n/task_status/{task_id}"
        }
    """
    try:
        data = request.get_json()
        
        if not data or 'url' not in data:
            return jsonify({
                'success': False,
                'error': 'Missing required field: url'
            }), 400
        
        youtube_url = data['url']
        whisper_model = data.get('whisper_model', 'base')
        callback_url = data.get('callback_url')
        
        # 生成任务 ID
        task_id = str(uuid.uuid4())
        
        logger.info(f"[n8n] 创建任务: {task_id}")
        logger.info(f"  URL: {youtube_url}")
        logger.info(f"  Whisper 模型: {whisper_model}")
        if callback_url:
            logger.info(f"  回调 URL: {callback_url}")
        
        # 保存任务到数据库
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
        except Exception as e:
            logger.error(f"保存任务失败: {e}")
            session.rollback()
            return jsonify({
                'success': False,
                'error': f'Failed to create task: {str(e)}'
            }), 500
        finally:
            session.close()
        
        # 启动异步任务
        from backend.api.video import start_task_async
        
        options = {
            'whisper_model': whisper_model,
            'callback_url': callback_url
        }
        
        start_task_async(task_id, youtube_url, options)
        
        return jsonify({
            'success': True,
            'task_id': task_id,
            'status': 'pending',
            'message': 'Task created successfully',
            'poll_url': f'/api/n8n/task_status/{task_id}'
        }), 201
        
    except Exception as e:
        logger.error(f"[n8n] 创建任务失败: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@n8n_bp.route('/task_status/<task_id>', methods=['GET'])
def get_task_status(task_id):
    """
    n8n 专用：查询任务状态（标准化格式）
    
    Returns:
        {
            "success": true,
            "task_id": "uuid",
            "status": "pending|downloading|processing|uploading|completed|failed",
            "progress": 0.75,
            "message": "正在上传到 Bilibili...",
            "result": {
                "bvid": "BV...",
                "url": "https://...",
                ...
            },
            "error": null
        }
    """
    try:
        session = Session()
        task = session.query(TaskModel).filter(TaskModel.task_id == task_id).first()
        
        if not task:
            session.close()
            return jsonify({
                'success': False,
                'error': 'Task not found'
            }), 404
        
        # 构建标准化响应
        response = {
            'success': True,
            'task_id': task.task_id,
            'status': task.status,
            'progress': task.progress / 100.0 if task.progress else 0.0,
            'message': task.message,
            'error': task.error
        }
        
        # 如果任务完成，返回结果
        if task.status == 'completed' and task.result_json:
            import json
            response['result'] = json.loads(task.result_json)
        
        session.close()
        
        return jsonify(response)
        
    except Exception as e:
        logger.error(f"[n8n] 查询任务状态失败: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@n8n_bp.route('/batch_process', methods=['POST'])
def batch_process():
    """
    n8n 专用：批量处理多个视频
    
    Body:
        {
            "urls": ["url1", "url2", ...],
            "whisper_model": "base",
            "callback_url": "http://..."
        }
    
    Returns:
        {
            "success": true,
            "tasks": [
                {"task_id": "...", "url": "..."},
                ...
            ],
            "total": 3
        }
    """
    try:
        data = request.get_json()
        
        if not data or 'urls' not in data:
            return jsonify({
                'success': False,
                'error': 'Missing required field: urls'
            }), 400
        
        urls = data['urls']
        if not isinstance(urls, list) or len(urls) == 0:
            return jsonify({
                'success': False,
                'error': 'urls must be a non-empty list'
            }), 400
        
        whisper_model = data.get('whisper_model', 'base')
        callback_url = data.get('callback_url')
        
        tasks = []
        session = Session()
        
        from backend.api.video import start_task_async
        
        for url in urls:
            task_id = str(uuid.uuid4())
            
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
                
                # 启动异步任务
                options = {
                    'whisper_model': whisper_model,
                    'callback_url': callback_url
                }
                start_task_async(task_id, url, options)
                
                tasks.append({
                    'task_id': task_id,
                    'url': url
                })
                
                logger.info(f"[n8n] 批量任务已创建: {task_id} - {url}")
                
            except Exception as e:
                logger.error(f"创建任务失败: {e}")
                session.rollback()
        
        session.close()
        
        return jsonify({
            'success': True,
            'tasks': tasks,
            'total': len(tasks),
            'message': f'Created {len(tasks)} tasks successfully'
        }), 201
        
    except Exception as e:
        logger.error(f"[n8n] 批量处理失败: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@n8n_bp.route('/health', methods=['GET'])
def health():
    """
    n8n 专用：健康检查
    
    Returns:
        {
            "status": "ok",
            "api_version": "1.0",
            "services": {
                "database": "ok",
                "bilibili": "ok"
            }
        }
    """
    try:
        config = get_config()
        
        # 检查数据库
        session = Session()
        try:
            session.execute('SELECT 1')
            db_status = 'ok'
        except:
            db_status = 'error'
        finally:
            session.close()
        
        # 检查 Bilibili 凭证
        from uploader import BilibiliUploader
        try:
            credentials = config.get_bilibili_credentials()
            uploader = BilibiliUploader(credentials)
            bilibili_status = 'ok' if uploader.verify_credentials() else 'invalid_credentials'
        except:
            bilibili_status = 'error'
        
        return jsonify({
            'status': 'ok',
            'api_version': '1.0',
            'services': {
                'database': db_status,
                'bilibili': bilibili_status
            }
        })
        
    except Exception as e:
        logger.error(f"健康检查失败: {e}")
        return jsonify({
            'status': 'error',
            'error': str(e)
        }), 500
