"""
Bilibili 视频上传模块
使用 bilibili-api 上传视频到 Bilibili
"""

import os
import asyncio
from typing import Dict, Any, Optional
from loguru import logger
from bilibili_api import video_uploader, Credential, user
from bilibili_api.video_uploader import VideoUploaderPage
from utils import retry_on_failure, format_size


class BilibiliUploader:
    """Bilibili 视频上传器"""
    
    def __init__(self, credentials: Dict[str, str]):
        """
        初始化上传器
        
        Args:
            credentials: Bilibili 凭证字典，包含:
                - sessdata: SESSDATA Cookie
                - bili_jct: bili_jct Cookie
                - buvid3: buvid3 Cookie
                - dedeuserid: DedeUserID Cookie (可选)
        """
        self.sessdata = credentials.get('sessdata', '')
        self.bili_jct = credentials.get('bili_jct', '')
        self.buvid3 = credentials.get('buvid3', '')
        self.dedeuserid = credentials.get('dedeuserid', '')
        
        if not self.sessdata or not self.bili_jct:
            raise ValueError("Bilibili 凭证不完整，请检查 config.json")
        
        # 创建凭证对象
        self.credential = Credential(
            sessdata=self.sessdata,
            bili_jct=self.bili_jct,
            buvid3=self.buvid3,
            dedeuserid=self.dedeuserid
        )
        
        logger.info("Bilibili 上传器初始化完成")
    
    def verify_credentials(self) -> bool:
        """
        验证凭证是否有效
        
        Returns:
            凭证是否有效
        """
        async def _verify():
            try:
                # 使用 DedeUserID 作为 uid
                if not self.dedeuserid:
                    logger.error("缺少 DedeUserID")
                    return False
                
                # 尝试获取用户信息
                u = user.User(uid=int(self.dedeuserid), credential=self.credential)
                info = await u.get_user_info()
                username = info.get('name', 'Unknown')
                uid = info.get('mid', 'Unknown')
                logger.success(f"凭证验证成功 - 用户: {username} (UID: {uid})")
                return True
            except Exception as e:
                logger.error(f"凭证验证失败: {e}")
                return False
        
        return asyncio.run(_verify())
    
    def upload_video(self, video_path: str, metadata: Dict[str, Any], 
                    cover_path: Optional[str] = None) -> Dict[str, Any]:
        """
        上传视频到 Bilibili
        
        Args:
            video_path: 视频文件路径
            metadata: 视频元数据，必须包含:
                - title: 标题
                - desc: 描述
                - tid: 分区 ID
                - tag: 标签（逗号分隔的字符串）
            cover_path: 封面图片路径（可选）
            
        Returns:
            上传结果字典
        """
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"视频文件不存在: {video_path}")
        
        logger.info(f"准备上传视频: {metadata.get('title', 'Unknown')}")
        logger.info(f"视频文件: {video_path} ({format_size(os.path.getsize(video_path))})")
        
        # 运行异步上传
        return asyncio.run(self._upload_async(video_path, metadata, cover_path))
    
    async def _upload_async(self, video_path: str, metadata: Dict[str, Any], 
                           cover_path: Optional[str] = None) -> Dict[str, Any]:
        """
        异步上传视频
        
        Args:
            video_path: 视频文件路径
            metadata: 视频元数据
            cover_path: 封面图片路径
            
        Returns:
            上传结果字典
        """
        try:
            # 创建视频页面对象
            page = VideoUploaderPage(
                path=video_path,
                title=metadata.get('title', os.path.basename(video_path)),
                description=metadata.get('desc', '')
            )
            
            # 准备上传参数 - 确保所有字段都不为空
            meta = {
                'title': metadata.get('title') or '无标题',
                'desc': metadata.get('desc') or '精彩视频内容，欢迎观看',
                'copyright': metadata.get('copyright', 1),  # 1-原创 2-转载
                'tid': metadata.get('tid', 171),
                'tag': metadata.get('tag') or '精选,推荐',
            }
            
            upload_params = {
                'pages': [page],
                'meta': meta,
                'credential': self.credential,
            }
            
            # 只有在封面存在且有效时才添加
            if cover_path:
                if os.path.exists(cover_path):
                    upload_params['cover'] = cover_path
                    logger.info(f"使用封面: {cover_path}")
                else:
                    logger.warning(f"封面文件不存在: {cover_path}")
                    logger.info("Bilibili 将自动从视频截取封面")
            else:
                logger.info("未提供封面，Bilibili 将自动从视频截取封面")
            
            # 创建上传任务
            uploader = video_uploader.VideoUploader(**upload_params)
            
            # 开始上传
            logger.info("开始上传视频...")
            
            # 添加事件监听
            @uploader.on("__ALL__")
            async def event_handler(data):
                event_type = data.get('type', '')
                
                if event_type == 'PRE_UPLOAD':
                    logger.info("正在预处理视频...")
                elif event_type == 'PREUPLOAD':
                    logger.info("预上传完成，开始分片上传...")
                elif event_type == 'PREUPLOAD_FAILED':
                    logger.error(f"预上传失败: {data}")
                elif event_type == 'UPLOAD':
                    # 上传进度
                    uploaded = data.get('uploaded', 0)
                    total = data.get('total', 0)
                    if total > 0:
                        progress = (uploaded / total) * 100
                        logger.info(f"上传进度: {progress:.1f}% ({format_size(uploaded)}/{format_size(total)})")
                elif event_type == 'UPLOAD_FAILED':
                    logger.error(f"上传失败: {data}")
                elif event_type == 'COMPLETE':
                    logger.success("视频上传完成！")
                elif event_type == 'COVER_UP':
                    logger.info("正在上传封面...")
                elif event_type == 'COVER_UP_FAILED':
                    logger.warning(f"封面上传失败: {data}")
                elif event_type == 'COVER_UP_COMPLETE':
                    logger.info("封面上传完成")
            
            # 执行上传
            result = await uploader.start()
            
            # 提取视频信息
            bvid = result.get('bvid', '')
            aid = result.get('aid', '')
            
            logger.success(f"视频上传成功！")
            logger.success(f"BV号: {bvid}")
            logger.success(f"AV号: av{aid}")
            logger.success(f"视频链接: https://www.bilibili.com/video/{bvid}")
            
            return {
                'success': True,
                'bvid': bvid,
                'aid': aid,
                'url': f"https://www.bilibili.com/video/{bvid}",
                'message': '上传成功'
            }
            
        except Exception as e:
            logger.error(f"视频上传失败: {e}")
            return {
                'success': False,
                'error': str(e),
                'message': f'上传失败: {e}'
            }
    
    @retry_on_failure(max_attempts=3, delay=10)
    def upload_with_retry(self, video_path: str, metadata: Dict[str, Any],
                         cover_path: Optional[str] = None) -> Dict[str, Any]:
        """
        带重试机制的上传
        
        Args:
            video_path: 视频文件路径
            metadata: 视频元数据
            cover_path: 封面图片路径
            
        Returns:
            上传结果
        """
        result = self.upload_video(video_path, metadata, cover_path)
        
        if not result.get('success'):
            raise Exception(result.get('message', '上传失败'))
        
        return result
    
    def get_user_info(self) -> Dict[str, Any]:
        """
        获取当前登录用户信息
        
        Returns:
            用户信息字典
        """
        async def _get_info():
            try:
                if not self.dedeuserid:
                    logger.error("缺少 DedeUserID")
                    return {}
                
                u = user.User(uid=int(self.dedeuserid), credential=self.credential)
                info = await u.get_user_info()
                return {
                    'uid': info.get('mid'),
                    'name': info.get('name'),
                    'level': info.get('level'),
                    'coins': info.get('coins'),
                    'face': info.get('face'),
                }
            except Exception as e:
                logger.error(f"获取用户信息失败: {e}")
                return {}
        
        return asyncio.run(_get_info())
    
    def get_upload_quota(self) -> Dict[str, Any]:
        """
        获取上传配额信息（如果 API 支持）
        
        Returns:
            配额信息
        """
        # bilibili-api 可能没有直接的配额查询接口
        # 这里返回一个默认值
        logger.info("Bilibili 没有直接的配额查询接口")
        return {
            'daily_limit': 10,  # 普通用户每天约10个视频
            'size_limit': 4 * 1024 * 1024 * 1024,  # 4GB
            'duration_limit': 60 * 60,  # 60分钟
        }


