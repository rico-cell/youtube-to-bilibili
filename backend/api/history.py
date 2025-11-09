"""
历史记录API
管理视频处理历史
"""

from flask import Blueprint, request, jsonify
from loguru import logger
import sys
import os

# 添加父目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.models.database import get_db_session, VideoRecord

history_bp = Blueprint('history', __name__)


@history_bp.route('/', methods=['GET'])
def get_history():
    """
    获取历史记录列表
    
    Query Parameters:
        page: 页码（默认1）
        per_page: 每页数量（默认20）
        status: 过滤状态 (completed, failed, all)
    
    Returns:
        {
            "records": [...],
            "total": 100,
            "page": 1,
            "per_page": 20
        }
    """
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        status_filter = request.args.get('status', 'all')
        
        # 限制每页数量
        per_page = min(per_page, 100)
        
        session = get_db_session()
        
        # 构建查询
        query = session.query(VideoRecord)
        
        if status_filter != 'all':
            query = query.filter(VideoRecord.status == status_filter)
        
        # 按创建时间倒序
        query = query.order_by(VideoRecord.created_at.desc())
        
        # 分页
        total = query.count()
        records = query.offset((page - 1) * per_page).limit(per_page).all()
        
        # 转换为字典
        records_data = []
        for record in records:
            records_data.append({
                'id': record.id,
                'youtube_id': record.youtube_id,
                'youtube_url': record.youtube_url,
                'bilibili_bvid': record.bilibili_bvid,
                'title': record.title,
                'status': record.status,
                'error_message': record.error_message,
                'created_at': record.created_at.isoformat() if record.created_at else None,
                'completed_at': record.completed_at.isoformat() if record.completed_at else None
            })
        
        session.close()
        
        return jsonify({
            'records': records_data,
            'total': total,
            'page': page,
            'per_page': per_page
        })
        
    except Exception as e:
        logger.error(f"获取历史记录失败: {e}")
        return jsonify({'error': str(e)}), 500


@history_bp.route('/<int:record_id>', methods=['GET'])
def get_record(record_id):
    """
    获取单条历史记录详情
    
    Args:
        record_id: 记录ID
    
    Returns:
        {
            "record": {...}
        }
    """
    try:
        session = get_db_session()
        record = session.query(VideoRecord).filter(VideoRecord.id == record_id).first()
        
        if not record:
            session.close()
            return jsonify({'error': 'Record not found'}), 404
        
        record_data = {
            'id': record.id,
            'youtube_id': record.youtube_id,
            'youtube_url': record.youtube_url,
            'bilibili_bvid': record.bilibili_bvid,
            'bilibili_aid': record.bilibili_aid,
            'title': record.title,
            'duration': record.duration,
            'file_size': record.file_size,
            'status': record.status,
            'error_message': record.error_message,
            'video_path': record.video_path,
            'thumbnail_path': record.thumbnail_path,
            'subtitle_path': record.subtitle_path,
            'created_at': record.created_at.isoformat() if record.created_at else None,
            'completed_at': record.completed_at.isoformat() if record.completed_at else None
        }
        
        session.close()
        
        return jsonify({
            'record': record_data
        })
        
    except Exception as e:
        logger.error(f"获取历史记录详情失败: {e}")
        return jsonify({'error': str(e)}), 500


@history_bp.route('/<int:record_id>', methods=['DELETE'])
def delete_record(record_id):
    """
    删除历史记录
    
    Args:
        record_id: 记录ID
    
    Returns:
        {
            "success": true,
            "message": "Record deleted"
        }
    """
    try:
        session = get_db_session()
        record = session.query(VideoRecord).filter(VideoRecord.id == record_id).first()
        
        if not record:
            session.close()
            return jsonify({'error': 'Record not found'}), 404
        
        session.delete(record)
        session.commit()
        session.close()
        
        logger.info(f"删除历史记录: {record_id}")
        
        return jsonify({
            'success': True,
            'message': 'Record deleted successfully'
        })
        
    except Exception as e:
        logger.error(f"删除历史记录失败: {e}")
        return jsonify({'error': str(e)}), 500


@history_bp.route('/stats', methods=['GET'])
def get_statistics():
    """
    获取统计信息
    
    Returns:
        {
            "total": 100,
            "completed": 80,
            "failed": 5,
            "processing": 15
        }
    """
    try:
        session = get_db_session()
        
        total = session.query(VideoRecord).count()
        completed = session.query(VideoRecord).filter(VideoRecord.status == 'completed').count()
        failed = session.query(VideoRecord).filter(VideoRecord.status == 'failed').count()
        processing = total - completed - failed
        
        session.close()
        
        return jsonify({
            'total': total,
            'completed': completed,
            'failed': failed,
            'processing': processing,
            'success_rate': round(completed / total * 100, 1) if total > 0 else 0
        })
        
    except Exception as e:
        logger.error(f"获取统计信息失败: {e}")
        return jsonify({'error': str(e)}), 500


@history_bp.route('/search', methods=['GET'])
def search_records():
    """
    搜索历史记录
    
    Query Parameters:
        q: 搜索关键词
        page: 页码
        per_page: 每页数量
    
    Returns:
        {
            "records": [...],
            "total": 10
        }
    """
    try:
        query_text = request.args.get('q', '').strip()
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        
        if not query_text:
            return jsonify({'error': 'Missing search query'}), 400
        
        per_page = min(per_page, 100)
        
        session = get_db_session()
        
        # 搜索标题、YouTube ID或BV号
        query = session.query(VideoRecord).filter(
            (VideoRecord.title.like(f'%{query_text}%')) |
            (VideoRecord.youtube_id.like(f'%{query_text}%')) |
            (VideoRecord.bilibili_bvid.like(f'%{query_text}%'))
        )
        
        total = query.count()
        records = query.order_by(VideoRecord.created_at.desc()).offset((page - 1) * per_page).limit(per_page).all()
        
        records_data = []
        for record in records:
            records_data.append({
                'id': record.id,
                'youtube_id': record.youtube_id,
                'bilibili_bvid': record.bilibili_bvid,
                'title': record.title,
                'status': record.status,
                'created_at': record.created_at.isoformat() if record.created_at else None
            })
        
        session.close()
        
        return jsonify({
            'records': records_data,
            'total': total,
            'page': page,
            'per_page': per_page
        })
        
    except Exception as e:
        logger.error(f"搜索历史记录失败: {e}")
        return jsonify({'error': str(e)}), 500

