// 全局变量
let network = null;
let nodes = null;
let edges = null;
let container = null;

// 页面加载完成后执行
document.addEventListener('DOMContentLoaded', function() {
    // 初始化容器
    container = document.getElementById('network-container');
    
    // 绑定事件
    const generateGraphBtn = document.getElementById('generateGraph');
    if (generateGraphBtn) {
        generateGraphBtn.addEventListener('click', generateGraph);
    }
    
    const resetViewBtn = document.getElementById('resetView');
    if (resetViewBtn) {
        resetViewBtn.addEventListener('click', resetView);
    }
    
    // 初始化网络
    initNetwork();
    
    // 生成初始网络
    generateGraph();
});

// 初始化网络
function initNetwork() {
    // 确保容器存在
    if (!container) {
        console.error('网络容器未找到');
        return;
    }
    
    // 确保vis库已加载
    if (typeof vis === 'undefined') {
        console.error('vis.js库未加载');
        return;
    }
    
    // 创建节点和边的集合
    nodes = new vis.DataSet([]);
    edges = new vis.DataSet([]);
    
    // 网络配置
    const options = {
        nodes: {
            shape: 'dot',
            size: 20,
            color: {
                background: '#97C2FC',
                border: '#2B7CE9',
                highlight: {
                    background: '#2B7CE9',
                    border: '#1A56A8'
                }
            },
            font: {
                size: 12,
                color: '#ffffff'
            },
            shadow: true
        },
        edges: {
            width: 2,
            color: {
                color: '#848484',
                highlight: '#2B7CE9',
                hover: '#2B7CE9'
            },
            hoverWidth: 2,
            smooth: {
                type: 'dynamic',
                roundness: 0.5
            },
            shadow: true
        },
        interaction: {
            dragNodes: true,
            dragView: true,
            zoomView: true,
            selectNodes: true,
            selectEdges: true
        },
        physics: {
            enabled: true,
            barnesHut: {
                gravitationalConstant: -2000,
                centralGravity: 0.3,
                springLength: 95,
                springConstant: 0.04,
                damping: 0.09,
                avoidOverlap: 0
            },
            maxVelocity: 146,
            minVelocity: 0.75,
            solver: 'barnesHut'
        },
        layout: {
            improvedLayout: true
        }
    };
    
    try {
        // 创建网络实例
        network = new vis.Network(container, { nodes: nodes, edges: edges }, options);
        
        // 绑定事件
        network.on('click', function(params) {
            if (params.nodes.length > 0) {
                // 显示节点详情
                showNodeDetails(params.nodes[0]);
            }
        });
    } catch (error) {
        console.error('创建网络实例失败:', error);
        network = null;
    }
}

