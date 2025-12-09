// 全局变量
let currentPage = 1;
let currentStance = '';
let totalPages = 1;
let currentTopic = '';
let topicSelect = null;
let importStatus = null;

// 页面加载完成后执行
document.addEventListener('DOMContentLoaded', function() {
    // 初始化DOM元素
    topicSelect = document.getElementById('topicSelect');
    importStatus = document.getElementById('importStatus');
    
    loadStats();
    loadUsers(currentPage, currentStance);
    loadTopics();
    
    // 绑定事件
    document.querySelectorAll('.dropdown-item').forEach(item => {
        item.addEventListener('click', function(e) {
            e.preventDefault();
            const stance = this.getAttribute('data-stance');
            currentStance = stance;
            currentPage = 1;
            
            // 更新按钮文本
            const button = document.getElementById('stanceFilter');
            button.textContent = stance ? (stance === 'support' ? '支持' : stance === 'oppose' ? '反对' : '中性') : '筛选立场';
            
            loadUsers(currentPage, currentStance);
        });
    });
});

// 加载统计数据
function loadStats() {
    let url = '/api/stats';
    if (currentTopic) {
        url += `?topic=${encodeURIComponent(currentTopic)}`;
    }
    
    fetch(url)
        .then(response => response.json())
        .then(data => {
            // 更新统计卡片
            document.getElementById('totalUsers').textContent = data.total_users || 0;
            document.getElementById('totalInteractions').textContent = data.total_interactions || 0;
            document.getElementById('totalTexts').textContent = data.total_texts || 0;
            document.getElementById('totalStances').textContent = data.total_stances || 0;
            
            // 渲染立场分布图表，确保有数据
            const stanceData = data.stance_distribution && Object.keys(data.stance_distribution).length > 0 
                ? data.stance_distribution 
                : {'support': 0, 'oppose': 0, 'neutral': 0};
            renderStanceChart(stanceData);
            
            // 渲染互动类型分布图表，确保有数据
            const interactionData = data.interaction_distribution && Object.keys(data.interaction_distribution).length > 0 
                ? data.interaction_distribution 
                : {'0': 0, '1': 0, '2': 0, '3': 0};
            renderInteractionChart(interactionData);
        })
        .catch(error => {
        console.error('获取统计数据失败:', error);
    });
}

// 加载话题列表
function loadTopics() {
    fetch('/api/topics/trending')
        .then(response => response.json())
        .then(data => {
            // 清空现有选项（保留"全部话题"）
            const allOption = topicSelect.querySelector('option[value=""]');
            topicSelect.innerHTML = '';
            topicSelect.appendChild(allOption);
            
            // 添加话题选项
            if (data.topics && Array.isArray(data.topics)) {
                data.topics.forEach(topic => {
                    const option = document.createElement('option');
                    option.value = topic;
                    option.textContent = topic;
                    topicSelect.appendChild(option);
                });
            }
        })
        .catch(error => {
            console.error('获取话题列表失败:', error);
        });
}

// 加载话题数据
function loadTopicData() {
    const topic = topicSelect.value;
    currentTopic = topic;
    
    // 重新加载统计数据
    loadStats();
    loadUsers(currentPage, currentStance);
    
    // 加载话题分析数据
    if (topic) {
        loadTopicAnalysis(topic);
    } else {
        // 隐藏话题分析卡片
        document.getElementById('topicAnalysisCards').style.display = 'none';
    }
}

