/**
 * API 调用封装
 * 统一处理所有API请求
 */

const API_BASE = window.location.origin + '/api';

const API = {
    /**
     * 健康检查
     */
    async healthCheck() {
        return axios.get(`${API_BASE}/health`);
    },

    /**
     * 获取系统状态
     */
    async getSystemStatus() {
        return axios.get(`${API_BASE}/status`);
    },

    // ============== 视频处理 ==============

    /**
     * 下载视频（完整自动化流程）
     */
    async downloadVideo(url, options = {}) {
        return axios.post(`${API_BASE}/video/download`, {
            url,
            download_subtitles: options.download_subtitles !== false,
            quality: options.quality || 'best',
            whisper_model: options.whisper_model || 'base',
            force: options.force || false
        });
    },

    /**
     * 获取视频信息
     */
    async getVideoInfo(url) {
        return axios.post(`${API_BASE}/video/info`, { url });
    },

    /**
     * 生成字幕
     */
    async generateSubtitle(videoPath, language = 'en', model = 'base') {
        return axios.post(`${API_BASE}/video/subtitle/generate`, {
            video_path: videoPath,
            language,
            model
        });
    },

    /**
     * 获取任务进度
     */
    async getTaskProgress(taskId) {
        return axios.get(`${API_BASE}/video/progress/${taskId}`);
    },

    /**
     * 获取所有任务
     */
    async getAllTasks() {
        return axios.get(`${API_BASE}/video/tasks`);
    },

    /**
     * 批量处理
     */
    async batchProcess(urls, options = {}) {
        return axios.post(`${API_BASE}/video/batch`, {
            urls,
            options
        });
    },

    // ============== 任务管理 ==============

    /**
     * 获取所有任务（持久化）
     */
    async getTasks(status = null, limit = 100) {
        const params = { limit };
        if (status) {
            params.status = status;
        }
        return axios.get(`${API_BASE}/tasks/`, { params });
    },

    /**
     * 获取单个任务详情
     */
    async getTask(taskId) {
        return axios.get(`${API_BASE}/tasks/${taskId}`);
    },

    /**
     * 创建任务
     */
    async createTask(taskId, youtubeUrl, status = 'pending', message = '初始化...') {
        return axios.post(`${API_BASE}/tasks/`, {
            task_id: taskId,
            youtube_url: youtubeUrl,
            status,
            message
        });
    },

    /**
     * 更新任务状态
     */
    async updateTask(taskId, data) {
        return axios.put(`${API_BASE}/tasks/${taskId}`, data);
    },

    /**
     * 删除任务
     */
    async deleteTask(taskId) {
        return axios.delete(`${API_BASE}/tasks/${taskId}`);
    },

    /**
     * 清除已完成的任务
     */
    async clearCompletedTasks() {
        return axios.delete(`${API_BASE}/tasks/completed`);
    },

    /**
     * 获取活动任务（非完成、非失败）
     */
    async getActiveTasks() {
        return axios.get(`${API_BASE}/tasks/active`);
    },

    // ============== 上传管理 ==============

    /**
     * 上传到Bilibili
     */
    async uploadToBilibili(videoPath, metadata, coverPath = null) {
        return axios.post(`${API_BASE}/upload/bilibili`, {
            video_path: videoPath,
            title: metadata.title,
            desc: metadata.desc || '',
            tags: metadata.tags || [],
            tid: metadata.tid || 171,
            cover_path: coverPath
        });
    },

    /**
     * 验证Bilibili凭证
     */
    async verifyCredentials() {
        return axios.get(`${API_BASE}/upload/verify`);
    },

    /**
     * 处理元数据
     */
    async processMetadata(youtubeMetadata) {
        return axios.post(`${API_BASE}/upload/metadata/process`, {
            youtube_metadata: youtubeMetadata
        });
    },

    /**
     * 获取支持的平台
     */
    async getPlatforms() {
        return axios.get(`${API_BASE}/upload/platforms`);
    },

    // ============== 历史记录 ==============

    /**
     * 获取历史记录
     */
    async getHistory(page = 1, perPage = 20, status = 'all') {
        return axios.get(`${API_BASE}/history/`, {
            params: { page, per_page: perPage, status }
        });
    },

    /**
     * 获取历史记录详情
     */
    async getHistoryDetail(id) {
        return axios.get(`${API_BASE}/history/${id}`);
    },

    /**
     * 删除历史记录
     */
    async deleteHistoryRecord(id) {
        return axios.delete(`${API_BASE}/history/${id}`);
    },

    /**
     * 获取统计信息
     */
    async getHistoryStats() {
        return axios.get(`${API_BASE}/history/stats`);
    },

    /**
     * 搜索历史记录
     */
    async searchHistory(query, page = 1, perPage = 20) {
        return axios.get(`${API_BASE}/history/search`, {
            params: { q: query, page, per_page: perPage }
        });
    },

    // ============== 设置 ==============

    /**
     * 获取设置
     */
    async getSettings() {
        return axios.get(`${API_BASE}/settings/`);
    },

    /**
     * 更新设置
     */
    async updateSettings(section, key, value) {
        return axios.put(`${API_BASE}/settings/`, {
            section,
            key,
            value
        });
    },

    /**
     * 更新代理设置
     */
    async updateProxySettings(proxyConfig) {
        return axios.put(`${API_BASE}/settings/proxy`, proxyConfig);
    },

    /**
     * 获取GPU信息
     */
    async getGPUInfo() {
        return axios.get(`${API_BASE}/settings/gpu`);
    },

    /**
     * 测试连接
     */
    async testConnection(url) {
        return axios.post(`${API_BASE}/settings/test-connection`, { url });
    }
};

// 错误处理拦截器
axios.interceptors.response.use(
    response => response,
    error => {
        console.error('API Error:', error);
        
        if (error.response) {
            // 服务器返回错误状态码
            const message = error.response.data.error || error.response.data.message || '请求失败';
            error.message = message;
        } else if (error.request) {
            // 请求发送但未收到响应
            error.message = '服务器无响应，请检查后端是否运行';
        }
        
        return Promise.reject(error);
    }
);