// 生成网络
function generateGraph() {
    // 获取网络类型 - 目前未使用，保留作为扩展功能
    // const networkType = document.getElementById('networkType').value;
    
    // 获取节点大小
    let nodeSize = 20;
    const nodeSizeInput = document.getElementById('nodeSize');
    if (nodeSizeInput) {
        nodeSize = parseInt(nodeSizeInput.value) || 20;
    }
    
    // 获取边粗细
    let edgeWidth = 2;
    const edgeWidthInput = document.getElementById('edgeWidth');
    if (edgeWidthInput) {
        edgeWidth = parseInt(edgeWidthInput.value) || 2;
    }
    
    // 设置网络选项
    if (network) {
        network.setOptions({ nodes: { size: nodeSize } });
        network.setOptions({ edges: { width: edgeWidth } });
    }
    
    // 加载网络数据
    fetch('/api/network_data')
        .then(response => response.json())
        .then(data => {
            // 处理节点数据
            const visNodes = (data.nodes || []).map(node => {
                // 根据立场设置节点颜色
                let color = '#97C2FC';  // 默认蓝色
                let borderColor = '#2B7CE9';
                
                switch(node.stance) {
                    case 'support':
                        color = '#28a745';  // 绿色
                        borderColor = '#155724';
                        break;
                    case 'oppose':
                        color = '#dc3545';  // 红色
                        borderColor = '#721c24';
                        break;
                    case 'neutral':
                        color = '#ffc107';  // 黄色
                        borderColor = '#856404';
                        break;
                }
                
                return {
                    id: node.id || `node_${Math.random().toString(36).substr(2, 9)}`,
                    label: (node.id || '').substring(0, 6),  // 只显示ID的前6个字符
                    color: {
                        background: color,
                        border: borderColor
                    },
                    title: `<b>用户ID:</b> ${node.id || '未知'}<br><b>立场:</b> ${getStanceText(node.stance)}`
                };
            });
            
            // 处理边数据
            const visEdges = (data.edges || []).map(edge => {
                // 根据互动类型设置边的颜色
                let color = '#848484';  // 默认灰色
                
                switch(edge.type) {
                    case 0:  // 回复
                        color = '#007bff';  // 蓝色
                        break;
                    case 1:  // 转发
                        color = '#17a2b8';  // 青色
                        break;
                    case 2:  // @提及
                        color = '#6f42c1';  // 紫色
                        break;
                    case 3:  // 关注
                        color = '#fd7e14';  // 橙色
                        break;
                }
                
                return {
                    from: edge.from,
                    to: edge.to,
                    weight: edge.weight || 1,
                    color: {
                        color: color,
                        highlight: '#2B7CE9'
                    },
                    title: `<b>互动类型:</b> ${getInteractionText(edge.type)}<br><b>权重:</b> ${edge.weight || 1}`,
                    arrows: 'to'
                };
            });
            
            // 更新网络数据
            nodes.clear();
            edges.clear();
            nodes.add(visNodes);
            edges.add(visEdges);
            
        })
        .catch(error => {
            console.error('获取网络数据失败:', error);
            // 显示错误提示
            if (container) {
                container.innerHTML = `
                    <div class="loading">
                        <div class="spinner-border" role="status">
                            <span class="visually-hidden">加载中...</span>
                        </div>
                        <p class="mt-3">网络数据加载失败</p>
                    </div>
                `;
            }
        });
}

// 重置视图
function resetView() {
    if (network) {
        network.fit();
    }
}

// 显示节点详情
function showNodeDetails(nodeId) {
    // 获取节点数据
    const node = nodes.get(nodeId);
    if (!node) return;
    
    // 可以在这里实现更复杂的节点详情展示，例如弹出模态框
    console.log('节点详情:', node);
    
    // 简单的alert提示
    // 直接从节点的title中提取立场信息，或者存储在节点的自定义属性中
    let stanceText = '未知';
    if (node.title) {
        // 使用更安全的方式匹配立场信息，避免正则表达式语法错误
        const stanceIndex = node.title.indexOf('立场:</b> ');
        if (stanceIndex !== -1) {
            const brIndex = node.title.indexOf('<br>', stanceIndex);
            if (brIndex !== -1) {
                stanceText = node.title.substring(stanceIndex + 8, brIndex);
            }
        }
    }
    alert(`用户ID: ${nodeId}\n立场: ${stanceText}`);
}

// 获取立场文本
function getStanceText(stance) {
    switch(stance) {
        case 'support':
        case '#28a745':
            return '支持';
        case 'oppose':
        case '#dc3545':
            return '反对';
        case 'neutral':
        case '#ffc107':
            return '中性';
        default:
            return '未知';
    }
}

// 获取互动类型文本
function getInteractionText(type) {
    switch(type) {
        case 0:
            return '回复';
        case 1:
            return '转发';
        case 2:
            return '@提及';
        case 3:
            return '关注';
        default:
            return '未知';
    }
}

// 调整网络布局
function adjustLayout() {
    if (network) {
        // 禁用物理模拟
        network.setOptions({
            physics: {
                enabled: false
            }
        });
    }
}

// 启用物理模拟
function enablePhysics() {
    if (network) {
        network.setOptions({
            physics: {
                enabled: true,
                barnesHut: {
                    gravitationalConstant: -2000,
                    centralGravity: 0.3,
                    springLength: 95,
                    springConstant: 0.04,
                    damping: 0.09,
                    avoidOverlap: 0
                },
                maxVelocity: 146,
                minVelocity: 0.75,
                solver: 'barnesHut'
            }
        });
    }
}
