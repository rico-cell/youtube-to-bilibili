/**
 * 主应用逻辑
 * 处理主页的用户交互和任务管理
 */

// 任务存储
const tasks = {};

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', () => {
    initApp();
});

/**
 * 初始化应用
 */
function initApp() {
    // 加载系统状态
    loadSystemStatus();
    
    // 恢复任务列表
    restoreTasks();
    
    // 更新时间
    updateCurrentTime();
    setInterval(updateCurrentTime, 1000);
    
    // 绑定事件监听器
    bindEventListeners();
    
    // 启用拖放功能
    enableDragAndDrop();
    
    console.log('App initialized');
}

/**
 * 恢复任务列表（从数据库）
 */
async function restoreTasks() {
    try {
        console.log('正在从数据库恢复任务...');
        const response = await API.getTasks();
        const taskList = response.data.tasks || [];
        
        if (taskList.length === 0) {
            console.log('没有需要恢复的任务');
            return;
        }
        
        console.log(`恢复 ${taskList.length} 个任务`);
        
        // 清空任务列表UI
        const taskListElement = document.getElementById('taskList');
        taskListElement.innerHTML = '';
        
        // 恢复每个任务
        for (const task of taskList) {
            // 添加到内存
            addTaskCard(task.task_id, task.url);
            
            // 更新任务状态
            updateTaskCard(task.task_id, {
                status: task.status,
                progress: task.progress,
                message: task.message || '',
                error: task.error,
                result: task.result
            });
            
            // 如果任务还在运行中，重新订阅进度更新
            if (['pending', 'downloading', 'processing', 'uploading'].includes(task.status)) {
                wsManager.subscribe(task.task_id, (data) => {
                    updateTaskCard(task.task_id, data);
                });
                console.log(`重新订阅任务: ${task.task_id}`);
            }
        }
        
        updateTaskCount();
        console.log('任务恢复完成');
        
    } catch (error) {
        console.error('恢复任务失败:', error);
    }
}

/**
 * 加载系统状态
 */
async function loadSystemStatus() {
    try {
        const response = await API.getSystemStatus();
        const data = response.data;
        
        // 更新系统状态
        document.getElementById('systemStatus').textContent = data.status === 'ok' ? '正常运行' : '异常';
        
        // 更新GPU状态
        if (data.gpu_available) {
            const gpu = data.gpu_info;
            document.getElementById('gpuStatus').textContent = 
                `${gpu.name} (${gpu.memory_used_gb}/${gpu.memory_total_gb}GB)`;
        } else {
            document.getElementById('gpuStatus').textContent = 'GPU不可用';
        }
    } catch (error) {
        console.error('Failed to load system status:', error);
        document.getElementById('systemStatus').textContent = '连接失败';
    }
}

/**
 * 更新当前时间
 */
function updateCurrentTime() {
    const now = new Date();
    document.getElementById('currentTime').textContent = 
        now.toLocaleTimeString('zh-CN', { hour12: false });
}

/**
 * 绑定事件监听器
 */
function bindEventListeners() {
    // 单个视频处理
    document.getElementById('startSingleBtn').addEventListener('click', handleSingleProcess);
    
    // 批量处理
    document.getElementById('startBatchBtn').addEventListener('click', handleBatchProcess);
    
    // 清除已完成
    document.getElementById('clearCompletedBtn').addEventListener('click', clearCompleted);
    
    // 取消全部
    document.getElementById('cancelAllBtn').addEventListener('click', cancelAll);
    
    // URL输入框回车键
    document.getElementById('youtubeUrl').addEventListener('keypress', (e) => {
        if (e.key === 'Enter') {
            handleSingleProcess();
        }
    });
}

/**
 * 启用拖放功能
 */
function enableDragAndDrop() {
    const urlInput = document.getElementById('youtubeUrl');
    
    urlInput.addEventListener('dragover', (e) => {
        e.preventDefault();
        urlInput.classList.add('border-primary');
    });
    
    urlInput.addEventListener('dragleave', () => {
        urlInput.classList.remove('border-primary');
    });
    
    urlInput.addEventListener('drop', (e) => {
        e.preventDefault();
        urlInput.classList.remove('border-primary');
        
        const text = e.dataTransfer.getData('text');
        if (text) {
            urlInput.value = text;
            showToast('链接已粘贴', 'success');
        }
    });
}

