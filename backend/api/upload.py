"""
上传管理API
管理Bilibili视频上传
"""

from flask import Blueprint, request, jsonify
from loguru import logger
import sys
import os

# 添加父目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from uploader import BilibiliUploader
from metadata_processor import MetadataProcessor
from utils import get_config

upload_bp = Blueprint('upload', __name__)


@upload_bp.route('/bilibili', methods=['POST'])
def upload_to_bilibili():
    """
    上传视频到Bilibili
    
    Body:
        {
            "video_path": "/path/to/video.mp4",
            "title": "视频标题",
            "desc": "视频描述",
            "tags": ["tag1", "tag2"],
            "tid": 171,
            "cover_path": "/path/to/cover.jpg" (可选)
        }
    
    Returns:
        {
            "success": true,
            "bvid": "BV...",
            "aid": 123456
        }
    """
    try:
        data = request.get_json()
        
        # 验证必需字段
        required_fields = ['video_path', 'title']
        for field in required_fields:
            if field not in data:
                return jsonify({'error': f'Missing required field: {field}'}), 400
        
        video_path = data['video_path']
        
        # 检查文件是否存在
        if not os.path.exists(video_path):
            return jsonify({'error': 'Video file not found'}), 404
        
        # 准备元数据
        metadata = {
            'title': data['title'],
            'desc': data.get('desc', ''),
            'tags': data.get('tags', []),
            'tid': data.get('tid', 171),  # 默认电子竞技分区
        }
        
        cover_path = data.get('cover_path')
        
        # 初始化上传器
        config = get_config()
        credentials = config.get_bilibili_credentials()
        uploader = BilibiliUploader(credentials)
        
        # 验证凭证
        if not uploader.verify_credentials():
            return jsonify({'error': 'Bilibili credentials invalid'}), 401
        
        # 上传视频
        logger.info(f"开始上传到Bilibili: {video_path}")
        result = uploader.upload_video(video_path, metadata, cover_path)
        
        logger.success(f"上传成功! BV号: {result.get('bvid')}")
        
        return jsonify({
            'success': True,
            'bvid': result.get('bvid'),
            'aid': result.get('aid'),
            'message': 'Video uploaded successfully'
        })
        
    except Exception as e:
        logger.error(f"上传到Bilibili失败: {e}")
        return jsonify({'error': str(e)}), 500


@upload_bp.route('/verify', methods=['GET'])
def verify_credentials():
    """
    验证Bilibili凭证
    
    Returns:
        {
            "valid": true,
            "username": "...",
            "uid": 123456
        }
    """
    try:
        config = get_config()
        credentials = config.get_bilibili_credentials()
        
        uploader = BilibiliUploader(credentials)
        is_valid = uploader.verify_credentials()
        
        if is_valid:
            return jsonify({
                'valid': True,
                'message': 'Credentials are valid'
            })
        else:
            return jsonify({
                'valid': False,
                'message': 'Credentials are invalid'
            }), 401
        
    except Exception as e:
        logger.error(f"验证凭证失败: {e}")
        return jsonify({'error': str(e)}), 500


@upload_bp.route('/metadata/process', methods=['POST'])
def process_metadata():
    """
    处理YouTube元数据转换为Bilibili格式
    
    Body:
        {
            "youtube_metadata": {
                "title": "...",
                "description": "...",
                ...
            }
        }
    
    Returns:
        {
            "bilibili_metadata": {
                "title": "...",
                "desc": "...",
                "tags": [...],
                "tid": 171
            }
        }
    """
    try:
        data = request.get_json()
        
        if not data or 'youtube_metadata' not in data:
            return jsonify({'error': 'Missing required field: youtube_metadata'}), 400
        
        youtube_metadata = data['youtube_metadata']
        
        config = get_config()
        processor = MetadataProcessor(config.config)
        
        bilibili_metadata = processor.process_metadata(youtube_metadata)
        
        return jsonify({
            'success': True,
            'bilibili_metadata': bilibili_metadata
        })
        
    except Exception as e:
        logger.error(f"处理元数据失败: {e}")
        return jsonify({'error': str(e)}), 500


@upload_bp.route('/platforms', methods=['GET'])
def list_platforms():
    """
    列出支持的平台
    
    Returns:
        {
            "platforms": [
                {
                    "id": "bilibili",
                    "name": "Bilibili",
                    "enabled": true
                },
                ...
            ]
        }
    """
    try:
        config = get_config()
        platforms_config = config.get('platforms', {})
        
        platforms = [
            {
                'id': 'bilibili',
                'name': 'Bilibili',
                'enabled': platforms_config.get('bilibili', {}).get('enabled', True)
            },
            {
                'id': 'douyin',
                'name': '抖音',
                'enabled': platforms_config.get('douyin', {}).get('enabled', False)
            },
            {
                'id': 'xigua',
                'name': '西瓜视频',
                'enabled': platforms_config.get('xigua', {}).get('enabled', False)
            }
        ]
        
        return jsonify({
            'platforms': platforms
        })
        
    except Exception as e:
        logger.error(f"列出平台失败: {e}")
        return jsonify({'error': str(e)}), 500

