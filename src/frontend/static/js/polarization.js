// 全局变量
let interactionMatrixChart = null;
let polarizationTrendChart = null;
let stanceDistributionChart = null;
let polarizationRadarChart = null;

// 页面加载完成后执行
document.addEventListener('DOMContentLoaded', function() {
    // 绑定事件
    document.getElementById('refreshCharts').addEventListener('click', refreshCharts);
    
    // 初始化图表
    initCharts();
    
    // 加载数据
    loadPolarizationData();
});

// 初始化图表
function initCharts() {
    // 互动矩阵
    const interactionMatrixCtx = document.getElementById('interactionMatrix').getContext('2d');
    interactionMatrixChart = new Chart(interactionMatrixCtx, {
        type: 'bar',
        data: {
            labels: ['支持', '反对', '中性'],
            datasets: []
        },
        options: {
            responsive: true,
            plugins: {
                title: {
                    display: true,
                    text: '互动矩阵'
                },
                tooltip: {
                    callbacks: {
                        title: function(tooltipItems) {
                            return `发送者立场: ${tooltipItems[0].label}`;
                        },
                        label: function(tooltipItem) {
                            const receiverStance = ['支持', '反对', '中性'][tooltipItem.datasetIndex];
                            return `接收者立场: ${receiverStance}, 互动数: ${tooltipItem.raw}`;
                        }
                    }
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: '互动数量'
                    }
                },
                x: {
                    title: {
                        display: true,
                        text: '发送者立场'
                    }
                }
            }
        }
    });
    
    // 极化趋势
    const polarizationTrendCtx = document.getElementById('polarizationTrend').getContext('2d');
    polarizationTrendChart = new Chart(polarizationTrendCtx, {
        type: 'line',
        data: {
            labels: [],
            datasets: []
        },
        options: {
            responsive: true,
            plugins: {
                title: {
                    display: true,
                    text: '极化趋势'
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: '极化程度'
                    }
                },
                x: {
                    title: {
                        display: true,
                        text: '时间'
                    }
                }
            }
        }
    });
    
    // 立场分布
    const stanceDistributionCtx = document.getElementById('stanceDistribution').getContext('2d');
    stanceDistributionChart = new Chart(stanceDistributionCtx, {
        type: 'pie',
        data: {
            labels: ['支持', '反对', '中性'],
            datasets: [{
                data: [0, 0, 0],
                backgroundColor: ['#28a745', '#dc3545', '#ffc107']
            }]
        },
        options: {
            responsive: true,
            plugins: {
                title: {
                    display: true,
                    text: '用户立场分布'
                }
            }
        }
    });
    
    // 极化雷达图
    const polarizationRadarCtx = document.getElementById('polarizationRadar').getContext('2d');
    polarizationRadarChart = new Chart(polarizationRadarCtx, {
        type: 'radar',
        data: {
            labels: ['同质性系数', 'E-I指标', '聚类系数', '模块度'],
            datasets: []
        },
        options: {
            responsive: true,
            plugins: {
                title: {
                    display: true,
                    text: '极化指标综合雷达图'
                }
            },
            scales: {
                r: {
                    beginAtZero: true,
                    max: 1
                }
            }
        }
    });
}

// 加载极化数据
function loadPolarizationData() {
    // 获取参数
    const networkType = document.getElementById('networkType').value || 'directed';
    const timeRange = document.getElementById('timeRange').value || 'all';
    
    // 加载极化指标
    fetch(`/api/polarization_metrics?network_type=${networkType}&time_range=${timeRange}`)
        .then(response => response.json())
        .then(data => {
            // 更新指标卡片
            document.getElementById('assortativity').textContent = (data.assortativity || 0).toFixed(4);
            document.getElementById('eiIndex').textContent = (data.ei_index || 0).toFixed(4);
            document.getElementById('clusteringCoefficient').textContent = (data.clustering_coefficient || 0).toFixed(4);
            document.getElementById('modularity').textContent = (data.modularity || 0).toFixed(4);
            
            // 更新图表数据
            updateInteractionMatrix(data.interaction_matrix);
            updateStanceDistribution(data.stance_distribution);
            updatePolarizationRadar(data);
            
            // 更新极化趋势
            // 这里使用模拟数据，实际应该从API获取
            updatePolarizationTrend();
        })
        .catch(error => {
            console.error('获取极化数据失败:', error);
        });
}

