"""
工具函数模块
提供日志、配置加载、文件处理等通用功能
"""

import json
import os
import sys
from pathlib import Path
from typing import Dict, Any, Optional
from loguru import logger
import hashlib
from datetime import datetime


class Config:
    """配置管理类"""
    
    def __init__(self, config_path: str = "config.json"):
        """
        初始化配置管理器
        
        Args:
            config_path: 配置文件路径
        """
        self.config_path = config_path
        self.config: Dict[str, Any] = {}
        self.load()
    
    def load(self) -> None:
        """加载配置文件"""
        if not os.path.exists(self.config_path):
            logger.warning(f"配置文件 {self.config_path} 不存在，尝试从模板创建...")
            if os.path.exists("config.example.json"):
                self._copy_from_template()
            else:
                logger.error("未找到配置模板文件 config.example.json")
                raise FileNotFoundError("配置文件和模板文件都不存在")
        
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                self.config = json.load(f)
            logger.info(f"成功加载配置文件: {self.config_path}")
            self._validate()
        except json.JSONDecodeError as e:
            logger.error(f"配置文件 JSON 格式错误: {e}")
            raise
        except Exception as e:
            logger.error(f"加载配置文件失败: {e}")
            raise
    
    def _copy_from_template(self) -> None:
        """从模板复制配置文件"""
        import shutil
        shutil.copy("config.example.json", self.config_path)
        logger.info(f"已从模板创建配置文件: {self.config_path}")
        logger.warning("请编辑配置文件填入 Bilibili 凭证后再运行程序")
    
    def _validate(self) -> None:
        """验证配置完整性"""
        required_sections = ["bilibili", "download", "metadata"]
        for section in required_sections:
            if section not in self.config:
                raise ValueError(f"配置文件缺少必需的部分: {section}")
        
        # 检查 Bilibili 凭证是否已填写
        bilibili = self.config.get("bilibili", {})
        if not bilibili.get("sessdata") or not bilibili.get("bili_jct"):
            logger.warning("Bilibili 凭证未配置，上传功能将不可用")
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置项
        
        Args:
            key: 配置键，支持点号分隔的嵌套键，如 "bilibili.sessdata"
            default: 默认值
            
        Returns:
            配置值
        """
        keys = key.split('.')
        value = self.config
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
            if value is None:
                return default
        return value
    
    def set(self, key: str, value: Any) -> None:
        """
        设置配置项
        
        Args:
            key: 配置键
            value: 配置值
        """
        keys = key.split('.')
        config = self.config
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        config[keys[-1]] = value
    
    def save(self) -> None:
        """保存配置到文件"""
        try:
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
            logger.info(f"配置已保存到: {self.config_path}")
        except Exception as e:
            logger.error(f"保存配置文件失败: {e}")
            raise
    
    def get_bilibili_credentials(self) -> Dict[str, str]:
        """
        获取 Bilibili 凭证
        
        Returns:
            包含凭证的字典
        """
        return {
            'sessdata': self.get('bilibili.sessdata', ''),
            'bili_jct': self.get('bilibili.bili_jct', ''),
            'buvid3': self.get('bilibili.buvid3', ''),
            'dedeuserid': self.get('bilibili.dedeuserid', ''),
            'ac_time_value': self.get('bilibili.ac_time_value', '')
        }


def setup_logger(config: Config) -> None:
    """
    配置日志系统
    
    Args:
        config: 配置对象
    """
    # 移除默认 handler
    logger.remove()
    
    # 获取日志配置
    log_level = config.get('logging.level', 'INFO')
    log_file = config.get('logging.file', './logs/app.log')
    max_size = config.get('logging.max_size_mb', 10) * 1024 * 1024
    backup_count = config.get('logging.backup_count', 5)
    
    # 确保日志目录存在
    log_dir = os.path.dirname(log_file)
    if log_dir and not os.path.exists(log_dir):
        os.makedirs(log_dir)
    
    # 控制台输出
    logger.add(
        sys.stderr,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        level=log_level,
        colorize=True
    )
    
    # 文件输出
    logger.add(
        log_file,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
        level=log_level,
        rotation=max_size,
        retention=backup_count,
        encoding='utf-8'
    )
    
    logger.info("日志系统初始化完成")


def ensure_dir(directory: str) -> None:
    """
    确保目录存在，不存在则创建
    
    Args:
        directory: 目录路径
    """
    if not os.path.exists(directory):
        os.makedirs(directory)
        logger.debug(f"创建目录: {directory}")


def get_file_hash(file_path: str, algorithm: str = 'md5') -> str:
    """
    计算文件哈希值
    
    Args:
        file_path: 文件路径
        algorithm: 哈希算法 (md5, sha1, sha256)
        
    Returns:
        哈希值字符串
    """
    hash_obj = hashlib.new(algorithm)
    with open(file_path, 'rb') as f:
        for chunk in iter(lambda: f.read(4096), b''):
            hash_obj.update(chunk)
    return hash_obj.hexdigest()


def format_size(size_bytes: int) -> str:
    """
    格式化文件大小
    
    Args:
        size_bytes: 字节数
        
    Returns:
        格式化后的字符串，如 "1.23 GB"
    """
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} PB"


def format_duration(seconds: int) -> str:
    """
    格式化时长
    
    Args:
        seconds: 秒数
        
    Returns:
        格式化后的字符串，如 "1:23:45"
    """
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    else:
        return f"{minutes}:{secs:02d}"


def sanitize_filename(filename: str, max_length: int = 200) -> str:
    """
    清理文件名，移除非法字符
    
    Args:
        filename: 原始文件名
        max_length: 最大长度
        
    Returns:
        清理后的文件名
    """
    # Windows 非法字符
    illegal_chars = '<>:"/\\|?*'
    for char in illegal_chars:
        filename = filename.replace(char, '_')
    
    # 移除控制字符
    filename = ''.join(char for char in filename if ord(char) >= 32)
    
    # 限制长度
    if len(filename) > max_length:
        name, ext = os.path.splitext(filename)
        filename = name[:max_length - len(ext)] + ext
    
    return filename.strip()


def load_url_list(file_path: str) -> list[str]:
    """
    从文件加载 URL 列表
    
    Args:
        file_path: 文件路径
        
    Returns:
        URL 列表
    """
    urls = []
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    urls.append(line)
        logger.info(f"从 {file_path} 加载了 {len(urls)} 个 URL")
        return urls
    except Exception as e:
        logger.error(f"加载 URL 列表失败: {e}")
        raise


def save_processed_videos(video_ids: list[str], file_path: str = "processed_videos.txt") -> None:
    """
    保存已处理的视频 ID
    
    Args:
        video_ids: 视频 ID 列表
        file_path: 文件路径
    """
    try:
        with open(file_path, 'a', encoding='utf-8') as f:
            for vid in video_ids:
                f.write(f"{vid}\n")
        logger.debug(f"保存了 {len(video_ids)} 个已处理视频 ID")
    except Exception as e:
        logger.error(f"保存已处理视频 ID 失败: {e}")


def load_processed_videos(file_path: str = "processed_videos.txt") -> set[str]:
    """
    加载已处理的视频 ID
    
    Args:
        file_path: 文件路径
        
    Returns:
        视频 ID 集合
    """
    processed = set()
    if os.path.exists(file_path):
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line:
                        processed.add(line)
            logger.debug(f"加载了 {len(processed)} 个已处理视频 ID")
        except Exception as e:
            logger.error(f"加载已处理视频 ID 失败: {e}")
    return processed


def retry_on_failure(max_attempts: int = 3, delay: int = 5):
    """
    装饰器：失败时自动重试
    
    Args:
        max_attempts: 最大尝试次数
        delay: 重试延迟（秒）
    """
    import time
    from functools import wraps
    
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt < max_attempts:
                        logger.warning(f"{func.__name__} 失败 (尝试 {attempt}/{max_attempts}): {e}")
                        logger.info(f"{delay} 秒后重试...")
                        time.sleep(delay)
                    else:
                        logger.error(f"{func.__name__} 失败，已达到最大重试次数")
            raise last_exception
        return wrapper
    return decorator


# 全局配置实例
_global_config: Optional[Config] = None


def get_config(config_path: str = "config.json") -> Config:
    """
    获取全局配置实例（单例模式）
    
    Args:
        config_path: 配置文件路径
        
    Returns:
        配置对象
    """
    global _global_config
    if _global_config is None:
        _global_config = Config(config_path)
        setup_logger(_global_config)
    return _global_config


# ==================== 性能监控功能 ====================

def performance_monitor(log_args: bool = False, log_result: bool = False):
    """
    性能监控装饰器 - 记录函数执行时间和资源使用
    
    Args:
        log_args: 是否记录函数参数
        log_result: 是否记录返回结果
    
    Usage:
        @performance_monitor(log_args=True)
        def my_function(arg1, arg2):
            pass
    """
    import time
    from functools import wraps
    
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            func_name = f"{func.__module__}.{func.__name__}"
            
            # 记录开始
            if log_args:
                logger.debug(f"[性能] {func_name} 开始执行 - 参数: args={args[:2]}{'...' if len(args) > 2 else ''}, kwargs={kwargs}")
            else:
                logger.debug(f"[性能] {func_name} 开始执行")
            
            start_time = time.time()
            start_memory = _get_memory_usage()
            
            try:
                # 执行函数
                result = func(*args, **kwargs)
                
                # 记录结束
                end_time = time.time()
                end_memory = _get_memory_usage()
                elapsed = end_time - start_time
                memory_delta = end_memory - start_memory
                
                logger.info(
                    f"[性能] {func_name} 完成 - "
                    f"耗时: {elapsed:.2f}秒, "
                    f"内存变化: {memory_delta:+.1f}MB"
                )
                
                if log_result and result is not None:
                    result_str = str(result)[:100]
                    logger.debug(f"[性能] 返回结果: {result_str}{'...' if len(str(result)) > 100 else ''}")
                
                return result
                
            except Exception as e:
                end_time = time.time()
                elapsed = end_time - start_time
                logger.error(f"[性能] {func_name} 失败 - 耗时: {elapsed:.2f}秒, 错误: {e}")
                raise
        
        return wrapper
    return decorator


def _get_memory_usage() -> float:
    """
    获取当前进程内存使用（MB）
    
    Returns:
        内存使用量（MB）
    """
    try:
        import psutil
        process = psutil.Process()
        memory_mb = process.memory_info().rss / (1024 * 1024)
        return memory_mb
    except ImportError:
        return 0.0


class GPUMonitor:
    """GPU使用率监控器"""
    
    def __init__(self):
        """初始化GPU监控器"""
        self.available = False
        self.pynvml = None
        
        try:
            try:
                # 优先使用nvidia-ml-py
                import pynvml as nvml
            except:
                # 如果不可用，尝试nvidia_smi
                import nvidia_smi as nvml
            
            self.pynvml = nvml
            nvml.nvmlInit()
            self.available = True
            self.device_count = nvml.nvmlDeviceGetCount()
            logger.info(f"GPU监控器初始化成功 - 检测到 {self.device_count} 个GPU")
        except Exception as e:
            logger.warning(f"GPU监控器初始化失败: {e}")
            self.available = False
    
    def get_gpu_info(self, device_id: int = 0) -> Dict[str, Any]:
        """
        获取GPU信息
        
        Args:
            device_id: GPU设备ID
            
        Returns:
            GPU信息字典
        """
        if not self.available:
            return {}
        
        try:
            handle = self.pynvml.nvmlDeviceGetHandleByIndex(device_id)
            
            # 基本信息
            name = self.pynvml.nvmlDeviceGetName(handle)
            if isinstance(name, bytes):
                name = name.decode('utf-8')
            
            # 内存信息
            mem_info = self.pynvml.nvmlDeviceGetMemoryInfo(handle)
            mem_total = mem_info.total / (1024 ** 3)  # GB
            mem_used = mem_info.used / (1024 ** 3)
            mem_free = mem_info.free / (1024 ** 3)
            mem_percent = (mem_used / mem_total) * 100
            
            # GPU使用率
            utilization = self.pynvml.nvmlDeviceGetUtilizationRates(handle)
            gpu_percent = utilization.gpu
            
            # 温度
            temperature = self.pynvml.nvmlDeviceGetTemperature(handle, 0)
            
            # 功耗
            try:
                power_usage = self.pynvml.nvmlDeviceGetPowerUsage(handle) / 1000  # W
                power_limit = self.pynvml.nvmlDeviceGetPowerManagementLimit(handle) / 1000
            except:
                power_usage = 0
                power_limit = 0
            
            return {
                'name': name,
                'memory_total_gb': round(mem_total, 2),
                'memory_used_gb': round(mem_used, 2),
                'memory_free_gb': round(mem_free, 2),
                'memory_percent': round(mem_percent, 1),
                'gpu_utilization_percent': gpu_percent,
                'temperature_celsius': temperature,
                'power_usage_watts': round(power_usage, 1),
                'power_limit_watts': round(power_limit, 1)
            }
        except Exception as e:
            logger.error(f"获取GPU信息失败: {e}")
            return {}
    
    def log_gpu_status(self, device_id: int = 0):
        """
        记录GPU状态到日志
        
        Args:
            device_id: GPU设备ID
        """
        info = self.get_gpu_info(device_id)
        if info:
            logger.info(f"[GPU状态] {info['name']}")
            logger.info(f"  显存: {info['memory_used_gb']:.2f}GB / {info['memory_total_gb']:.2f}GB ({info['memory_percent']:.1f}%)")
            logger.info(f"  使用率: {info['gpu_utilization_percent']}%")
            logger.info(f"  温度: {info['temperature_celsius']}°C")
            if info['power_usage_watts'] > 0:
                logger.info(f"  功耗: {info['power_usage_watts']}W / {info['power_limit_watts']}W")
    
    def check_available_memory(self, required_gb: float = 2.0, device_id: int = 0) -> bool:
        """
        检查GPU可用显存是否足够
        
        Args:
            required_gb: 需要的显存（GB）
            device_id: GPU设备ID
            
        Returns:
            是否有足够显存
        """
        info = self.get_gpu_info(device_id)
        if not info:
            return False
        
        available = info['memory_free_gb'] >= required_gb
        if not available:
            logger.warning(
                f"GPU显存不足 - 需要: {required_gb}GB, "
                f"可用: {info['memory_free_gb']}GB"
            )
        return available
    
    def wait_for_memory(self, required_gb: float = 2.0, device_id: int = 0, 
                       max_wait_seconds: int = 300, check_interval: int = 5):
        """
        等待GPU有足够显存
        
        Args:
            required_gb: 需要的显存（GB）
            device_id: GPU设备ID
            max_wait_seconds: 最大等待时间（秒）
            check_interval: 检查间隔（秒）
        """
        import time
        
        start_time = time.time()
        while time.time() - start_time < max_wait_seconds:
            if self.check_available_memory(required_gb, device_id):
                return True
            
            logger.info(f"等待GPU显存释放... ({int(time.time() - start_time)}秒)")
            time.sleep(check_interval)
        
        raise TimeoutError(f"等待GPU显存超时（{max_wait_seconds}秒）")
    
    def __del__(self):
        """清理资源"""
        if self.available and self.pynvml:
            try:
                self.pynvml.nvmlShutdown()
            except:
                pass


# 全局GPU监控器实例
_gpu_monitor: Optional[GPUMonitor] = None


def get_gpu_monitor() -> GPUMonitor:
    """
    获取全局GPU监控器实例（单例模式）
    
    Returns:
        GPU监控器对象
    """
    global _gpu_monitor
    if _gpu_monitor is None:
        _gpu_monitor = GPUMonitor()
    return _gpu_monitor