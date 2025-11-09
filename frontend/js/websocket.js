/**
 * WebSocket 实时通信
 * 处理任务进度实时推送
 */

class WebSocketManager {
    constructor() {
        this.socket = null;
        this.connected = false;
        this.subscribers = {}; // taskId -> callback
    }

    /**
     * 连接到WebSocket服务器
     */
    connect() {
        if (this.socket && this.connected) {
            console.log('WebSocket already connected');
            return;
        }

        const wsUrl = window.location.origin;
        this.socket = io(wsUrl);

        this.socket.on('connect', () => {
            console.log('WebSocket connected');
            this.connected = true;
            this.showConnectionStatus('success');
        });

        this.socket.on('disconnect', () => {
            console.log('WebSocket disconnected');
            this.connected = false;
            this.showConnectionStatus('danger');
        });

        this.socket.on('error', (error) => {
            console.error('WebSocket error:', error);
            this.showConnectionStatus('danger');
        });

        // 监听进度更新
        this.socket.on('progress', (data) => {
            console.log('Progress update:', data);
            // 直接调用全局更新函数
            if (window.updateTaskCard) {
                window.updateTaskCard(data.task_id, data);
            }
            // 也调用订阅回调
            if (this.subscribers[data.task_id]) {
                this.subscribers[data.task_id](data);
            }
        });

        // 监听任务完成
        this.socket.on('completed', (data) => {
            console.log('Task completed:', data);
            const completeData = {
                ...data,
                status: 'completed',
                progress: 1.0,
                message: '完成！BV号: ' + (data.result?.bvid || 'N/A')
            };
            // 直接调用全局更新函数
            if (window.updateTaskCard) {
                window.updateTaskCard(data.task_id, completeData);
            }
            // 也调用订阅回调
            if (this.subscribers[data.task_id]) {
                this.subscribers[data.task_id](completeData);
            }
        });

        // 监听错误
        this.socket.on('error', (data) => {
            console.error('Task error:', data);
            const errorData = {
                ...data,
                status: 'failed',
                message: '错误: ' + (data.error || '未知错误')
            };
            // 直接调用全局更新函数
            if (window.updateTaskCard) {
                window.updateTaskCard(data.task_id, errorData);
            }
            // 也调用订阅回调
            if (this.subscribers[data.task_id]) {
                this.subscribers[data.task_id](errorData);
            }
        });
    }

    /**
     * 订阅任务进度
     */
    subscribe(taskId, callback) {
        if (!this.connected) {
            console.warn('WebSocket not connected, connecting now...');
            this.connect();
        }

        this.subscribers[taskId] = callback;
        
        if (this.socket) {
            this.socket.emit('subscribe', { task_id: taskId });
            console.log(`Subscribed to task: ${taskId}`);
        }
    }

    /**
     * 取消订阅任务
     */
    unsubscribe(taskId) {
        if (this.subscribers[taskId]) {
            delete this.subscribers[taskId];
        }

        if (this.socket) {
            this.socket.emit('unsubscribe', { task_id: taskId });
            console.log(`Unsubscribed from task: ${taskId}`);
        }
    }

    /**
     * 断开连接
     */
    disconnect() {
        if (this.socket) {
            this.socket.disconnect();
            this.socket = null;
            this.connected = false;
            this.subscribers = {};
        }
    }

    /**
     * 显示连接状态
     */
    showConnectionStatus(type) {
        // 可以在UI上显示连接状态
        const statusElement = document.getElementById('wsStatus');
        if (statusElement) {
            if (type === 'success') {
                statusElement.innerHTML = '<span class="badge bg-success">已连接</span>';
            } else {
                statusElement.innerHTML = '<span class="badge bg-danger">已断开</span>';
            }
        }
    }
}

// 创建全局实例
const wsManager = new WebSocketManager();

// 页面加载时自动连接
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
        wsManager.connect();
    });
} else {
    wsManager.connect();
}

