"""
用户极化分析系统
适配 users, texts, interactions 三表结构
"""

import sqlite3
import pandas as pd
import numpy as np
import networkx as nx
from sklearn.cluster import SpectralClustering, KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import PCA
from collections import defaultdict
from typing import Optional, Dict, List, Tuple
from datetime import datetime
from scipy import stats
import matplotlib.pyplot as plt
import warnings
warnings.filterwarnings('ignore')


# ==================== 配置 ====================

# 互动类型配置
INTERACTION_TYPES = {
    0: {'name': '回复', 'weight_factor': 2.5, 'sentiment_indicator': 'neutral'},
    1: {'name': '转发', 'weight_factor': 1.5, 'sentiment_indicator': 'positive'},
    2: {'name': '@提及', 'weight_factor': 2.0, 'sentiment_indicator': 'neutral'},
    3: {'name': '关注', 'weight_factor': 1.0, 'sentiment_indicator': 'positive'},
}

# 立场映射（将文本立场转换为数值）
STANCE_MAP = {
    'support': 1.0,      # 支持
    'oppose': -1.0,      # 反对
    'neutral': 0.0,      # 中立
    None: 0.0,           # 未知
    '': 0.0,
}


class PolarizationDataLoader:
    """
    极化分析数据加载器
    """
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        
    def get_connection(self):
        return sqlite3.connect(self.db_path)
    
    def get_table_stats(self) -> Dict:
        """获取各表统计信息"""
        conn = self.get_connection()
        stats = {}
        
        # users表统计
        cursor = conn.execute("SELECT COUNT(*) FROM users")
        stats['total_users'] = cursor.fetchone()[0]
        
        cursor = conn.execute("""
            SELECT stance, COUNT(*) as cnt 
            FROM users 
            WHERE stance IS NOT NULL AND stance != ''
            GROUP BY stance
        """)
        stats['user_stances'] = {row[0]: row[1] for row in cursor.fetchall()}
        
        # texts表统计
        cursor = conn.execute("SELECT COUNT(*) FROM texts")
        stats['total_texts'] = cursor.fetchone()[0]
        
        cursor = conn.execute("""
            SELECT 
                AVG(sentiment) as avg_sentiment,
                MIN(sentiment) as min_sentiment,
                MAX(sentiment) as max_sentiment
            FROM texts WHERE sentiment IS NOT NULL
        """)
        row = cursor.fetchone()
        stats['sentiment_stats'] = {
            'avg': row[0], 'min': row[1], 'max': row[2]
        }
        
        cursor = conn.execute("""
            SELECT stance, COUNT(*) as cnt 
            FROM texts 
            WHERE stance IS NOT NULL AND stance != ''
            GROUP BY stance
        """)
        stats['text_stances'] = {row[0]: row[1] for row in cursor.fetchall()}
        
        # interactions表统计
        cursor = conn.execute("SELECT COUNT(*) FROM interactions")
        stats['total_interactions'] = cursor.fetchone()[0]
        
        cursor = conn.execute("""
            SELECT type, COUNT(*) as cnt 
            FROM interactions 
            GROUP BY type
        """)
        stats['interaction_types'] = {row[0]: row[1] for row in cursor.fetchall()}
        
        cursor = conn.execute("""
            SELECT MIN(time), MAX(time) FROM interactions
        """)
        row = cursor.fetchone()
        stats['time_range'] = {'start': row[0], 'end': row[1]}
        
        conn.close()
        return stats
    
    def print_stats(self):
        """打印数据统计"""
        stats = self.get_table_stats()
        
        print("=" * 60)
        print("                 数据库统计信息")
        print("=" * 60)
        
        print(f"\n【用户表 users】")
        print(f"  总用户数: {stats['total_users']:,}")
        print(f"  用户立场分布:")
        for stance, count in stats.get('user_stances', {}).items():
            print(f"    - {stance}: {count:,}")
        
        print(f"\n【文本表 texts】")
        print(f"  总文本数: {stats['total_texts']:,}")
        if stats['sentiment_stats']['avg']:
            print(f"  情感得分: 平均={stats['sentiment_stats']['avg']:.3f}, "
                  f"范围=[{stats['sentiment_stats']['min']:.3f}, {stats['sentiment_stats']['max']:.3f}]")
        print(f"  文本立场分布:")
        for stance, count in stats.get('text_stances', {}).items():
            print(f"    - {stance}: {count:,}")
        
        print(f"\n【互动表 interactions】")
        print(f"  总互动数: {stats['total_interactions']:,}")
        print(f"  时间范围: {stats['time_range']['start']} ~ {stats['time_range']['end']}")
        print(f"  互动类型分布:")
        for type_id, count in stats.get('interaction_types', {}).items():
            type_name = INTERACTION_TYPES.get(type_id, {}).get('name', f'未知({type_id})')
            print(f"    - {type_name}: {count:,}")
        
        print("=" * 60)
        return stats
    
    def load_users(self) -> pd.DataFrame:
        """加载用户数据"""
        query = """
        SELECT 
            user_id,
            username,
            stance,
            activity_level,
            join_time
        FROM users
        """
        conn = self.get_connection()
        df = pd.read_sql_query(query, conn)
        conn.close()
        
        # 转换立场为数值
        df['stance_score'] = df['stance'].map(STANCE_MAP).fillna(0)
        
        print(f"加载用户: {len(df)} 条")
        return df
    
    def load_texts(
        self,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        user_ids: Optional[List[str]] = None
    ) -> pd.DataFrame:
        """加载文本数据"""
        query = """
        SELECT 
            text_id,
            user_id,
            content,
            post_time,
            sentiment,
            stance
        FROM texts
        WHERE content IS NOT NULL AND content != ''
        """
        params = []
        
        if start_time:
            query += " AND post_time >= ?"
            params.append(start_time)
        if end_time:
            query += " AND post_time <= ?"
            params.append(end_time)
        if user_ids:
            placeholders = ','.join(['?' for _ in user_ids])
            query += f" AND user_id IN ({placeholders})"
            params.extend(user_ids)
        
        conn = self.get_connection()
        df = pd.read_sql_query(query, conn, params=params)
        conn.close()
        
        # 转换立场为数值
        df['stance_score'] = df['stance'].map(STANCE_MAP).fillna(0)
        
        print(f"加载文本: {len(df)} 条, {df['user_id'].nunique()} 个用户")
        return df
    
    def load_interactions(
        self,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        interaction_types: Optional[List[int]] = None
    ) -> pd.DataFrame:
        """加载互动数据"""
        query = """
        SELECT 
            interaction_id,
            source_user,
            target_user,
            type,
            weight,
            time
        FROM interactions
        WHERE source_user != target_user
        """
        params = []
        
        if start_time:
            query += " AND time >= ?"
            params.append(start_time)
        if end_time:
            query += " AND time <= ?"
            params.append(end_time)
        if interaction_types:
            placeholders = ','.join(['?' for _ in interaction_types])
            query += f" AND type IN ({placeholders})"
            params.extend(interaction_types)
        
        conn = self.get_connection()
        df = pd.read_sql_query(query, conn, params=params)
        conn.close()
        
        print(f"加载互动: {len(df)} 条")
        return df
    
    def load_aggregated_network_data(
        self,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None
    ) -> pd.DataFrame:
        """
        加载聚合的网络数据（包含用户立场信息）
        这是极化分析的核心数据
        """
        query = """
        SELECT 
            i.source_user as source,
            i.target_user as target,
            i.type,
            SUM(i.weight) as total_weight,
            COUNT(*) as interaction_count,
            u1.stance as source_stance,
            u2.stance as target_stance,
            u1.activity_level as source_activity,
            u2.activity_level as target_activity
        FROM interactions i
        LEFT JOIN users u1 ON i.source_user = u1.user_id
        LEFT JOIN users u2 ON i.target_user = u2.user_id
        WHERE i.source_user != i.target_user
        """
        params = []
        
        if start_time:
            query += " AND i.time >= ?"
            params.append(start_time)
        if end_time:
            query += " AND i.time <= ?"
            params.append(end_time)
        
        query += " GROUP BY i.source_user, i.target_user, i.type"
        
        conn = self.get_connection()
        df = pd.read_sql_query(query, conn, params=params)
        conn.close()
        
        # 添加权重因子
        df['weight_factor'] = df['type'].apply(
            lambda x: INTERACTION_TYPES.get(x, {}).get('weight_factor', 1.0)
        )
        df['weight'] = df['total_weight'] * df['weight_factor']
        
        # 转换立场为数值
        df['source_stance_score'] = df['source_stance'].map(STANCE_MAP).fillna(0)
        df['target_stance_score'] = df['target_stance'].map(STANCE_MAP).fillna(0)
        
        # 计算立场一致性（用于推断互动情感）
        # 同立场互动倾向于正向，异立场互动倾向于负向
        df['stance_alignment'] = df['source_stance_score'] * df['target_stance_score']
        
        # 最终聚合（合并不同类型的互动）
        result = df.groupby(['source', 'target']).agg({
            'weight': 'sum',
            'interaction_count': 'sum',
            'source_stance': 'first',
            'target_stance': 'first',
            'source_stance_score': 'first',
            'target_stance_score': 'first',
            'stance_alignment': 'mean'
        }).reset_index()
        
        print(f"聚合网络数据: {len(result)} 条边")
        return result
    
    def load_user_text_features(
        self,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None
    ) -> pd.DataFrame:
        """
        加载用户的文本特征（聚合）
        用于观点分析
        """
        query = """
        SELECT 
            t.user_id,
            GROUP_CONCAT(t.content, ' ') as all_content,
            AVG(t.sentiment) as avg_sentiment,
            COUNT(*) as text_count,
            SUM(CASE WHEN t.stance = 'support' THEN 1 ELSE 0 END) as support_count,
            SUM(CASE WHEN t.stance = 'oppose' THEN 1 ELSE 0 END) as oppose_count,
            SUM(CASE WHEN t.stance = 'neutral' THEN 1 ELSE 0 END) as neutral_count,
            u.stance as user_stance
        FROM texts t
        LEFT JOIN users u ON t.user_id = u.user_id
        WHERE t.content IS NOT NULL AND t.content != ''
        """
        params = []
        
        if start_time:
            query += " AND t.post_time >= ?"
            params.append(start_time)
        if end_time:
            query += " AND t.post_time <= ?"
            params.append(end_time)
        
        query += " GROUP BY t.user_id"
        
        conn = self.get_connection()
        df = pd.read_sql_query(query, conn, params=params)
        conn.close()
        
        # 计算立场倾向得分
        df['stance_ratio'] = (df['support_count'] - df['oppose_count']) / (
            df['support_count'] + df['oppose_count'] + df['neutral_count'] + 1
        )
        
        print(f"加载用户文本特征: {len(df)} 个用户")
        return df