// 加载话题分析数据
function loadTopicAnalysis(topic) {
    // 加载话题热度
    fetch(`/api/topic/heat?topic=${encodeURIComponent(topic)}`)
        .then(response => response.json())
        .then(data => {
            document.getElementById('topicHeat').textContent = data.heat || 0;
        })
        .catch(error => {
            console.error('获取话题热度失败:', error);
        });
    
    // 加载情感倾向
    fetch(`/api/topic/sentiment?topic=${encodeURIComponent(topic)}`)
        .then(response => response.json())
        .then(data => {
            document.getElementById('sentimentScore').textContent = (data.sentiment || 0).toFixed(2);
        })
        .catch(error => {
            console.error('获取情感倾向失败:', error);
        });
    
    // 加载网络密度
    fetch(`/api/topic/network?topic=${encodeURIComponent(topic)}`)
        .then(response => response.json())
        .then(data => {
            document.getElementById('networkDensity').textContent = ((data.density || 0) * 100).toFixed(1) + '%';
        })
        .catch(error => {
            console.error('获取网络密度失败:', error);
        });
    
    // 显示话题分析卡片
    document.getElementById('topicAnalysisCards').style.display = 'flex';
}

// 采集新话题数据
function crawlNewTopic() {
    const topicInput = document.getElementById('topicInput');
    const topic = topicInput.value.trim();
    
    if (!topic) {
        showStatus('请输入话题', 'danger');
        return;
    }
    
    showStatus('正在采集数据...', 'info');
    
    fetch(`/api/topic/import?topic=${encodeURIComponent(topic)}`)
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                showStatus('数据采集成功！', 'success');
                // 清空输入框
                topicInput.value = '';
                // 刷新话题列表和数据
                loadTopics();
                loadStats();
                loadUsers(currentPage, currentStance);
            } else {
                showStatus(`采集失败: ${data.message || '未知错误'}`, 'danger');
            }
        })
        .catch(error => {
            console.error('采集话题数据失败:', error);
            showStatus('采集过程中发生错误', 'danger');
        });
}

// 导入JSON数据
function importJsonData() {
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = '.json';
    
    input.onchange = function(e) {
        const file = e.target.files[0];
        if (!file) return;
        
        const reader = new FileReader();
        reader.onload = function(e) {
            try {
                const data = JSON.parse(e.target.result);
                
                showStatus('正在导入数据...', 'info');
                
                fetch('/api/topic/import', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify(data)
                })
                .then(response => response.json())
                .then(result => {
                    if (result.success) {
                        showStatus('数据导入成功！', 'success');
                        // 刷新话题列表和数据
                        loadTopics();
                        loadStats();
                        loadUsers(currentPage, currentStance);
                    } else {
                        showStatus(`导入失败: ${result.message || '未知错误'}`, 'danger');
                    }
                })
                .catch(error => {
                    console.error('导入数据失败:', error);
                    showStatus('导入过程中发生错误', 'danger');
                });
            } catch (error) {
                console.error('JSON解析错误:', error);
                showStatus('JSON格式错误', 'danger');
            }
        };
        
        reader.readAsText(file);
    };
    
    input.click();
}

// 显示状态消息
function showStatus(message, type) {
    importStatus.className = `alert alert-${type}`;
    importStatus.textContent = message;
    importStatus.style.display = 'block';
    
    // 3秒后自动隐藏
    setTimeout(() => {
        importStatus.style.display = 'none';
    }, 3000);
}

// 渲染立场分布图表
function renderStanceChart(data) {
    const ctx = document.getElementById('stanceChart').getContext('2d');
    
    // 准备数据
    const labels = Object.keys(data);
    const values = Object.values(data);
    
    // 中文标签映射
    const labelMap = {
        'support': '支持',
        'oppose': '反对',
        'neutral': '中性'
    };
    
    const formattedLabels = labels.map(label => labelMap[label] || label);
    
    new Chart(ctx, {
        type: 'pie',
        data: {
            labels: formattedLabels,
            datasets: [{
                data: values,
                backgroundColor: [
                    '#28a745',  // 支持 - 绿色
                    '#dc3545',  // 反对 - 红色
                    '#ffc107'   // 中性 - 黄色
                ],
                borderWidth: 2,
                borderColor: '#ffffff'
            }]
        },
        options: {
            responsive: true,
            plugins: {
                legend: {
                    position: 'bottom'
                },
                title: {
                    display: true,
                    text: '用户立场分布'
                }
            }
        }
    });
}

