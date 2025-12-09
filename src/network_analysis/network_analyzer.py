# -*- coding: utf-8 -*-
"""
网络分析模块 - 用于构建用户互动网络并计算极化指标
功能：
1. 从数据库读取用户和互动数据
2. 构建网络结构（回复网络、转发网络）
3. 计算节点特征（度、聚类系数、中心性）
4. 社区检测（Louvain算法）
5. 计算极化指标（E-I Index、Assortativity、Modularity）
"""

import os
import sys
import logging
import pandas as pd
import networkx as nx
from networkx.algorithms.community import louvain_communities, modularity
from networkx.algorithms.assortativity import attribute_assortativity_coefficient
from sqlalchemy import text

# 添加项目根目录到导入路径
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))

# 导入配置模块和数据库管理类
import config.config as config
from src.backend.database import DatabaseManager

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(config.LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class NetworkAnalyzer:
    """网络分析类"""
    
    def __init__(self):
        """初始化网络分析器"""
        self.db_manager = DatabaseManager()
        self.networks = {}
        self.user_stances = {}
        self.community_results = {}
        self.polarization_metrics = {}
    
    def load_data(self):
        """从数据库加载数据"""
        try:
            if not self.db_manager.connect():
                logger.error("数据库连接失败")
                return False
            
            # 获取会话
            session = self.db_manager.Session()
            
            # 加载用户立场数据
            stance_query = text("SELECT anon_user_id, stance FROM user_stance")
            stances = session.execute(stance_query).fetchall()
            self.user_stances = {row[0]: row[1] for row in stances}
            
            # 加载互动数据
            interaction_query = text("SELECT source_anon_id, target_anon_id, interaction_type, weight FROM interaction_data")
            interactions = session.execute(interaction_query).fetchall()
            
            # 转换为DataFrame
            self.interaction_df = pd.DataFrame(interactions, columns=['source', 'target', 'type', 'weight'])
            
            session.close()
            self.db_manager.close()
            logger.info(f"成功加载数据：{len(self.user_stances)}个用户立场，{len(self.interaction_df)}条互动")
            return True
            
        except Exception as e:
            logger.error(f"数据加载失败：{str(e)}")
            self.db_manager.close()
            return False
    
    def build_networks(self):
        """构建不同类型的网络"""
        try:
            # 构建总体网络
            G = nx.DiGraph()
            
            # 添加节点（用户）
            for user_id, stance in self.user_stances.items():
                G.add_node(user_id, stance=stance)
            
            # 添加边（互动）
            for _, row in self.interaction_df.iterrows():
                source = row['source']
                target = row['target']
                weight = row['weight'] or 1.0
                
                # 只有当源和目标用户都存在时才添加边
                if source in G.nodes and target in G.nodes:
                    if G.has_edge(source, target):
                        G[source][target]['weight'] += weight
                    else:
                        G.add_edge(source, target, weight=weight, type=row['type'])
            
            self.networks['total'] = G
            logger.info(f"成功构建总体网络：{G.number_of_nodes()}个节点，{G.number_of_edges()}条边")
            
            # 构建回复网络（type=0）
            reply_df = self.interaction_df[self.interaction_df['type'] == 0]
            G_reply = self._build_subnetwork(reply_df, self.user_stances)
            self.networks['reply'] = G_reply
            logger.info(f"成功构建回复网络：{G_reply.number_of_nodes()}个节点，{G_reply.number_of_edges()}条边")
            
            # 构建转发网络（type=1）
            forward_df = self.interaction_df[self.interaction_df['type'] == 1]
            G_forward = self._build_subnetwork(forward_df, self.user_stances)
            self.networks['forward'] = G_forward
            logger.info(f"成功构建转发网络：{G_forward.number_of_nodes()}个节点，{G_forward.number_of_edges()}条边")
            
            return True
            
        except Exception as e:
            logger.error(f"网络构建失败：{str(e)}")
            return False
    
    def _build_subnetwork(self, df, user_stances):
        """构建子网"""
        G = nx.DiGraph()
        
        # 添加节点
        unique_users = set(df['source']).union(set(df['target']))
        for user_id in unique_users:
            if user_id in user_stances:
                G.add_node(user_id, stance=user_stances[user_id])
        
        # 添加边
        for _, row in df.iterrows():
            source = row['source']
            target = row['target']
            weight = row['weight'] or 1.0
            
            if source in G.nodes and target in G.nodes:
                if G.has_edge(source, target):
                    G[source][target]['weight'] += weight
                else:
                    G.add_edge(source, target, weight=weight)
        
        return G
    
    def calculate_node_features(self):
        """计算节点特征"""
        try:
            self.node_features = {}
            
            for network_name, G in self.networks.items():
                features = {}
                
                # 计算度
                features['degree'] = dict(G.degree())
                features['in_degree'] = dict(G.in_degree())
                features['out_degree'] = dict(G.out_degree())
                
                # 计算聚类系数（对于有向图使用弱连通分量的聚类系数）
                G_undirected = G.to_undirected()
                features['clustering'] = nx.clustering(G_undirected)
                
                # 计算中心性（只计算前100个节点以提高性能）
                if G.number_of_nodes() < 1000:
                    features['betweenness'] = nx.betweenness_centrality(G)
                    features['eigenvector'] = nx.eigenvector_centrality(G, max_iter=1000)
                else:
                    features['betweenness'] = nx.betweenness_centrality(G, k=100)
                    features['eigenvector'] = nx.eigenvector_centrality(G, max_iter=1000, tol=1e-3)
                
                self.node_features[network_name] = features
                logger.info(f"完成{network_name}网络的节点特征计算")
            
            return True
            
        except Exception as e:
            logger.error(f"节点特征计算失败：{str(e)}")
            return False
    
    def detect_communities(self):
        """社区检测（使用Louvain算法）"""
        try:
            for network_name, G in self.networks.items():
                # Louvain算法要求无向图
                G_undirected = G.to_undirected()
                
                # 执行社区检测
                communities = louvain_communities(G_undirected, weight='weight')
                
                # 为每个用户分配社区ID
                community_map = {}
                for i, community in enumerate(communities):
                    for user_id in community:
                        community_map[user_id] = i
                
                self.community_results[network_name] = {
                    'communities': communities,
                    'community_map': community_map,
                    'modularity': modularity(G_undirected, communities, weight='weight')
                }
                
                logger.info(f"{network_name}网络社区检测完成：{len(communities)}个社区，模块度={modularity(G_undirected, communities, weight='weight'):.4f}")
            
            return True
            
        except Exception as e:
            logger.error(f"社区检测失败：{str(e)}")
            return False
    
    def calculate_polarization_metrics(self, network_type='overall'):
        """计算极化指标并返回指定网络类型的结果"""
        try:
            # 如果指标尚未计算，则先计算所有网络的指标
            if not self.polarization_metrics:
                for network_name, G in self.networks.items():
                    metrics = {}
                    
                    # 计算立场 assortativity（同质性系数）
                    G_undirected = G.to_undirected()
                    assortativity = attribute_assortativity_coefficient(G_undirected, 'stance')
                    metrics['assortativity'] = assortativity
                    
                    # 计算E-I Index（内外群互动比）
                    ei_index = self._calculate_ei_index(G_undirected)
                    metrics['ei_index'] = ei_index
                    
                    # 获取社区信息
                    if network_name in self.community_results:
                        metrics['modularity'] = self.community_results[network_name]['modularity']
                        metrics['num_communities'] = len(self.community_results[network_name]['communities'])
                    
                    # 计算不同立场群体的互动矩阵
                    interaction_matrix = self._calculate_interaction_matrix(G)
                    metrics['interaction_matrix'] = interaction_matrix
                    
                    # 获取节点特征（聚类系数）
                    clustering_coefficient = nx.average_clustering(G_undirected, weight='weight')
                    metrics['clustering_coefficient'] = clustering_coefficient
                    
                    # 计算立场分布
                    stance_counts = {'support': 0, 'oppose': 0, 'neutral': 0}
                    for node in G.nodes():
                        stance = G.nodes[node]['stance']
                        if stance in stance_counts:
                            stance_counts[stance] += 1
                    metrics['stance_distribution'] = stance_counts
                    
                    self.polarization_metrics[network_name] = metrics
                    
                    logger.info(f"{network_name}网络极化指标计算完成：Assortativity={assortativity:.4f}, E-I Index={ei_index:.4f}")
            
            # 返回指定网络类型的指标
            if network_type in self.polarization_metrics:
                return self.polarization_metrics[network_type]
            else:
                return None
            
        except Exception as e:
            logger.error(f"极化指标计算失败：{str(e)}")
            return None
    
    def _calculate_ei_index(self, G):
        """计算E-I Index"""
        # 获取所有边
        edges = list(G.edges())
        if not edges:
            return 0
        
        # 计算内部边和外部边
        internal_edges = 0
        external_edges = 0
        
        for u, v in edges:
            u_stance = G.nodes[u]['stance']
            v_stance = G.nodes[v]['stance']
            
            if u_stance == v_stance:
                internal_edges += 1
            else:
                external_edges += 1
        
        # E-I Index = (外部边 - 内部边) / (外部边 + 内部边)
        if internal_edges + external_edges == 0:
            return 0
        
        return (external_edges - internal_edges) / (external_edges + internal_edges)
    
    def _calculate_interaction_matrix(self, G):
        """计算不同立场群体的互动矩阵"""
        stances = ['support', 'oppose', 'neutral']
        matrix = {}
        
        for s1 in stances:
            matrix[s1] = {}
            for s2 in stances:
                matrix[s1][s2] = 0
        
        # 遍历所有边
        for u, v, data in G.edges(data=True):
            u_stance = G.nodes[u]['stance']
            v_stance = G.nodes[v]['stance']
            
            if u_stance in stances and v_stance in stances:
                weight = data.get('weight', 1.0)
                matrix[u_stance][v_stance] += weight
        
        # 转换为列表格式，方便前端使用
        matrix_list = []
        for s1 in stances:
            row = []
            for s2 in stances:
                row.append(int(matrix[s1][s2]))
            matrix_list.append(row)
        
        return matrix_list
    
    def get_network_data(self, network_type='overall'):
        """获取网络数据，用于前端可视化"""
        try:
            # 如果网络尚未构建，则先构建网络
            if not self.networks:
                self.load_data()
                self.build_networks()
                self.detect_communities()
            
            if network_type not in self.networks:
                return {'nodes': [], 'edges': []}
            
            G = self.networks[network_type]
            
            # 转换节点数据
            nodes = []
            for node in G.nodes():
                node_data = {
                    'id': node,
                    'stance': G.nodes[node]['stance']
                }
                nodes.append(node_data)
            
            # 转换边数据
            edges = []
            for u, v, data in G.edges(data=True):
                edge_data = {
                    'from': u,
                    'to': v,
                    'type': data.get('type', 0),
                    'weight': data.get('weight', 1.0)
                }
                edges.append(edge_data)
            
            return {'nodes': nodes, 'edges': edges}
            
        except Exception as e:
            logger.error(f"获取网络数据失败：{str(e)}")
            return {'nodes': [], 'edges': []}
    
    def save_results(self, output_dir=None):
        """保存分析结果"""
        try:
            if not output_dir:
                output_dir = config.RESULTS_PATH
            
            # 创建输出目录
            os.makedirs(output_dir, exist_ok=True)
            
            # 保存网络结构
            for network_name, G in self.networks.items():
                nx.write_gml(G, os.path.join(output_dir, f'{network_name}_network.gml'))
                
                # 保存节点特征
                if network_name in self.node_features:
                    features = self.node_features[network_name]
                    feature_df = pd.DataFrame(features)
                    feature_df.to_csv(os.path.join(output_dir, f'{network_name}_node_features.csv'))
            
            # 保存极化指标
            metrics_df = pd.DataFrame(self.polarization_metrics).T
            metrics_df.to_csv(os.path.join(output_dir, 'polarization_metrics.csv'))
            
            logger.info(f"分析结果已保存到{output_dir}")
            return True
            
        except Exception as e:
            logger.error(f"结果保存失败：{str(e)}")
            return False
    
    def run_full_analysis(self):
        """运行完整的网络分析流程"""
        logger.info("开始网络分析流程")
        
        if not self.load_data():
            return False
            
        if not self.build_networks():
            return False
            
        if not self.calculate_node_features():
            return False
            
        if not self.detect_communities():
            return False
            
        if not self.calculate_polarization_metrics():
            return False
            
        if not self.save_results():
            return False
            
        logger.info("网络分析流程完成")
        return True


if __name__ == "__main__":
    """测试网络分析模块"""
    analyzer = NetworkAnalyzer()
    
    # 创建示例数据用于测试
    # 由于数据库中可能没有真实数据，我们创建一些测试数据
    test_data = {
        'user_stances': {
            'user1': 'support',
            'user2': 'support',
            'user3': 'oppose',
            'user4': 'oppose',
            'user5': 'neutral',
            'user6': 'support',
            'user7': 'oppose',
            'user8': 'neutral'
        },
        'interactions': [
            ('user1', 'user2', 0, 1.0),
            ('user2', 'user1', 1, 1.0),
            ('user1', 'user6', 0, 1.0),
            ('user3', 'user4', 0, 1.0),
            ('user4', 'user3', 1, 1.0),
            ('user3', 'user7', 0, 1.0),
            ('user5', 'user1', 0, 1.0),
            ('user5', 'user3', 0, 1.0),
            ('user8', 'user2', 0, 1.0),
            ('user8', 'user4', 0, 1.0)
        ]
    }
    
    # 使用测试数据
    analyzer.user_stances = test_data['user_stances']
    analyzer.interaction_df = pd.DataFrame(test_data['interactions'], columns=['source', 'target', 'type', 'weight'])
    
    # 执行分析
    analyzer.build_networks()
    analyzer.calculate_node_features()
    analyzer.detect_communities()
    analyzer.calculate_polarization_metrics()
    
    # 打印结果
    print("=== 网络分析测试结果 ===")
    for network_name, metrics in analyzer.polarization_metrics.items():
        print(f"\n{network_name}网络：")
        print(f"  Assortativity: {metrics['assortativity']:.4f}")
        print(f"  E-I Index: {metrics['ei_index']:.4f}")
        if 'modularity' in metrics:
            print(f"  Modularity: {metrics['modularity']:.4f}")
        
        print(f"  互动矩阵：")
        matrix = metrics['interaction_matrix']
        for s1 in matrix:
            row = [f"{matrix[s1][s2]}" for s2 in matrix[s1]]
            print(f"    {s1}: {' '.join(row)}")
    
    print("\n测试完成！")
