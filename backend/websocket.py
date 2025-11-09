"""
WebSocket实时进度推送
使用Flask-SocketIO实现实时通信
"""

from flask_socketio import SocketIO, emit, join_room, leave_room
from loguru import logger


def setup_socketio_handlers(socketio: SocketIO):
    """
    设置WebSocket事件处理器
    
    Args:
        socketio: SocketIO实例
    """
    
    @socketio.on('connect')
    def handle_connect():
        """客户端连接"""
        logger.info(f"WebSocket客户端已连接")
        emit('connected', {'message': 'Connected to server'})
    
    @socketio.on('disconnect')
    def handle_disconnect():
        """客户端断开"""
        logger.info(f"WebSocket客户端已断开")
    
    @socketio.on('subscribe')
    def handle_subscribe(data):
        """
        订阅任务进度
        
        Args:
            data: {'task_id': 'xxx'}
        """
        task_id = data.get('task_id')
        if task_id:
            join_room(task_id)
            logger.info(f"客户端订阅任务: {task_id}")
            emit('subscribed', {'task_id': task_id})
        else:
            emit('error', {'message': 'Missing task_id'})
    
    @socketio.on('unsubscribe')
    def handle_unsubscribe(data):
        """
        取消订阅任务进度
        
        Args:
            data: {'task_id': 'xxx'}
        """
        task_id = data.get('task_id')
        if task_id:
            leave_room(task_id)
            logger.info(f"客户端取消订阅任务: {task_id}")
            emit('unsubscribed', {'task_id': task_id})
    
    @socketio.on('ping')
    def handle_ping():
        """心跳"""
        emit('pong', {'timestamp': int(time.time())})
    
    logger.info("WebSocket处理器已设置")


def broadcast_progress(socketio: SocketIO, task_id: str, progress: float, status: str, message: str = None):
    """
    广播任务进度
    
    Args:
        socketio: SocketIO实例
        task_id: 任务ID
        progress: 进度（0.0-1.0）
        status: 状态
        message: 消息
    """
    data = {
        'task_id': task_id,
        'progress': progress,
        'status': status
    }
    
    if message:
        data['message'] = message
    
    # 更新数据库
    try:
        from backend.models.database import Session, Task
        from datetime import datetime
        
        session = Session()
        db_task = session.query(Task).filter(Task.task_id == task_id).first()
        
        if db_task:
            db_task.status = status
            db_task.progress = int(progress * 100)  # 转换为0-100
            if message:
                db_task.message = message
            db_task.updated_at = datetime.utcnow()
            session.commit()
        
        session.close()
    except Exception as e:
        logger.error(f"更新任务进度到数据库失败: {e}")
    
    # 发送到特定房间（订阅了该任务的客户端）
    socketio.emit('progress', data, room=task_id)
    
    # 同时广播到所有客户端（确保消息送达）
    socketio.emit('progress', data)
    
    logger.debug(f"广播进度: {task_id[:8]} - {progress*100:.0f}% - {status}")


def broadcast_error(socketio: SocketIO, task_id: str, error: str):
    """
    广播错误信息
    
    Args:
        socketio: SocketIO实例
        task_id: 任务ID
        error: 错误信息
    """
    data = {
        'task_id': task_id,
        'error': error
    }
    
    # 更新数据库
    try:
        from backend.models.database import Session, Task
        from datetime import datetime
        
        session = Session()
        db_task = session.query(Task).filter(Task.task_id == task_id).first()
        
        if db_task:
            db_task.status = 'failed'
            db_task.error = error
            db_task.message = f'错误: {error}'
            db_task.completed_at = datetime.utcnow()
            db_task.updated_at = datetime.utcnow()
            session.commit()
        
        session.close()
    except Exception as e:
        logger.error(f"更新任务错误到数据库失败: {e}")
    
    # 发送到特定房间
    socketio.emit('error', data, room=task_id)
    
    # 同时广播到所有客户端
    socketio.emit('error', data)
    
    logger.error(f"广播错误: {task_id[:8]} - {error[:100]}")


def broadcast_complete(socketio: SocketIO, task_id: str, result: dict):
    """
    广播任务完成
    
    Args:
        socketio: SocketIO实例
        task_id: 任务ID
        result: 结果数据
    """
    data = {
        'task_id': task_id,
        'result': result
    }
    
    # 更新数据库
    try:
        from backend.models.database import Session, Task
        from datetime import datetime
        import json
        
        session = Session()
        db_task = session.query(Task).filter(Task.task_id == task_id).first()
        
        if db_task:
            db_task.status = 'completed'
            db_task.progress = 100
            db_task.message = f'完成！BV号: {result.get("bvid", "N/A")}'
            db_task.result_json = json.dumps(result, ensure_ascii=False)
            db_task.completed_at = datetime.utcnow()
            db_task.updated_at = datetime.utcnow()
            session.commit()
        
        session.close()
    except Exception as e:
        logger.error(f"更新任务完成到数据库失败: {e}")
    
    # 发送到特定房间
    socketio.emit('completed', data, room=task_id)
    
    # 同时广播到所有客户端
    socketio.emit('completed', data)
    
    logger.info(f"广播完成: {task_id[:8]} - BV号: {result.get('bvid', 'N/A')}")


# 导入time模块
import time