// 渲染互动类型分布图表
function renderInteractionChart(data) {
    const ctx = document.getElementById('interactionChart').getContext('2d');
    
    // 准备数据
    const labels = Object.keys(data);
    const values = Object.values(data);
    
    // 中文标签映射
    const labelMap = {
        '0': '回复',
        '1': '转发',
        '2': '@提及',
        '3': '关注'
    };
    
    const formattedLabels = labels.map(label => labelMap[label] || label);
    
    new Chart(ctx, {
        type: 'bar',
        data: {
            labels: formattedLabels,
            datasets: [{
                label: '互动数量',
                data: values,
                backgroundColor: [
                    '#007bff',  // 蓝色
                    '#17a2b8',  // 青色
                    '#6f42c1',  // 紫色
                    '#fd7e14'   // 橙色
                ],
                borderWidth: 0
            }]
        },
        options: {
            responsive: true,
            scales: {
                y: {
                    beginAtZero: true,
                    ticks: {
                        precision: 0
                    }
                }
            },
            plugins: {
                legend: {
                    display: false
                },
                title: {
                    display: true,
                    text: '互动类型分布'
                }
            }
        }
    });
}

// 加载用户列表
function loadUsers(page, stance) {
    let url = `/api/users?page=${page}&per_page=20&stance=${stance}`;
    if (currentTopic) {
        url += `&topic=${encodeURIComponent(currentTopic)}`;
    }
    
    fetch(url)
        .then(response => response.json())
        .then(data => {
            renderUserTable(data.users || []);
            renderPagination(data.total || 0, page, 20);
        })
        .catch(error => {
            console.error('获取用户列表失败:', error);
            renderEmptyState();
        });
}

// 渲染用户表格
function renderUserTable(users) {
    const tbody = document.getElementById('userTableBody');
    tbody.innerHTML = '';
    
    // 确保users是数组
    const userList = Array.isArray(users) ? users : [];
    
    if (userList.length === 0) {
        renderEmptyState();
        return;
    }
    
    userList.forEach(user => {
        const row = document.createElement('tr');
        
        // 用户ID
        const idCell = document.createElement('td');
        idCell.textContent = user.user_id || '未知';
        row.appendChild(idCell);
        
        // 粉丝数
        const followersCell = document.createElement('td');
        followersCell.textContent = user.followers_count || 0;
        row.appendChild(followersCell);
        
        // 关注数
        const followingCell = document.createElement('td');
        followingCell.textContent = user.following_count || 0;
        row.appendChild(followingCell);
        
        // 发帖数
        const postsCell = document.createElement('td');
        postsCell.textContent = user.posts_count || 0;
        row.appendChild(postsCell);
        
        // 立场
        const stanceCell = document.createElement('td');
        const stanceBadge = document.createElement('span');
        stanceBadge.className = 'badge';
        
        switch(user.stance) {
            case 'support':
                stanceBadge.className += ' bg-success';
                stanceBadge.textContent = '支持';
                break;
            case 'oppose':
                stanceBadge.className += ' bg-danger';
                stanceBadge.textContent = '反对';
                break;
            case 'neutral':
                stanceBadge.className += ' bg-warning text-dark';
                stanceBadge.textContent = '中性';
                break;
            default:
                stanceBadge.className += ' bg-secondary';
                stanceBadge.textContent = '未知';
        }
        stanceCell.appendChild(stanceBadge);
        row.appendChild(stanceCell);
        
        // 置信度
        const confidenceCell = document.createElement('td');
        confidenceCell.textContent = ((user.confidence || 0) * 100).toFixed(1) + '%';
        row.appendChild(confidenceCell);
        
        tbody.appendChild(row);
    });
}

// 渲染空状态
function renderEmptyState() {
    const tbody = document.getElementById('userTableBody');
    tbody.innerHTML = `
        <tr>
            <td colspan="6" class="text-center py-4">
                <div class="empty-state">
                    <i class="bi bi-inbox"></i>
                    <p>暂无数据</p>
                </div>
            </td>
        </tr>
    `;
}