/**
 * 处理单个视频
 */
async function handleSingleProcess() {
    const url = document.getElementById('youtubeUrl').value.trim();
    
    if (!url) {
        showToast('请输入YouTube URL', 'warning');
        return;
    }
    
    if (!url.includes('youtube.com') && !url.includes('youtu.be')) {
        showToast('请输入有效的YouTube URL', 'warning');
        return;
    }
    
    const options = {
        download_subtitles: document.getElementById('downloadSubtitles').checked,
        force: document.getElementById('forceProcess').checked,
        whisper_model: document.getElementById('whisperModel').value,
        quality: 'best'
    };
    
    try {
        const response = await API.downloadVideo(url, options);
        const taskId = response.data.task_id;
        
        // 创建任务卡片
        addTaskCard(taskId, url);
        
        // 订阅进度更新
        wsManager.subscribe(taskId, (data) => {
            updateTaskCard(taskId, data);
        });
        
        // 清空输入框
        document.getElementById('youtubeUrl').value = '';
        
        showToast('任务已创建', 'success');
        updateTaskCount();
    } catch (error) {
        showToast('创建任务失败: ' + error.message, 'danger');
    }
}

/**
 * 处理批量视频
 */
async function handleBatchProcess() {
    const batchText = document.getElementById('batchUrls').value.trim();
    
    if (!batchText) {
        showToast('请输入YouTube URL列表', 'warning');
        return;
    }
    
    const urls = batchText.split('\n')
        .map(line => line.trim())
        .filter(line => line && (line.includes('youtube.com') || line.includes('youtu.be')));
    
    if (urls.length === 0) {
        showToast('没有找到有效的YouTube URL', 'warning');
        return;
    }
    
    try {
        const response = await API.batchProcess(urls);
        const taskIds = response.data.task_ids;
        
        // 为每个任务创建卡片
        taskIds.forEach((taskId, index) => {
            addTaskCard(taskId, urls[index]);
            wsManager.subscribe(taskId, (data) => {
                updateTaskCard(taskId, data);
            });
        });
        
        // 清空输入
        document.getElementById('batchUrls').value = '';
        
        showToast(`已创建 ${taskIds.length} 个任务`, 'success');
        updateTaskCount();
    } catch (error) {
        showToast('批量处理失败: ' + error.message, 'danger');
    }
}

/**
 * 添加任务卡片
 */
function addTaskCard(taskId, url) {
    const taskList = document.getElementById('taskList');
    
    // 移除空状态提示
    if (taskList.querySelector('.text-center')) {
        taskList.innerHTML = '';
    }
    
    const card = document.createElement('div');
    card.id = `task-${taskId}`;
    card.className = 'task-card card mb-3 border-primary';
    card.innerHTML = `
        <div class="card-body">
            <div class="d-flex justify-content-between align-items-start mb-2">
                <h6 class="card-title mb-0">
                    <i class="bi bi-play-circle"></i> 任务 #${taskId.substring(0, 8)}
                </h6>
                <span class="badge bg-primary">等待中</span>
            </div>
            <p class="card-text small text-muted">${url}</p>
            <div class="progress" style="height: 20px;">
                <div class="progress-bar progress-bar-striped progress-bar-animated" 
                     role="progressbar" style="width: 0%">0%</div>
            </div>
            <div class="mt-2 small text-muted">
                <span class="status-text">初始化...</span>
            </div>
        </div>
    `;
    
    taskList.insertBefore(card, taskList.firstChild);
    tasks[taskId] = { url, element: card };
}

/**
 * 更新任务卡片
 */