class PolarizationAnalyzer:
    """
    极化分析器
    """
    
    def __init__(self, random_state: int = 42):
        self.random_state = random_state
        self.graph = None
        self.communities = None
        self.user_stances = {}
        self.polarization_scores = {}
        np.random.seed(random_state)
    
    def build_network(
        self,
        network_df: pd.DataFrame,
        users_df: Optional[pd.DataFrame] = None
    ):
        """构建社交网络"""
        self.graph = nx.DiGraph()
        
        # 添加边
        for _, row in network_df.iterrows():
            source = str(row['source'])
            target = str(row['target'])
            
            self.graph.add_edge(
                source, target,
                weight=row.get('weight', 1.0),
                stance_alignment=row.get('stance_alignment', 0)
            )
        
        # 添加用户立场作为节点属性
        if users_df is not None:
            for _, row in users_df.iterrows():
                user_id = str(row['user_id'])
                if user_id in self.graph:
                    self.graph.nodes[user_id]['stance'] = row.get('stance', 'neutral')
                    self.graph.nodes[user_id]['stance_score'] = row.get('stance_score', 0)
                    self.user_stances[user_id] = row.get('stance_score', 0)
        
        # 从网络数据中补充立场信息
        for _, row in network_df.iterrows():
            source = str(row['source'])
            target = str(row['target'])
            
            if source in self.graph.nodes and 'stance' not in self.graph.nodes[source]:
                self.graph.nodes[source]['stance'] = row.get('source_stance', 'neutral')
                self.graph.nodes[source]['stance_score'] = row.get('source_stance_score', 0)
                self.user_stances[source] = row.get('source_stance_score', 0)
            
            if target in self.graph.nodes and 'stance' not in self.graph.nodes[target]:
                self.graph.nodes[target]['stance'] = row.get('target_stance', 'neutral')
                self.graph.nodes[target]['stance_score'] = row.get('target_stance_score', 0)
                self.user_stances[target] = row.get('target_stance_score', 0)
        
        print(f"\n网络构建完成:")
        print(f"  节点数: {self.graph.number_of_nodes()}")
        print(f"  边数: {self.graph.number_of_edges()}")
        print(f"  密度: {nx.density(self.graph):.6f}")
        
        # 统计立场分布
        stance_counts = defaultdict(int)
        for node in self.graph.nodes():
            stance = self.graph.nodes[node].get('stance', 'unknown')
            stance_counts[stance] += 1
        print(f"  节点立场分布: {dict(stance_counts)}")
        
        return self.graph
    
    def detect_communities(
        self,
        method: str = 'stance',
        n_communities: int = 2
    ) -> Dict:
        """
        社区检测
        
        Parameters:
        -----------
        method: 
            - 'stance': 基于用户立场直接划分（推荐，因为你有stance字段）
            - 'louvain': Louvain算法
            - 'spectral': 谱聚类
        """
        if self.graph is None:
            raise ValueError("请先构建网络")
        
        if method == 'stance':
            # 基于立场直接划分社区
            self.communities = {}
            for node in self.graph.nodes():
                stance = self.graph.nodes[node].get('stance', 'neutral')
                if stance == 'support':
                    self.communities[node] = 0
                elif stance == 'oppose':
                    self.communities[node] = 1
                else:
                    self.communities[node] = 2  # 中立/未知
            
            print(f"\n基于立场的社区划分:")
            
        elif method == 'louvain':
            try:
                import community as community_louvain
                undirected = self.graph.to_undirected()
                self.communities = community_louvain.best_partition(undirected)
                print(f"\nLouvain社区检测:")
            except ImportError:
                print("python-louvain未安装，改用基于立场的划分")
                return self.detect_communities(method='stance')
        
        elif method == 'spectral':
            undirected = self.graph.to_undirected()
            
            # 获取最大连通分量
            if not nx.is_connected(undirected):
                largest_cc = max(nx.connected_components(undirected), key=len)
                undirected = undirected.subgraph(largest_cc).copy()
            
            nodes = list(undirected.nodes())
            adj_matrix = nx.adjacency_matrix(undirected).toarray()
            adj_matrix = adj_matrix + np.eye(len(adj_matrix)) * 0.01
            
            clustering = SpectralClustering(
                n_clusters=n_communities,
                affinity='precomputed',
                random_state=self.random_state
            )
            labels = clustering.fit_predict(adj_matrix)
            self.communities = {node: int(label) for node, label in zip(nodes, labels)}
            print(f"\n谱聚类社区检测:")
        
        # 统计社区
        community_sizes = defaultdict(int)
        for node, comm in self.communities.items():
            community_sizes[comm] += 1
        
        for comm, size in sorted(community_sizes.items(), key=lambda x: -x[1]):
            print(f"  社区 {comm}: {size} 用户")
        
        return self.communities
    
    # ==================== 极化度量方法 ====================
    
    def calculate_stance_polarization(self) -> float:
        """
        基于立场的极化度量
        衡量用户立场的两极化程度
        """
        stance_scores = list(self.user_stances.values())
        
        if not stance_scores:
            return 0.0
        
        stance_scores = [s for s in stance_scores if s != 0]  # 排除中立
        
        if len(stance_scores) < 2:
            return 0.0
        
        # 计算立场分布的双峰性
        support_count = sum(1 for s in stance_scores if s > 0)
        oppose_count = sum(1 for s in stance_scores if s < 0)
        total = support_count + oppose_count
        
        if total == 0:
            return 0.0
        
        # 极化 = 两个阵营都有相当数量的人
        # 使用熵来衡量（接近50-50时极化最高）
        p_support = support_count / total
        p_oppose = oppose_count / total
        
        # 归一化的极化指数
        # 当p=0.5时最大，当p=0或1时最小
        polarization = 4 * p_support * p_oppose  # 范围 [0, 1]
        
        self.polarization_scores['stance_polarization'] = polarization
        
        print(f"\n立场极化分析:")
        print(f"  支持方: {support_count} ({p_support*100:.1f}%)")
        print(f"  反对方: {oppose_count} ({p_oppose*100:.1f}%)")
        print(f"  立场极化指数: {polarization:.4f}")
        
        return polarization
    
    def calculate_network_polarization(self) -> Dict[str, float]:
        """
        计算网络结构极化指标
        """
        if self.communities is None:
            self.detect_communities()
        
        results = {}
        
        # 1. 模块度
        undirected = self.graph.to_undirected()
        community_sets = defaultdict(set)
        for node, comm in self.communities.items():
            if node in undirected:
                community_sets[comm].add(node)
        
        communities_list = [c for c in community_sets.values() if len(c) > 0]
        
        try:
            modularity = nx.community.modularity(undirected, communities_list)
        except:
            modularity = 0.0
        
        results['modularity'] = modularity
        self.polarization_scores['modularity'] = modularity
        
        # 2. E-I 指数
        internal = 0
        external = 0
        
        for u, v in self.graph.edges():
            comm_u = self.communities.get(u)
            comm_v = self.communities.get(v)
            if comm_u is None or comm_v is None:
                continue
            if comm_u == comm_v:
                internal += 1
            else:
                external += 1
        
        total = internal + external
        if total > 0:
            ei_index = (external - internal) / total
            ei_polarization = -ei_index
        else:
            ei_polarization = 0.0
        
        results['ei_index'] = ei_polarization
        self.polarization_scores['ei_index'] = ei_polarization
        
        print(f"\n网络结构极化:")
        print(f"  模块度: {modularity:.4f}")
        print(f"  内部边: {internal}, 外部边: {external}")
        print(f"  E-I极化指数: {ei_polarization:.4f}")
        
        return results
    
    def calculate_cross_stance_interaction(self) -> Dict[str, float]:
        """
        分析跨立场互动模式
        这是极化分析的核心指标之一
        """
        # 统计同立场和跨立场互动
        same_stance_count = 0
        cross_stance_count = 0
        same_stance_weight = 0
        cross_stance_weight = 0
        
        stance_interaction_matrix = defaultdict(lambda: defaultdict(int))
        
        for u, v, data in self.graph.edges(data=True):
            u_stance = self.graph.nodes[u].get('stance', 'neutral')
            v_stance = self.graph.nodes[v].get('stance', 'neutral')
            weight = data.get('weight', 1)
            
            stance_interaction_matrix[u_stance][v_stance] += 1
            
            if u_stance == v_stance:
                same_stance_count += 1
                same_stance_weight += weight
            else:
                cross_stance_count += 1
                cross_stance_weight += weight
        
        total = same_stance_count + cross_stance_count
        
        if total == 0:
            return {'cross_stance_ratio': 0, 'echo_chamber_index': 0}
        
        # 跨立场互动比例
        cross_ratio = cross_stance_count / total
        
        # 回声室指数（同立场互动占比越高，回声室效应越强）
        echo_chamber_index = same_stance_count / total
        
        results = {
            'cross_stance_ratio': cross_ratio,
            'echo_chamber_index': echo_chamber_index,
            'same_stance_count': same_stance_count,
            'cross_stance_count': cross_stance_count
        }
        
        self.polarization_scores['echo_chamber'] = echo_chamber_index
        self.polarization_scores['cross_stance_ratio'] = cross_ratio
        
        print(f"\n跨立场互动分析:")
        print(f"  同立场互动: {same_stance_count} ({same_stance_count/total*100:.1f}%)")
        print(f"  跨立场互动: {cross_stance_count} ({cross_stance_count/total*100:.1f}%)")
        print(f"  回声室指数: {echo_chamber_index:.4f}")
        
        # 打印互动矩阵
        print(f"\n  立场互动矩阵:")
        stances = ['support', 'oppose', 'neutral']
        print(f"  {'':>10}", end='')
        for s in stances:
            print(f"{s:>10}", end='')
        print()
        for s1 in stances:
            print(f"  {s1:>10}", end='')
            for s2 in stances:
                count = stance_interaction_matrix[s1][s2]
                print(f"{count:>10}", end='')
            print()
        
        return results
    
    def calculate_rwc(self, n_walks: int = 1000, walk_length: int = 10) -> float:
        """随机游走争议性"""
        if self.communities is None:
            self.detect_communities()
        
        # 获取两个主要社区
        community_nodes = defaultdict(list)
        for node, comm in self.communities.items():
            if node in self.graph:
                community_nodes[comm].append(node)
        
        # 排除中立社区，选择支持和反对两个主要社区
        main_communities = sorted(
            [(c, nodes) for c, nodes in community_nodes.items() if c != 2],
            key=lambda x: len(x[1]),
            reverse=True
        )
        
        if len(main_communities) < 2:
            print("警告: 主要社区不足2个")
            return 0.0
        
        comm_a, nodes_a = main_communities[0]
        comm_b, nodes_b = main_communities[1]
        
        undirected = self.graph.to_undirected()
        nodes_a_set = set(nodes_a)
        nodes_b_set = set(nodes_b)
        
        def random_walk(start, length):
            current = start
            for _ in range(length):
                neighbors = list(undirected.neighbors(current))
                if not neighbors:
                    break
                current = np.random.choice(neighbors)
            return current
        
        # A→B
        a_to_b = sum(1 for _ in range(n_walks) 
                    if random_walk(np.random.choice(nodes_a), walk_length) in nodes_b_set)
        p_a_to_b = a_to_b / n_walks
        
        # B→A
        b_to_a = sum(1 for _ in range(n_walks)
                    if random_walk(np.random.choice(nodes_b), walk_length) in nodes_a_set)
        p_b_to_a = b_to_a / n_walks
        
        rwc = max(0, min(1, 1 - p_a_to_b - p_b_to_a))
        
        self.polarization_scores['rwc'] = rwc
        
        print(f"\n随机游走争议性(RWC):")
        print(f"  社区A→B概率: {p_a_to_b:.4f}")
        print(f"  社区B→A概率: {p_b_to_a:.4f}")
        print(f"  RWC: {rwc:.4f}")
        
        return rwc
    
    def calculate_sentiment_polarization(self, texts_df: pd.DataFrame) -> float:
        """
        基于情感的极化分析
        分析不同立场群体的情感差异
        """
        if 'sentiment' not in texts_df.columns:
            return 0.0
        
        # 按立场分组统计情感
        stance_sentiments = texts_df.groupby('stance')['sentiment'].agg(['mean', 'std', 'count'])
        
        print(f"\n情感极化分析:")
        print(stance_sentiments)
        
        # 计算支持方和反对方的情感差异
        support_sentiment = texts_df[texts_df['stance'] == 'support']['sentiment'].mean()
        oppose_sentiment = texts_df[texts_df['stance'] == 'oppose']['sentiment'].mean()
        
        if pd.isna(support_sentiment) or pd.isna(oppose_sentiment):
            return 0.0
        
        # 情感极化 = 情感差异的绝对值
        sentiment_gap = abs(support_sentiment - oppose_sentiment)
        
        # 归一化（假设情感范围是 [-1, 1]）
        polarization = min(sentiment_gap / 2.0, 1.0)
        
        self.polarization_scores['sentiment'] = polarization
        
        print(f"  支持方平均情感: {support_sentiment:.4f}")
        print(f"  反对方平均情感: {oppose_sentiment:.4f}")
        print(f"  情感极化指数: {polarization:.4f}")
        
        return polarization
    
    def calculate_opinion_polarization(self, user_text_features: pd.DataFrame) -> float:
        """
        基于观点的极化分析
        使用文本内容进行观点空间分析
        """
        if 'all_content' not in user_text_features.columns:
            return 0.0
        
        # 过滤有效数据
        valid_df = user_text_features[
            user_text_features['all_content'].notna() & 
            (user_text_features['all_content'].str.len() > 10)
        ].copy()
        
        if len(valid_df) < 10:
            print("有效文本数据不足")
            return 0.0
        
        # TF-IDF向量化
        try:
            vectorizer = TfidfVectorizer(max_features=500, stop_words='english')
            tfidf_matrix = vectorizer.fit_transform(valid_df['all_content'])
            
            # PCA降维
            pca = PCA(n_components=min(20, tfidf_matrix.shape[1]))
            opinion_vectors = pca.fit_transform(tfidf_matrix.toarray())
            
            # K-means聚类找观点群体
            kmeans = KMeans(n_clusters=2, random_state=self.random_state, n_init=10)
            clusters = kmeans.fit_predict(opinion_vectors)
            
            # 计算群体间距离和群体内距离
            center_0 = opinion_vectors[clusters == 0].mean(axis=0)
            center_1 = opinion_vectors[clusters == 1].mean(axis=0)
            
            inter_distance = np.linalg.norm(center_0 - center_1)
            
            intra_0 = np.mean([np.linalg.norm(x - center_0) for x in opinion_vectors[clusters == 0]])
            intra_1 = np.mean([np.linalg.norm(x - center_1) for x in opinion_vectors[clusters == 1]])
            intra_distance = (intra_0 + intra_1) / 2
            
            # 极化指数
            polarization = inter_distance / (inter_distance + intra_distance + 0.001)
            
            self.polarization_scores['opinion'] = polarization
            
            print(f"\n观点极化分析:")
            print(f"  群体间距离: {inter_distance:.4f}")
            print(f"  群体内距离: {intra_distance:.4f}")
            print(f"  观点极化指数: {polarization:.4f}")
            
            return polarization
            
        except Exception as e:
            print(f"观点分析出错: {e}")
            return 0.0
    
    def calculate_comprehensive_score(
        self,
        texts_df: Optional[pd.DataFrame] = None,
        user_text_features: Optional[pd.DataFrame] = None,
        weights: Optional[Dict] = None
    ) -> Tuple[float, Dict]:
        """
        计算综合极化指数
        """
        print("\n" + "=" * 60)
        print("             计算综合极化指标")
        print("=" * 60)
        
        # 计算各项指标
        self.calculate_stance_polarization()
        self.calculate_network_polarization()
        self.calculate_cross_stance_interaction()
        self.calculate_rwc()
        
        if texts_df is not None:
            self.calculate_sentiment_polarization(texts_df)
        
        if user_text_features is not None:
            self.calculate_opinion_polarization(user_text_features)
        
        # 默认权重
        if weights is None:
            weights = {
                'stance_polarization': 0.20,  # 立场极化
                'modularity': 0.15,           # 网络模块度
                'ei_index': 0.15,             # E-I指数
                'echo_chamber': 0.20,         # 回声室效应
                'rwc': 0.15,                  # 随机游走争议性
                'sentiment': 0.10,            # 情感极化
                'opinion': 0.05,              # 观点极化
            }
        
        # 归一化各指标
        normalized = {}
        
        for key, value in self.polarization_scores.items():
            if key == 'modularity':
                normalized[key] = (value + 0.5) / 1.5
            elif key == 'ei_index':
                normalized[key] = (value + 1) / 2
            elif key in ['rwc', 'stance_polarization', 'echo_chamber', 'sentiment', 'opinion']:
                normalized[key] = value
            elif key == 'cross_stance_ratio':
                continue  # 跳过，用echo_chamber代替
        
        # 加权平均
        total_weight = 0
        weighted_sum = 0
        
        for key, score in normalized.items():
            if key in weights and not pd.isna(score):
                weighted_sum += score * weights[key]
                total_weight += weights[key]
        
        comprehensive = weighted_sum / total_weight if total_weight > 0 else 0
        self.polarization_scores['comprehensive'] = comprehensive
        
        return comprehensive, self.polarization_scores
    
    def generate_report(self) -> str:
        """生成详细报告"""
        lines = []
        lines.append("=" * 70)
        lines.append("                      用户极化分析报告")
        lines.append("=" * 70)
        lines.append("")
        
        # 网络信息
        lines.append("┌" + "─" * 68 + "┐")
        lines.append("│ 【1. 网络基本信息】" + " " * 47 + "│")
        lines.append("├" + "─" * 68 + "┤")
        if self.graph:
            lines.append(f"│   节点数量: {self.graph.number_of_nodes():>10,}" + " " * 42 + "│")
            lines.append(f"│   边数量:   {self.graph.number_of_edges():>10,}" + " " * 42 + "│")
            lines.append(f"│   网络密度: {nx.density(self.graph):>10.6f}" + " " * 42 + "│")
            
            # 立场分布
            stance_counts = defaultdict(int)
            for node in self.graph.nodes():
                stance = self.graph.nodes[node].get('stance', 'unknown')
                stance_counts[stance] += 1
            
            lines.append("│" + " " * 68 + "│")
            lines.append("│   用户立场分布:" + " " * 50 + "│")
            for stance, count in sorted(stance_counts.items()):
                pct = count / self.graph.number_of_nodes() * 100
                lines.append(f"│     - {stance:>10}: {count:>6} ({pct:>5.1f}%)" + " " * 30 + "│")
        lines.append("└" + "─" * 68 + "┘")
        lines.append("")
        
        # 极化指标
        lines.append("┌" + "─" * 68 + "┐")
        lines.append("│ 【2. 极化度量指标】" + " " * 47 + "│")
        lines.append("├" + "─" * 68 + "┤")
        
        indicators = [
            ('stance_polarization', '立场极化指数', '衡量群体立场的两极化程度'),
            ('modularity', '网络模块度', '衡量社区结构的紧密程度'),
            ('ei_index', 'E-I极化指数', '衡量跨社区交互的稀疏程度'),
            ('echo_chamber', '回声室指数', '衡量同质化交流的程度'),
            ('rwc', '随机游走争议性', '衡量群体间信息流通难度'),
            ('sentiment', '情感极化指数', '衡量不同群体情感差异'),
            ('opinion', '观点极化指数', '衡量观点空间的分化程度'),
        ]
        
        for key, name, desc in indicators:
            if key in self.polarization_scores:
                score = self.polarization_scores[key]
                bar = "█" * int(score * 20) + "░" * (20 - int(score * 20))
                lines.append(f"│   {name}: {score:.4f}  [{bar}]" + " " * 5 + "│")
        
        lines.append("└" + "─" * 68 + "┘")
        lines.append("")
        
        # 综合评估
        lines.append("┌" + "─" * 68 + "┐")
        lines.append("│ 【3. 综合评估】" + " " * 51 + "│")
        lines.append("├" + "─" * 68 + "┤")
        
        if 'comprehensive' in self.polarization_scores:
            score = self.polarization_scores['comprehensive']
            bar = "█" * int(score * 30) + "░" * (30 - int(score * 30))
            lines.append(f"│   综合极化指数: {score:.4f}  [{bar}]   │")
            lines.append("│" + " " * 68 + "│")
            
            if score >= 0.7:
                lines.append("│   ⚠️  评估结论: 【高度极化】" + " " * 36 + "│")
                lines.append("│" + " " * 68 + "│")
                lines.append("│   该用户群体呈现严重的极化特征:" + " " * 32 + "│")
                lines.append("│   • 群体间对立明显，跨群体交流稀少" + " " * 28 + "│")
                lines.append("│   • 存在强烈的回声室效应" + " " * 38 + "│")
                lines.append("│   • 不同立场群体间情感对立" + " " * 36 + "│")
                lines.append("│" + " " * 68 + "│")
                lines.append("│   建议措施:" + " " * 54 + "│")
                lines.append("│   • 促进跨群体对话，推荐多元化内容" + " " * 26 + "│")
                lines.append("│   • 引入中立观点，打破信息茧房" + " " * 30 + "│")
            elif score >= 0.4:
                lines.append("│   ⚡ 评估结论: 【中度极化】" + " " * 36 + "│")
                lines.append("│" + " " * 68 + "│")
                lines.append("│   用户群体存在明显的观点分化趋势:" + " " * 28 + "│")
                lines.append("│   • 社区边界逐渐形成" + " " * 42 + "│")
                lines.append("│   • 同质化交流倾向增强" + " " * 40 + "│")
                lines.append("│" + " " * 68 + "│")
                lines.append("│   建议措施:" + " " * 54 + "│")
                lines.append("│   • 监控极化趋势，预防进一步恶化" + " " * 28 + "│")
                lines.append("│   • 适度推荐不同观点的内容" + " " * 36 + "│")
            else:
                lines.append("│   ✅ 评估结论: 【轻度极化】" + " " * 36 + "│")
                lines.append("│" + " " * 68 + "│")
                lines.append("│   用户群体整体呈现健康的讨论氛围:" + " " * 28 + "│")
                lines.append("│   • 不同观点之间存在交流" + " " * 38 + "│")
                lines.append("│   • 信息流通相对自由" + " " * 42 + "│")
                lines.append("│" + " " * 68 + "│")
                lines.append("│   建议: 保持现状，继续促进多元交流" + " " * 26 + "│")
        
        lines.append("└" + "─" * 68 + "┘")
        lines.append("")
        lines.append("=" * 70)
        
        report = "\n".join(lines)
        print(report)
        return report