// 更新互动矩阵
function updateInteractionMatrix(matrix) {
    // 确保矩阵数据有效，防止空数据导致错误
    const safeMatrix = matrix || [[0, 0, 0], [0, 0, 0], [0, 0, 0]];
    
    // 矩阵结构应该是 [support, oppose, neutral] x [support, oppose, neutral]
    const datasets = [
        {
            label: '支持',
            data: safeMatrix[0] || [0, 0, 0],
            backgroundColor: 'rgba(40, 167, 69, 0.7)'
        },
        {
            label: '反对',
            data: safeMatrix[1] || [0, 0, 0],
            backgroundColor: 'rgba(220, 53, 69, 0.7)'
        },
        {
            label: '中性',
            data: safeMatrix[2] || [0, 0, 0],
            backgroundColor: 'rgba(255, 193, 7, 0.7)'
        }
    ];
    
    interactionMatrixChart.data.datasets = datasets;
    interactionMatrixChart.update();
}

// 更新极化趋势
function updatePolarizationTrend() {
    // 模拟数据，实际应该从API获取
    const labels = ['1月', '2月', '3月', '4月', '5月', '6月'];
    const datasets = [
        {
            label: '同质性系数',
            data: [0.2, 0.3, 0.5, 0.6, 0.7, 0.8],
            borderColor: 'rgba(40, 167, 69, 1)',
            backgroundColor: 'rgba(40, 167, 69, 0.1)',
            tension: 0.2
        },
        {
            label: 'E-I指标',
            data: [-0.1, -0.2, -0.3, -0.4, -0.5, -0.6],
            borderColor: 'rgba(220, 53, 69, 1)',
            backgroundColor: 'rgba(220, 53, 69, 0.1)',
            tension: 0.2
        },
        {
            label: '聚类系数',
            data: [0.3, 0.4, 0.5, 0.6, 0.7, 0.8],
            borderColor: 'rgba(255, 193, 7, 1)',
            backgroundColor: 'rgba(255, 193, 7, 0.1)',
            tension: 0.2
        },
        {
            label: '模块度',
            data: [0.1, 0.2, 0.3, 0.4, 0.5, 0.6],
            borderColor: 'rgba(0, 123, 255, 1)',
            backgroundColor: 'rgba(0, 123, 255, 0.1)',
            tension: 0.2
        }
    ];
    
    polarizationTrendChart.data.labels = labels;
    polarizationTrendChart.data.datasets = datasets;
    polarizationTrendChart.update();
}

// 更新立场分布
function updateStanceDistribution(distribution) {
    stanceDistributionChart.data.datasets[0].data = [
        distribution.support || 0,
        distribution.oppose || 0,
        distribution.neutral || 0
    ];
    stanceDistributionChart.update();
}

// 更新极化雷达图
function updatePolarizationRadar(data) {
    // 确保数据有效，防止空数据导致错误
    const datasets = [
        {
            label: '当前网络',
            data: [
                Math.abs(data.assortativity || 0),  // 同质性系数（绝对值）
                Math.abs(data.ei_index || 0),       // E-I指标（绝对值）
                (data.clustering_coefficient || 0),   // 聚类系数
                (data.modularity || 0)                // 模块度
            ],
            borderColor: 'rgba(0, 123, 255, 1)',
            backgroundColor: 'rgba(0, 123, 255, 0.2)',
            borderWidth: 2,
            pointBackgroundColor: 'rgba(0, 123, 255, 1)'
        }
    ];
    
    polarizationRadarChart.data.datasets = datasets;
    polarizationRadarChart.update();
}

// 刷新图表
function refreshCharts() {
    loadPolarizationData();
}
