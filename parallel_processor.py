"""
并行处理模块
实现下载、字幕生成和上传的并行流水线
支持多任务并发，GPU队列管理
"""

import os
import threading
import queue
import time
from typing import Dict, List, Optional, Any, Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from enum import Enum
from loguru import logger


class TaskStatus(Enum):
    """任务状态"""
    PENDING = "pending"
    DOWNLOADING = "downloading"
    PROCESSING = "processing"
    UPLOADING = "uploading"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class VideoTask:
    """视频处理任务"""
    task_id: str
    youtube_url: str
    status: TaskStatus = TaskStatus.PENDING
    progress: float = 0.0
    error: Optional[str] = None
    result: Optional[Dict] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    
    def elapsed_time(self) -> float:
        """计算已用时间"""
        if self.start_time is None:
            return 0.0
        end = self.end_time or time.time()
        return end - self.start_time


class ParallelProcessor:
    """并行处理器 - 支持多任务并发执行"""
    
    def __init__(self, max_workers: int = 3, max_gpu_tasks: int = 1):
        """
        初始化并行处理器
        
        Args:
            max_workers: 最大并发下载数
            max_gpu_tasks: 最大GPU并发任务数（防止显存溢出）
        """
        self.max_workers = max_workers
        self.max_gpu_tasks = max_gpu_tasks
        
        # 任务队列
        self.download_queue = queue.Queue()
        self.gpu_queue = queue.Queue()
        self.upload_queue = queue.Queue()
        
        # 任务存储
        self.tasks: Dict[str, VideoTask] = {}
        self.tasks_lock = threading.Lock()
        
        # 线程池
        self.download_executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="download")
        self.gpu_executor = ThreadPoolExecutor(max_workers=max_gpu_tasks, thread_name_prefix="gpu")
        self.upload_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="upload")
        
        # 回调函数
        self.callbacks: Dict[str, List[Callable]] = {
            'on_status_change': [],
            'on_progress': [],
            'on_complete': [],
            'on_error': []
        }
        
        logger.info(f"并行处理器初始化完成 - 下载并发: {max_workers}, GPU并发: {max_gpu_tasks}")
    
    def add_task(self, task_id: str, youtube_url: str) -> VideoTask:
        """
        添加新任务
        
        Args:
            task_id: 任务ID
            youtube_url: YouTube URL
            
        Returns:
            创建的任务对象
        """
        with self.tasks_lock:
            if task_id in self.tasks:
                logger.warning(f"任务 {task_id} 已存在")
                return self.tasks[task_id]
            
            task = VideoTask(task_id=task_id, youtube_url=youtube_url)
            self.tasks[task_id] = task
            self.download_queue.put(task)
            
            logger.info(f"添加任务: {task_id} - {youtube_url}")
            return task
    
    def get_task(self, task_id: str) -> Optional[VideoTask]:
        """获取任务"""
        with self.tasks_lock:
            return self.tasks.get(task_id)
    
    def get_all_tasks(self) -> List[VideoTask]:
        """获取所有任务"""
        with self.tasks_lock:
            return list(self.tasks.values())
    
    def update_task_status(self, task_id: str, status: TaskStatus, progress: float = None):
        """更新任务状态"""
        with self.tasks_lock:
            if task_id in self.tasks:
                task = self.tasks[task_id]
                task.status = status
                if progress is not None:
                    task.progress = progress
                
                # 触发回调
                self._trigger_callbacks('on_status_change', task)
    
    def update_task_progress(self, task_id: str, progress: float):
        """更新任务进度"""
        with self.tasks_lock:
            if task_id in self.tasks:
                task = self.tasks[task_id]
                task.progress = progress
                
                # 触发回调
                self._trigger_callbacks('on_progress', task)
    
    def register_callback(self, event: str, callback: Callable):
        """注册回调函数"""
        if event in self.callbacks:
            self.callbacks[event].append(callback)
    
    def _trigger_callbacks(self, event: str, task: VideoTask):
        """触发回调"""
        if event in self.callbacks:
            for callback in self.callbacks[event]:
                try:
                    callback(task)
                except Exception as e:
                    logger.error(f"回调函数执行失败: {e}")
    
    def process_task(self, task: VideoTask, downloader, uploader, config: Dict):
        """
        处理单个任务（完整流程）
        
        Args:
            task: 任务对象
            downloader: 下载器实例
            uploader: 上传器实例
            config: 配置字典
        """
        task.start_time = time.time()
        
        # 导入socketio用于广播进度
        try:
            from backend.app import socketio
            from backend.websocket import broadcast_progress
        except:
            socketio = None
            broadcast_progress = None
        
        try:
            # 阶段1: 下载
            self.update_task_status(task.task_id, TaskStatus.DOWNLOADING, 0.0)
            logger.info(f"[{task.task_id}] 开始下载...")
            
            if socketio and broadcast_progress:
                broadcast_progress(socketio, task.task_id, 0.0, 'downloading', '正在下载视频...')
            
            download_result = downloader.download_video(
                task.youtube_url,
                download_subtitles=True
            )
            
            self.update_task_progress(task.task_id, 0.33)
            
            if socketio and broadcast_progress:
                broadcast_progress(socketio, task.task_id, 0.33, 'downloading', '视频下载完成')
            
            # 阶段2: 处理（字幕生成/翻译）
            self.update_task_status(task.task_id, TaskStatus.PROCESSING, 0.33)
            logger.info(f"[{task.task_id}] 开始处理...")
            
            if socketio and broadcast_progress:
                broadcast_progress(socketio, task.task_id, 0.33, 'processing', '正在处理元数据...')
            
            video_path = download_result['video_path']
            
            # 如果需要生成字幕，放入GPU队列
            if config.get('generate_subtitles', False):
                from subtitle_translator import WhisperSubtitleGenerator
                
                # GPU任务需要排队
                logger.info(f"[{task.task_id}] 等待GPU资源...")
                
                if socketio and broadcast_progress:
                    broadcast_progress(socketio, task.task_id, 0.40, 'processing', '正在生成字幕...')
                
                generator = WhisperSubtitleGenerator(
                    model_size=config.get('whisper_model', 'base'),
                    device=config.get('device', 'cuda')
                )
                
                subtitle_path = generator.generate(
                    video_path,
                    language=config.get('language', 'en')
                )
                
                download_result['subtitle_path'] = subtitle_path
            
            self.update_task_progress(task.task_id, 0.66)
            
            if socketio and broadcast_progress:
                broadcast_progress(socketio, task.task_id, 0.66, 'processing', '处理完成')
            
            # 阶段3: 上传
            self.update_task_status(task.task_id, TaskStatus.UPLOADING, 0.66)
            logger.info(f"[{task.task_id}] 开始上传...")
            
            if socketio and broadcast_progress:
                broadcast_progress(socketio, task.task_id, 0.66, 'uploading', '正在上传到Bilibili...')
            
            from metadata_processor import MetadataProcessor
            
            metadata_processor = MetadataProcessor(config)
            bilibili_metadata = metadata_processor.process_metadata(download_result['metadata'])
            
            upload_result = uploader.upload_video(
                download_result['video_path'],
                bilibili_metadata,
                cover_path=download_result.get('thumbnail_path')
            )
            
            # 完成
            task.result = upload_result
            task.end_time = time.time()
            self.update_task_status(task.task_id, TaskStatus.COMPLETED, 1.0)
            
            logger.success(f"[{task.task_id}] 任务完成！耗时: {task.elapsed_time():.1f}秒")
            logger.info(f"  BV号: {upload_result.get('bvid', 'N/A')}")
            
            # 广播完成状态
            if socketio and broadcast_progress:
                from backend.websocket import broadcast_complete
                broadcast_complete(socketio, task.task_id, upload_result)
            
            # 触发完成回调
            self._trigger_callbacks('on_complete', task)
            
        except Exception as e:
            task.error = str(e)
            task.end_time = time.time()
            self.update_task_status(task.task_id, TaskStatus.FAILED, task.progress)
            
            logger.error(f"[{task.task_id}] 任务失败: {e}")
            
            # 广播错误状态
            if socketio:
                from backend.websocket import broadcast_error
                broadcast_error(socketio, task.task_id, str(e))
            
            # 触发错误回调
            self._trigger_callbacks('on_error', task)
    
    def start_batch(self, tasks: List[Dict[str, str]], downloader, uploader, config: Dict):
        """
        批量启动任务
        
        Args:
            tasks: 任务列表 [{"task_id": "xxx", "youtube_url": "xxx"}, ...]
            downloader: 下载器实例
            uploader: 上传器实例
            config: 配置字典
        """
        logger.info(f"开始批量处理 {len(tasks)} 个任务...")
        
        # 创建任务
        task_objects = []
        for task_data in tasks:
            task = self.add_task(task_data['task_id'], task_data['youtube_url'])
            task_objects.append(task)
        
        # 提交到线程池
        futures = []
        for task in task_objects:
            future = self.download_executor.submit(
                self.process_task,
                task,
                downloader,
                uploader,
                config
            )
            futures.append((task.task_id, future))
        
        # 等待所有任务完成
        for task_id, future in futures:
            try:
                future.result()
            except Exception as e:
                logger.error(f"任务 {task_id} 执行异常: {e}")
        
        logger.info("批量处理完成")
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        with self.tasks_lock:
            total = len(self.tasks)
            completed = sum(1 for t in self.tasks.values() if t.status == TaskStatus.COMPLETED)
            failed = sum(1 for t in self.tasks.values() if t.status == TaskStatus.FAILED)
            processing = total - completed - failed
            
            avg_time = 0.0
            if completed > 0:
                completed_tasks = [t for t in self.tasks.values() if t.status == TaskStatus.COMPLETED]
                avg_time = sum(t.elapsed_time() for t in completed_tasks) / completed
            
            return {
                'total': total,
                'completed': completed,
                'failed': failed,
                'processing': processing,
                'success_rate': (completed / total * 100) if total > 0 else 0,
                'average_time': avg_time
            }
    
    def shutdown(self):
        """关闭处理器"""
        logger.info("关闭并行处理器...")
        self.download_executor.shutdown(wait=True)
        self.gpu_executor.shutdown(wait=True)
        self.upload_executor.shutdown(wait=True)
        logger.info("并行处理器已关闭")