function updateTaskCard(taskId, data) {
    console.log('Updating task card:', taskId, data);
    
    const task = tasks[taskId];
    if (!task) {
        console.warn('Task not found:', taskId);
        return;
    }
    
    const card = task.element;
    if (!card) {
        console.warn('Task card element not found:', taskId);
        return;
    }
    
    const progressBar = card.querySelector('.progress-bar');
    const statusBadge = card.querySelector('.badge');
    const statusText = card.querySelector('.status-text');
    
    if (!progressBar || !statusBadge || !statusText) {
        console.warn('Task card elements not found');
        return;
    }
    
    // 更新进度条
    const progress = Math.round((data.progress || 0) * 100);
    progressBar.style.width = `${progress}%`;
    progressBar.textContent = `${progress}%`;
    
    console.log('Progress updated:', progress);
    
    // 更新状态
    const statusMap = {
        'pending': { badge: 'secondary', text: '等待中' },
        'downloading': { badge: 'info', text: '下载中' },
        'processing': { badge: 'warning', text: '处理中' },
        'uploading': { badge: 'primary', text: '上传中' },
        'completed': { badge: 'success', text: '已完成' },
        'failed': { badge: 'danger', text: '失败' }
    };
    
    const status = statusMap[data.status] || statusMap['pending'];
    statusBadge.className = `badge bg-${status.badge}`;
    statusBadge.textContent = status.text;
    statusText.textContent = data.message || status.text;
    
    console.log('Status updated:', data.status, status.text);
    
    // 如果完成或失败，移除动画
    if (data.status === 'completed' || data.status === 'failed') {
        progressBar.classList.remove('progress-bar-animated', 'progress-bar-striped');
        
        // 显示成功或失败消息
        if (data.status === 'completed') {
            showToast('任务完成！BV号: ' + (data.result?.bvid || 'N/A'), 'success');
        } else {
            showToast('任务失败: ' + (data.error || data.message), 'danger');
        }
        
        // 3秒后淡出
        setTimeout(() => {
            card.style.opacity = '0.5';
        }, 3000);
    }
    
    updateTaskCount();
}

// 将updateTaskCard暴露为全局函数
window.updateTaskCard = updateTaskCard;

/**
 * 清除已完成的任务
 */
async function clearCompleted() {
    try {
        // 从数据库清除已完成的任务
        await API.clearCompletedTasks();
        
        // 从UI清除已完成的任务
        Object.keys(tasks).forEach(taskId => {
            const task = tasks[taskId];
            const badge = task.element.querySelector('.badge');
            
            if (badge.textContent === '已完成') {
                task.element.remove();
                delete tasks[taskId];
                wsManager.unsubscribe(taskId);
            }
        });
        
        updateTaskCount();
        showToast('已清除完成的任务', 'info');
    } catch (error) {
        console.error('清除已完成任务失败:', error);
        showToast('清除失败: ' + error.message, 'danger');
    }
}

/**
 * 取消所有任务
 */
function cancelAll() {
    if (!confirm('确定要取消所有任务吗？')) return;
    
    Object.keys(tasks).forEach(taskId => {
        tasks[taskId].element.remove();
        delete tasks[taskId];
        wsManager.unsubscribe(taskId);
    });
    
    document.getElementById('taskList').innerHTML = `
        <div class="text-center text-muted py-5">
            <i class="bi bi-inbox" style="font-size: 48px;"></i>
            <p class="mt-3">暂无任务</p>
            <small>输入YouTube URL开始处理</small>
        </div>
    `;
    
    updateTaskCount();
    showToast('已取消所有任务', 'info');
}

/**
 * 更新任务计数
 */
function updateTaskCount() {
    const count = Object.keys(tasks).length;
    document.getElementById('taskCount').textContent = `${count} 个任务`;
}

/**
 * 显示Toast通知
 */
function showToast(message, type = 'info') {
    const toast = document.getElementById('liveToast');
    const toastMessage = document.getElementById('toastMessage');
    
    toastMessage.textContent = message;
    toast.className = `toast border-${type}`;
    
    const bsToast = new bootstrap.Toast(toast);
    bsToast.show();
}

// 每30秒更新系统状态
setInterval(loadSystemStatus, 30000);

