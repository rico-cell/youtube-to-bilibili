"""
Flask后端API主应用
提供视频处理、上传、历史记录等RESTful API接口
"""

from flask import Flask, jsonify, request, send_from_directory, send_file
from flask_cors import CORS
from flask_socketio import SocketIO
from loguru import logger
import sys
import os

# 添加父目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils import get_config
from backend.models.database import init_db, get_db_session
from backend.websocket import setup_socketio_handlers

# 获取项目根目录
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRONTEND_DIR = os.path.join(PROJECT_ROOT, 'frontend')

# 创建Flask应用
app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path='')
app.config['SECRET_KEY'] = 'youtube-bilibili-secret-key-2024'
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100MB max file size

# 启用CORS跨域支持
CORS(app, resources={r"/api/*": {"origins": "*"}})

# 创建SocketIO实例（用于实时进度推送）
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# 加载配置
config = get_config()
logger.info("Flask后端API启动中...")


# ==================== 静态文件服务 ====================

@app.route('/')
def index():
    """主页"""
    return send_from_directory(FRONTEND_DIR, 'index.html')


@app.route('/<path:path>')
def serve_static(path):
    """提供静态文件"""
    # 检查是否是API请求
    if path.startswith('api/'):
        return jsonify({'error': 'API endpoint not found'}), 404
    
    # 尝试提供静态文件
    try:
        return send_from_directory(FRONTEND_DIR, path)
    except:
        # 如果文件不存在，返回index.html（用于单页应用路由）
        if not '.' in path:
            return send_from_directory(FRONTEND_DIR, 'index.html')
        return jsonify({'error': 'File not found'}), 404


# ==================== 健康检查接口 ====================

@app.route('/api/health', methods=['GET'])
def health_check():
    """健康检查"""
    return jsonify({
        'status': 'ok',
        'message': 'YouTube to Bilibili API Server is running'
    })


@app.route('/api/status', methods=['GET'])
def system_status():
    """系统状态"""
    from utils import get_gpu_monitor
    
    gpu_monitor = get_gpu_monitor()
    gpu_info = gpu_monitor.get_gpu_info() if gpu_monitor.available else {}
    
    return jsonify({
        'status': 'ok',
        'gpu_available': gpu_monitor.available,
        'gpu_info': gpu_info,
        'config': {
            'max_workers': config.get('download.max_concurrent_downloads', 3),
            'proxy_enabled': config.get('proxy.enabled', False)
        }
    })


# ==================== 注册蓝图 ====================

from backend.api.video import video_bp
from backend.api.upload import upload_bp
from backend.api.history import history_bp
from backend.api.settings import settings_bp
from backend.api.tasks import tasks_bp
from backend.api.n8n import n8n_bp

app.register_blueprint(video_bp, url_prefix='/api/video')
app.register_blueprint(upload_bp, url_prefix='/api/upload')
app.register_blueprint(history_bp, url_prefix='/api/history')
app.register_blueprint(settings_bp, url_prefix='/api/settings')
app.register_blueprint(tasks_bp, url_prefix='/api/tasks')
app.register_blueprint(n8n_bp, url_prefix='/api/n8n')

# 设置WebSocket处理器
setup_socketio_handlers(socketio)


# ==================== 错误处理 ====================

@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Not found', 'message': str(error)}), 404


@app.errorhandler(500)
def internal_error(error):
    logger.error(f"Internal server error: {error}")
    return jsonify({'error': 'Internal server error', 'message': str(error)}), 500


@app.errorhandler(Exception)
def handle_exception(e):
    logger.error(f"Unhandled exception: {e}")
    return jsonify({
        'error': 'Internal server error',
        'message': str(e)
    }), 500


# ==================== 初始化 ====================

def create_app():
    """创建并初始化应用"""
    # 初始化数据库
    init_db()
    logger.success("数据库初始化完成")
    
    return app


# ==================== 启动服务器 ====================

def run_server(host='0.0.0.0', port=5000, debug=False):
    """
    启动Flask服务器
    
    Args:
        host: 监听地址
        port: 监听端口
        debug: 是否启用调试模式
    """
    app = create_app()
    
    logger.info(f"=" * 60)
    logger.info(f"YouTube to Bilibili API Server")
    logger.info(f"Listening on http://{host}:{port}")
    logger.info(f"API文档: http://{host}:{port}/api/health")
    logger.info(f"=" * 60)
    
    # 使用SocketIO运行（支持WebSocket）
    socketio.run(app, host=host, port=port, debug=debug, allow_unsafe_werkzeug=True)


if __name__ == '__main__':
    # 从配置文件读取Web服务器配置
    web_config = config.config.get('web', {})
    host = web_config.get('host', '0.0.0.0')
    port = web_config.get('port', 5000)
    debug = web_config.get('debug', False)
    
    run_server(host=host, port=port, debug=debug)

