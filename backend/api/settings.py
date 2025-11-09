"""
设置API
管理系统配置
"""

from flask import Blueprint, request, jsonify
from loguru import logger
import sys
import os

# 添加父目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from utils import get_config

settings_bp = Blueprint('settings', __name__)


@settings_bp.route('/', methods=['GET'])
def get_settings():
    """
    获取当前配置
    
    Returns:
        {
            "config": {...}
        }
    """
    try:
        config = get_config()
        
        # 过滤敏感信息（凭证等）
        safe_config = {
            'download': config.get('download', {}),
            'upload': config.get('upload', {}),
            'metadata': config.get('metadata', {}),
            'proxy': {
                'enabled': config.get('proxy.enabled', False),
                'http': config.get('proxy.http', ''),
                'https': config.get('proxy.https', '')
            },
            'gpu': config.get('gpu', {}),
            'web': config.get('web', {}),
            'deduplication': config.get('deduplication', {}),
            'content_filter': config.get('content_filter', {}),
            'ai_optimization': {
                'enabled': config.get('ai_optimization.enabled', False),
                'provider': config.get('ai_optimization.provider', 'openai'),
                'optimize_title': config.get('ai_optimization.optimize_title', False),
                'optimize_cover': config.get('ai_optimization.optimize_cover', False),
                'optimize_tags': config.get('ai_optimization.optimize_tags', False)
            }
        }
        
        return jsonify({
            'config': safe_config
        })
        
    except Exception as e:
        logger.error(f"获取设置失败: {e}")
        return jsonify({'error': str(e)}), 500


@settings_bp.route('/', methods=['PUT'])
def update_settings():
    """
    更新配置
    
    Body:
        {
            "section": "download",
            "key": "quality",
            "value": "1080p"
        }
    
    Returns:
        {
            "success": true,
            "message": "Settings updated"
        }
    """
    try:
        data = request.get_json()
        
        if not data or 'section' not in data or 'key' not in data:
            return jsonify({'error': 'Missing required fields: section, key'}), 400
        
        section = data['section']
        key = data['key']
        value = data.get('value')
        
        config = get_config()
        
        # 构建完整的配置键
        config_key = f"{section}.{key}"
        
        # 更新配置
        config.set(config_key, value)
        config.save()
        
        logger.info(f"更新配置: {config_key} = {value}")
        
        return jsonify({
            'success': True,
            'message': 'Settings updated successfully'
        })
        
    except Exception as e:
        logger.error(f"更新设置失败: {e}")
        return jsonify({'error': str(e)}), 500


@settings_bp.route('/proxy', methods=['PUT'])
def update_proxy():
    """
    更新代理设置
    
    Body:
        {
            "enabled": true,
            "http": "http://127.0.0.1:7890",
            "https": "http://127.0.0.1:7890"
        }
    
    Returns:
        {
            "success": true
        }
    """
    try:
        data = request.get_json()
        
        config = get_config()
        
        if 'enabled' in data:
            config.set('proxy.enabled', data['enabled'])
        if 'http' in data:
            config.set('proxy.http', data['http'])
        if 'https' in data:
            config.set('proxy.https', data['https'])
        
        config.save()
        
        logger.info("代理设置已更新")
        
        return jsonify({
            'success': True,
            'message': 'Proxy settings updated'
        })
        
    except Exception as e:
        logger.error(f"更新代理设置失败: {e}")
        return jsonify({'error': str(e)}), 500


@settings_bp.route('/gpu', methods=['GET'])
def get_gpu_info():
    """
    获取GPU信息
    
    Returns:
        {
            "available": true,
            "info": {...}
        }
    """
    try:
        from utils import get_gpu_monitor
        
        gpu_monitor = get_gpu_monitor()
        
        if not gpu_monitor.available:
            return jsonify({
                'available': False,
                'message': 'GPU monitoring not available'
            })
        
        gpu_info = gpu_monitor.get_gpu_info()
        
        return jsonify({
            'available': True,
            'info': gpu_info
        })
        
    except Exception as e:
        logger.error(f"获取GPU信息失败: {e}")
        return jsonify({'error': str(e)}), 500


@settings_bp.route('/test-connection', methods=['POST'])
def test_connection():
    """
    测试YouTube连接
    
    Body:
        {
            "url": "https://www.youtube.com/watch?v=xxx"
        }
    
    Returns:
        {
            "success": true,
            "reachable": true
        }
    """
    try:
        data = request.get_json()
        
        if not data or 'url' not in data:
            return jsonify({'error': 'Missing required field: url'}), 400
        
        url = data['url']
        
        # 尝试获取视频信息
        from downloader import YouTubeDownloader
        config = get_config()
        
        proxy = None
        if config.get('proxy.enabled'):
            proxy = config.get('proxy.http')
        
        downloader = YouTubeDownloader(output_dir='./temp', proxy=proxy)
        
        try:
            info = downloader.get_video_info(url)
            return jsonify({
                'success': True,
                'reachable': True,
                'title': info.get('title', 'Unknown')
            })
        except Exception as e:
            return jsonify({
                'success': False,
                'reachable': False,
                'error': str(e)
            })
        
    except Exception as e:
        logger.error(f"测试连接失败: {e}")
        return jsonify({'error': str(e)}), 500