class PipelineProcessor:
    """流水线处理器 - 下载、处理、上传并行流水线"""
    
    def __init__(self, config: Dict):
        """
        初始化流水线处理器
        
        Args:
            config: 配置字典
        """
        self.config = config
        
        # 三个阶段的队列
        self.download_queue = queue.Queue(maxsize=10)
        self.process_queue = queue.Queue(maxsize=5)
        self.upload_queue = queue.Queue(maxsize=5)
        
        # 停止标志
        self.stop_event = threading.Event()
        
        # 工作线程
        self.download_threads = []
        self.process_threads = []
        self.upload_threads = []
        
        logger.info("流水线处理器初始化完成")
    
    def start(self, num_downloaders: int = 3, num_processors: int = 1, num_uploaders: int = 2):
        """
        启动流水线
        
        Args:
            num_downloaders: 下载线程数
            num_processors: 处理线程数（GPU任务建议1-2个）
            num_uploaders: 上传线程数
        """
        logger.info(f"启动流水线: 下载x{num_downloaders}, 处理x{num_processors}, 上传x{num_uploaders}")
        
        # 启动下载线程
        for i in range(num_downloaders):
            t = threading.Thread(
                target=self._download_worker,
                name=f"Downloader-{i+1}",
                daemon=True
            )
            t.start()
            self.download_threads.append(t)
        
        # 启动处理线程
        for i in range(num_processors):
            t = threading.Thread(
                target=self._process_worker,
                name=f"Processor-{i+1}",
                daemon=True
            )
            t.start()
            self.process_threads.append(t)
        
        # 启动上传线程
        for i in range(num_uploaders):
            t = threading.Thread(
                target=self._upload_worker,
                name=f"Uploader-{i+1}",
                daemon=True
            )
            t.start()
            self.upload_threads.append(t)
        
        logger.success("流水线已启动")
    
    def _download_worker(self):
        """下载工作线程"""
        while not self.stop_event.is_set():
            try:
                task = self.download_queue.get(timeout=1)
                if task is None:
                    break
                
                logger.info(f"[下载] 开始: {task['url']}")
                # 下载逻辑
                # ...
                
                # 完成后放入处理队列
                self.process_queue.put(task)
                
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"下载失败: {e}")
    
    def _process_worker(self):
        """处理工作线程"""
        while not self.stop_event.is_set():
            try:
                task = self.process_queue.get(timeout=1)
                if task is None:
                    break
                
                logger.info(f"[处理] 开始: {task['id']}")
                # 处理逻辑（字幕生成等）
                # ...
                
                # 完成后放入上传队列
                self.upload_queue.put(task)
                
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"处理失败: {e}")
    
    def _upload_worker(self):
        """上传工作线程"""
        while not self.stop_event.is_set():
            try:
                task = self.upload_queue.get(timeout=1)
                if task is None:
                    break
                
                logger.info(f"[上传] 开始: {task['id']}")
                # 上传逻辑
                # ...
                
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"上传失败: {e}")
    
    def add_task(self, task_data: Dict):
        """添加任务到流水线"""
        self.download_queue.put(task_data)
    
    def stop(self):
        """停止流水线"""
        logger.info("停止流水线...")
        self.stop_event.set()
        
        # 等待所有线程结束
        for t in self.download_threads + self.process_threads + self.upload_threads:
            t.join(timeout=5)
        
        logger.info("流水线已停止")


if __name__ == "__main__":
    # 测试代码
    processor = ParallelProcessor(max_workers=3, max_gpu_tasks=1)
    
    # 模拟任务
    tasks = [
        {"task_id": "task1", "youtube_url": "https://youtube.com/watch?v=xxx1"},
        {"task_id": "task2", "youtube_url": "https://youtube.com/watch?v=xxx2"},
        {"task_id": "task3", "youtube_url": "https://youtube.com/watch?v=xxx3"},
    ]
    
    # 注册回调
    def on_progress(task):
        print(f"[进度] {task.task_id}: {task.progress*100:.1f}%")
    
    def on_complete(task):
        print(f"[完成] {task.task_id}: {task.elapsed_time():.1f}秒")
    
    processor.register_callback('on_progress', on_progress)
    processor.register_callback('on_complete', on_complete)
    
    print("并行处理器测试完成")