// 渲染分页
function renderPagination(total, currentPage, perPage) {
    // 确保参数是有效的数字，防止空数据导致错误
    const safeTotal = parseInt(total) || 0;
    const safeCurrentPage = parseInt(currentPage) || 1;
    const safePerPage = parseInt(perPage) || 20;
    
    totalPages = Math.max(1, Math.ceil(safeTotal / safePerPage));
    const pagination = document.getElementById('pagination');
    pagination.innerHTML = '';
    
    if (totalPages <= 1) {
        return;
    }
    
    // 上一页
    const prevItem = document.createElement('li');
    prevItem.className = `page-item ${safeCurrentPage === 1 ? 'disabled' : ''}`;
    prevItem.innerHTML = `
        <a class="page-link" href="#" aria-label="Previous">
            <span aria-hidden="true">&laquo;</span>
        </a>
    `;
    prevItem.addEventListener('click', function(e) {
        e.preventDefault();
        if (safeCurrentPage > 1) {
            currentPage = safeCurrentPage - 1;
            loadUsers(currentPage, currentStance);
        }
    });
    pagination.appendChild(prevItem);
    
    // 页码
    const startPage = Math.max(1, safeCurrentPage - 2);
    const endPage = Math.min(totalPages, safeCurrentPage + 2);
    
    if (startPage > 1) {
        const firstPageItem = document.createElement('li');
        firstPageItem.className = 'page-item';
        firstPageItem.innerHTML = '<a class="page-link" href="#">1</a>';
        firstPageItem.addEventListener('click', function(e) {
            e.preventDefault();
            currentPage = 1;
            loadUsers(currentPage, currentStance);
        });
        pagination.appendChild(firstPageItem);
        
        if (startPage > 2) {
            const ellipsisItem = document.createElement('li');
            ellipsisItem.className = 'page-item disabled';
            ellipsisItem.innerHTML = '<a class="page-link" href="#">...</a>';
            pagination.appendChild(ellipsisItem);
        }
    }
    
    for (let i = startPage; i <= endPage; i++) {
        const pageItem = document.createElement('li');
        pageItem.className = `page-item ${i === safeCurrentPage ? 'active' : ''}`;
        pageItem.innerHTML = `<a class="page-link" href="#">${i}</a>`;
        pageItem.addEventListener('click', function(e) {
            e.preventDefault();
            currentPage = i;
            loadUsers(currentPage, currentStance);
        });
        pagination.appendChild(pageItem);
    }
    
    if (endPage < totalPages) {
        if (endPage < totalPages - 1) {
            const ellipsisItem = document.createElement('li');
            ellipsisItem.className = 'page-item disabled';
            ellipsisItem.innerHTML = '<a class="page-link" href="#">...</a>';
            pagination.appendChild(ellipsisItem);
        }
        
        const lastPageItem = document.createElement('li');
        lastPageItem.className = 'page-item';
        lastPageItem.innerHTML = `<a class="page-link" href="#">${totalPages}</a>`;
        lastPageItem.addEventListener('click', function(e) {
            e.preventDefault();
            currentPage = totalPages;
            loadUsers(currentPage, currentStance);
        });
        pagination.appendChild(lastPageItem);
    }
    
    // 下一页
    const nextItem = document.createElement('li');
    nextItem.className = `page-item ${safeCurrentPage === totalPages ? 'disabled' : ''}`;
    nextItem.innerHTML = `
        <a class="page-link" href="#" aria-label="Next">
            <span aria-hidden="true">&raquo;</span>
        </a>
    `;
    nextItem.addEventListener('click', function(e) {
        e.preventDefault();
        if (safeCurrentPage < totalPages) {
            currentPage = safeCurrentPage + 1;
            loadUsers(currentPage, currentStance);
        }
    });
    pagination.appendChild(nextItem);
}