# ==================== 主函数 ====================

def run_polarization_analysis(
    db_path: str,
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
    community_method: str = 'stance'
) -> Tuple[PolarizationAnalyzer, Dict]:
    """
    运行完整的极化分析
    
    Parameters:
    -----------
    db_path: 数据库文件路径
    start_time: 开始时间 (可选)
    end_time: 结束时间 (可选)
    community_method: 社区检测方法 ('stance', 'louvain', 'spectral')
    
    Returns:
    --------
    analyzer: 分析器对象
    results: 分析结果
    """
    
    print("=" * 70)
    print("                   用户极化分析系统")
    print("=" * 70)
    print(f"数据库路径: {db_path}")
    print(f"时间范围: {start_time or '不限'} ~ {end_time or '不限'}")
    print(f"社区检测方法: {community_method}")
    print("=" * 70)
    
    # 1. 加载数据
    loader = PolarizationDataLoader(db_path)
    loader.print_stats()
    
    # 加载用户数据
    users_df = loader.load_users()
    
    # 加载网络数据
    network_df = loader.load_aggregated_network_data(
        start_time=start_time,
        end_time=end_time
    )
    
    if network_df.empty:
        print("错误: 没有互动数据")
        return None, None
    
    # 加载文本数据
    texts_df = loader.load_texts(start_time=start_time, end_time=end_time)
    
    # 加载用户文本特征
    user_text_features = loader.load_user_text_features(
        start_time=start_time,
        end_time=end_time
    )
    
    # 2. 构建分析器
    analyzer = PolarizationAnalyzer()
    
    # 3. 构建网络
    analyzer.build_network(network_df, users_df)
    
    # 4. 社区检测
    analyzer.detect_communities(method=community_method)
    
    # 5. 计算综合极化指标
    comprehensive, scores = analyzer.calculate_comprehensive_score(
        texts_df=texts_df,
        user_text_features=user_text_features
    )
    
    # 6. 生成报告
    report = analyzer.generate_report()
    
    results = {
        'comprehensive': comprehensive,
        'scores': scores,
        'report': report,
        'network_stats': {
            'nodes': analyzer.graph.number_of_nodes(),
            'edges': analyzer.graph.number_of_edges(),
            'density': nx.density(analyzer.graph)
        }
    }
    
    return analyzer, results


# ==================== 使用示例 ====================

if __name__ == "__main__":
    
    # 配置
    DB_PATH = "src/user_polarization/test.db"
    
    # 运行分析
    analyzer, results = run_polarization_analysis(
        db_path=DB_PATH,
        start_time="2023-01-01 00:00:00",  # 可选
        end_time=None,                      # 可选
        community_method='stance'           # 推荐使用stance，因为你有立场数据
    )
    
    if results:
        print(f"\n分析完成！综合极化指数: {results['comprehensive']:.4f}")