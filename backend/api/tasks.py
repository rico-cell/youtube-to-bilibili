"""
任务管理API
提供任务的增删改查功能
"""

from flask import Blueprint, request, jsonify
from loguru import logger
import json
from datetime import datetime

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.models.database import Session, Task

tasks_bp = Blueprint('tasks', __name__)


@tasks_bp.route('/', methods=['GET'])
def get_all_tasks():
    """
    获取所有任务
    
    Query Params:
        status: 可选，筛选特定状态的任务
        limit: 可选，限制返回数量（默认100）
    
    Returns:
        {
            "tasks": [...],
            "total": 10
        }
    """
    try:
        session = Session()
        
        # 获取查询参数
        status = request.args.get('status')
        limit = int(request.args.get('limit', 100))
        
        # 构建查询
        query = session.query(Task)
        
        if status:
            query = query.filter(Task.status == status)
        
        # 按创建时间倒序排列
        query = query.order_by(Task.created_at.desc())
        
        # 限制数量
        tasks = query.limit(limit).all()
        
        # 转换为字典格式
        task_list = [task.to_dict() for task in tasks]
        
        session.close()
        
        return jsonify({
            'success': True,
            'tasks': task_list,
            'total': len(task_list)
        })
        
    except Exception as e:
        logger.error(f"获取任务列表失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@tasks_bp.route('/<task_id>', methods=['GET'])
def get_task(task_id):
    """
    获取单个任务详情
    
    Args:
        task_id: 任务ID
    
    Returns:
        {
            "success": true,
            "task": {...}
        }
    """
    try:
        session = Session()
        task = session.query(Task).filter(Task.task_id == task_id).first()
        
        if not task:
            session.close()
            return jsonify({'success': False, 'error': 'Task not found'}), 404
        
        task_dict = task.to_dict()
        session.close()
        
        return jsonify({
            'success': True,
            'task': task_dict
        })
        
    except Exception as e:
        logger.error(f"获取任务详情失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@tasks_bp.route('/', methods=['POST'])
def create_task():
    """
    创建新任务
    
    Body:
        {
            "task_id": "uuid",
            "youtube_url": "https://...",
            "status": "pending",
            "message": "初始化..."
        }
    
    Returns:
        {
            "success": true,
            "task_id": "uuid"
        }
    """
    try:
        data = request.get_json()
        
        if not data or 'task_id' not in data or 'youtube_url' not in data:
            return jsonify({'success': False, 'error': 'Missing required fields'}), 400
        
        session = Session()
        
        # 检查任务是否已存在
        existing_task = session.query(Task).filter(Task.task_id == data['task_id']).first()
        if existing_task:
            session.close()
            return jsonify({'success': False, 'error': 'Task already exists'}), 409
        
        # 创建新任务
        task = Task(
            task_id=data['task_id'],
            youtube_url=data['youtube_url'],
            status=data.get('status', 'pending'),
            progress=0,
            message=data.get('message', '初始化...')
        )
        
        session.add(task)
        session.commit()
        session.close()
        
        logger.info(f"任务已保存到数据库: {data['task_id']}")
        
        return jsonify({
            'success': True,
            'task_id': data['task_id']
        }), 201
        
    except Exception as e:
        logger.error(f"创建任务失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@tasks_bp.route('/<task_id>', methods=['PUT'])
def update_task(task_id):
    """
    更新任务状态
    
    Body:
        {
            "status": "downloading",
            "progress": 0.5,
            "message": "下载中..."
        }
    
    Returns:
        {
            "success": true
        }
    """
    try:
        data = request.get_json()
        
        session = Session()
        task = session.query(Task).filter(Task.task_id == task_id).first()
        
        if not task:
            session.close()
            return jsonify({'success': False, 'error': 'Task not found'}), 404
        
        # 更新字段
        if 'status' in data:
            task.status = data['status']
        
        if 'progress' in data:
            # 前端传来的是0-1的浮点数，转换为0-100的整数
            progress_float = float(data['progress'])
            task.progress = int(progress_float * 100)
        
        if 'message' in data:
            task.message = data['message']
        
        if 'error' in data:
            task.error = data['error']
        
        if 'result' in data:
            task.result_json = json.dumps(data['result'], ensure_ascii=False)
        
        # 如果任务完成或失败，设置完成时间
        if data.get('status') in ['completed', 'failed']:
            task.completed_at = datetime.utcnow()
        
        task.updated_at = datetime.utcnow()
        
        session.commit()
        session.close()
        
        return jsonify({'success': True})
        
    except Exception as e:
        logger.error(f"更新任务失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@tasks_bp.route('/<task_id>', methods=['DELETE'])
def delete_task(task_id):
    """
    删除任务
    
    Args:
        task_id: 任务ID
    
    Returns:
        {
            "success": true
        }
    """
    try:
        session = Session()
        task = session.query(Task).filter(Task.task_id == task_id).first()
        
        if not task:
            session.close()
            return jsonify({'success': False, 'error': 'Task not found'}), 404
        
        session.delete(task)
        session.commit()
        session.close()
        
        logger.info(f"任务已删除: {task_id}")
        
        return jsonify({'success': True})
        
    except Exception as e:
        logger.error(f"删除任务失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@tasks_bp.route('/completed', methods=['DELETE'])
def clear_completed_tasks():
    """
    清除所有已完成的任务
    
    Returns:
        {
            "success": true,
            "deleted_count": 5
        }
    """
    try:
        session = Session()
        
        # 删除所有已完成的任务
        deleted_count = session.query(Task).filter(Task.status == 'completed').delete()
        
        session.commit()
        session.close()
        
        logger.info(f"已清除 {deleted_count} 个已完成任务")
        
        return jsonify({
            'success': True,
            'deleted_count': deleted_count
        })
        
    except Exception as e:
        logger.error(f"清除已完成任务失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@tasks_bp.route('/active', methods=['GET'])
def get_active_tasks():
    """
    获取所有活动任务（非完成、非失败）
    
    Returns:
        {
            "tasks": [...],
            "total": 5
        }
    """
    try:
        session = Session()
        
        # 查询所有活动任务
        tasks = session.query(Task).filter(
            Task.status.in_(['pending', 'downloading', 'processing', 'uploading'])
        ).order_by(Task.created_at.desc()).all()
        
        task_list = [task.to_dict() for task in tasks]
        
        session.close()
        
        return jsonify({
            'success': True,
            'tasks': task_list,
            'total': len(task_list)
        })
        
    except Exception as e:
        logger.error(f"获取活动任务失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500