class UploadTask:
    """上传任务类"""
    
    def __init__(self, video_path: str, metadata: Dict[str, Any], 
                 cover_path: Optional[str] = None):
        """
        创建上传任务
        
        Args:
            video_path: 视频路径
            metadata: 元数据
            cover_path: 封面路径
        """
        self.video_path = video_path
        self.metadata = metadata
        self.cover_path = cover_path
        self.status = 'pending'  # pending, uploading, completed, failed
        self.result = None
        self.error = None
    
    def __repr__(self):
        return f"UploadTask(title={self.metadata.get('title', 'Unknown')}, status={self.status})"


class BatchUploader:
    """批量上传管理器"""
    
    def __init__(self, uploader: BilibiliUploader):
        """
        初始化批量上传器
        
        Args:
            uploader: BilibiliUploader 实例
        """
        self.uploader = uploader
        self.tasks: list[UploadTask] = []
        logger.info("批量上传器初始化完成")
    
    def add_task(self, video_path: str, metadata: Dict[str, Any],
                 cover_path: Optional[str] = None) -> UploadTask:
        """
        添加上传任务
        
        Args:
            video_path: 视频路径
            metadata: 元数据
            cover_path: 封面路径
            
        Returns:
            任务对象
        """
        task = UploadTask(video_path, metadata, cover_path)
        self.tasks.append(task)
        logger.info(f"添加上传任务: {metadata.get('title', 'Unknown')}")
        return task
    
    def upload_all(self, delay_between: int = 60) -> list[Dict[str, Any]]:
        """
        上传所有任务
        
        Args:
            delay_between: 任务间延迟（秒），避免频繁上传被限制
            
        Returns:
            上传结果列表
        """
        import time
        
        logger.info(f"开始批量上传，共 {len(self.tasks)} 个任务")
        results = []
        
        for idx, task in enumerate(self.tasks, 1):
            logger.info(f"处理任务 {idx}/{len(self.tasks)}: {task.metadata.get('title', 'Unknown')}")
            
            task.status = 'uploading'
            
            try:
                result = self.uploader.upload_with_retry(
                    task.video_path,
                    task.metadata,
                    task.cover_path
                )
                
                task.status = 'completed'
                task.result = result
                results.append(result)
                
                logger.success(f"任务 {idx} 完成")
                
            except Exception as e:
                task.status = 'failed'
                task.error = str(e)
                results.append({
                    'success': False,
                    'error': str(e),
                    'title': task.metadata.get('title', 'Unknown')
                })
                logger.error(f"任务 {idx} 失败: {e}")
            
            # 延迟（除了最后一个任务）
            if idx < len(self.tasks) and delay_between > 0:
                logger.info(f"等待 {delay_between} 秒后继续...")
                time.sleep(delay_between)
        
        # 统计
        success_count = sum(1 for r in results if r.get('success'))
        logger.info(f"批量上传完成: 成功 {success_count}/{len(self.tasks)}")
        
        return results


if __name__ == "__main__":
    # 测试代码
    from utils import get_config
    
    config = get_config()
    credentials = config.get_bilibili_credentials()
    
    uploader = BilibiliUploader(credentials)
    
    # 验证凭证
    if uploader.verify_credentials():
        print("凭证有效！")
        
        # 获取用户信息
        user_info = uploader.get_user_info()
        print(f"用户信息: {user_info}")
    else:
        print("凭证无效，请检查配置文件")

