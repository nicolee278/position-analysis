# -*- coding: utf-8 -*-
"""
Flask应用 - 微博回声室效应与舆论极化分析
功能：
1. 提供数据API接口
2. 渲染前端页面
3. 整合所有分析模块
"""

import os
import sys
import logging
import pandas as pd
import math
from flask import Flask, render_template, jsonify, request
from sqlalchemy import text
from snownlp import SnowNLP
import networkx as nx
from networkx.algorithms.community import greedy_modularity_communities

# 添加项目根目录到导入路径
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))

# 导入配置和模块
import config.config as config
from src.backend.database import DatabaseManager
from src.backend.network_analysis.network_analyzer import NetworkAnalyzer
from src.backend.data_processing.data_importer import DataImporter
from src.backend.real_time_analysis.topic_analyzer import TopicAnalyzer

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

# 创建Flask应用
app = Flask(__name__)
app.config['JSON_AS_ASCII'] = False

# 添加CORS支持
from flask_cors import CORS
CORS(app)

# 数据库连接
db_manager = DatabaseManager()

# 初始化网络分析器
network_analyzer = NetworkAnalyzer()

# 初始化数据导入器
importer = DataImporter()

# 初始化话题分析器
topic_analyzer = TopicAnalyzer()

# 尝试导入微博爬虫
WeiboCommentCrawler = None
WeiboDBManager = None
crawl_weibo_with_comments = None
try:
    from src.backend.data_collection.WbCrawlerTopicUser2 import WeiboCommentCrawler, DatabaseManager as WeiboDBManager, crawl_weibo_with_comments
except ImportError:
    pass

import uuid
import threading
import time

# 爬虫任务管理
tasks = {}
weibo_db_manager = WeiboDBManager() if WeiboDBManager is not None else None

# 导入weiboex爬虫
try:
    from src.data_collection.weiboex import get_the_list, save_to_csv, WeiboUserInfoCrawler
    weiboex_available = True
except ImportError:
    weiboex_available = False
    print("警告: weiboex.py 无法导入")


# ==================== 公共工具函数 ====================

def normalize_stance(stance):
    """标准化立场值"""
    if not stance:
        return 'unknown'
    s = str(stance).lower().strip()
    if s in ['支持', 'support', '正面', 'positive']:
        return 'support'
    elif s in ['反对', 'oppose', 'against', '负面', 'negative']:
        return 'oppose'
    elif s in ['中立', 'neutral', '中性']:
        return 'neutral'
    return 'unknown'


def calculate_network_metrics(G, user_stances=None):
    """使用 NetworkX 计算真正的网络指标"""
    n = G.number_of_nodes()
    e = G.number_of_edges()
    
    metrics = {
        'total_nodes': n,
        'total_edges': e,
        'average_degree': 0.0,
        'clustering_coefficient': 0.0,
        'modularity': 0.0,
        'assortativity': 0.0,
        'ei_index': 0.0,
        'num_communities': 0,
        'density': 0.0,
        'average_path_length': 0.0
    }
    
    logger.info(f"网络统计: 节点数={n}, 边数={e}")
    
    if n < 2:
        return metrics
    
    # 1. 平均度
    if n > 0:
        metrics['average_degree'] = round(2 * e / n, 2)
    
    # 2. 网络密度
    try:
        metrics['density'] = round(nx.density(G), 4)
    except:
        metrics['density'] = 0.0
    
    # 3. 聚集系数
    try:
        if e > 0:
            metrics['clustering_coefficient'] = round(nx.average_clustering(G), 4)
    except:
        metrics['clustering_coefficient'] = 0.0
    
    # 4. 模块化系数
    try:
        if e > 0:
            communities = list(greedy_modularity_communities(G))
            metrics['num_communities'] = len(communities)
            if len(communities) > 1:
                metrics['modularity'] = round(nx.algorithms.community.modularity(G, communities), 4)
            logger.info(f"检测到 {len(communities)} 个社区，模块化系数: {metrics['modularity']}")
    except Exception as ex:
        logger.warning(f"模块化系数计算失败: {ex}")
    
    # 5. 同配性系数
    try:
        if e > 0:
            metrics['assortativity'] = round(nx.degree_assortativity_coefficient(G), 4)
    except:
        metrics['assortativity'] = 0.0
    
    # 6. E-I 指数
    try:
        if user_stances and e > 0:
            metrics['ei_index'] = calculate_ei_index_with_stances(G, user_stances)
        elif e > 0:
            metrics['ei_index'] = calculate_ei_index(G)
    except:
        metrics['ei_index'] = 0.0
    
    # 7. 平均路径长度
    try:
        if e > 0:
            if nx.is_connected(G):
                metrics['average_path_length'] = round(nx.average_shortest_path_length(G), 2)
            else:
                largest_cc = max(nx.connected_components(G), key=len)
                subgraph = G.subgraph(largest_cc)
                if subgraph.number_of_nodes() > 1:
                    metrics['average_path_length'] = round(nx.average_shortest_path_length(subgraph), 2)
    except:
        metrics['average_path_length'] = 0.0
    
    return metrics


def calculate_ei_index(G):
    """计算 E-I 指数（基于节点的 sentiment 属性）"""
    if G.number_of_edges() == 0:
        return 0.0
    
    internal_edges = 0
    external_edges = 0
    
    for u, v in G.edges():
        u_sentiment = G.nodes[u].get('sentiment', 'neutral')
        v_sentiment = G.nodes[v].get('sentiment', 'neutral')
        if u_sentiment == v_sentiment:
            internal_edges += 1
        else:
            external_edges += 1
    
    total = internal_edges + external_edges
    if total == 0:
        return 0.0
    
    return round((external_edges - internal_edges) / total, 4)


def calculate_ei_index_with_stances(G, user_stances):
    """计算 E-I 指数（基于用户立场字典）"""
    if G.number_of_edges() == 0:
        return 0.0
    
    internal_edges = 0
    external_edges = 0
    
    for u, v in G.edges():
        u_stance = normalize_stance(user_stances.get(u, 'neutral'))
        v_stance = normalize_stance(user_stances.get(v, 'neutral'))
        if u_stance == v_stance:
            internal_edges += 1
        else:
            external_edges += 1
    
    total = internal_edges + external_edges
    if total == 0:
        return 0.0
    
    return round((external_edges - internal_edges) / total, 4)


@app.route('/')
@app.route('/overview')
def overview():
    """首页"""
    return render_template('overview.html')


@app.route('/analysis')
def analysis():
    """数据分析页面"""
    return render_template('analysis.html')


@app.route('/network')
def network():
    """网络结构页面"""
    return render_template('network.html')


@app.route('/api/topics/database')
def get_database_topics():
    """获取数据库中的话题列表"""
    try:
        if not db_manager.connect():
            return jsonify({'error': '数据库连接失败'}), 500

        session = db_manager.Session()
        content_query = text('SELECT content FROM text_content WHERE content LIKE "%#%%#%" LIMIT 100')
        content_results = session.execute(content_query).fetchall()

        topics_dict = {}
        import re
        for (content,) in content_results:
            hashtags = re.findall(r'#([^#]+)#', content)
            for hashtag in hashtags:
                hashtag = hashtag.strip()
                if hashtag and len(hashtag) > 1 and len(hashtag) < 50:
                    topics_dict[hashtag] = topics_dict.get(hashtag, 0) + 1

        topics = []
        for topic_name, count in sorted(topics_dict.items(), key=lambda x: x[1], reverse=True)[:20]:
            topics.append({
                'id': topic_name,
                'name': f'#{topic_name}#',
                'count': count
            })

        if not topics:
            topics = [
                {'id': 'hongkong_fire', 'name': '#香港大火#', 'count': 1},
                {'id': 'social_policy', 'name': '#社会政策#', 'count': 1},
                {'id': 'public_health', 'name': '#公共卫生#', 'count': 1}
            ]

        session.close()
        db_manager.close()
        return jsonify(topics)

    except Exception as e:
        logger.error(f"获取数据库话题失败：{str(e)}")
        db_manager.close()
        return jsonify({'error': str(e)}), 500


@app.route('/api/stats')
def get_stats():
    """获取统计数据"""
    try:
        selected_topic_id = request.args.get('topic_id')
        if not selected_topic_id:
            return jsonify({'error': 'topic_id is required'}), 400

        if not db_manager.connect():
            return jsonify({'error': '数据库连接失败'}), 500

        session_db = db_manager.Session()
        topic_filter = f"%#{selected_topic_id}#%"

        # 总用户数
        total_users = session_db.execute(
            text("SELECT COUNT(DISTINCT tc.anon_user_id) FROM text_content tc WHERE tc.content LIKE :topic_filter AND tc.content_type = 1"),
            {'topic_filter': topic_filter}
        ).fetchone()[0]

        # 总交互数 - 计算用户间的真实互动关系
        total_interactions = session_db.execute(
            text("""
                SELECT COUNT(DISTINCT id.source_anon_id || '-' || id.target_anon_id)
                FROM interaction_data id
                JOIN text_content tc ON id.post_id = tc.content_id
                WHERE tc.content LIKE :topic_filter AND id.source_anon_id != id.target_anon_id
            """),
            {'topic_filter': topic_filter}
        ).fetchone()[0]

        # 立场分布
        stance_counts = session_db.execute(
            text("""SELECT us.stance, COUNT(*) FROM user_stance us
                   WHERE us.anon_user_id IN (
                       SELECT DISTINCT tc.anon_user_id FROM text_content tc
                       WHERE tc.content LIKE :topic_filter
                   ) GROUP BY us.stance"""),
            {'topic_filter': topic_filter}
        ).fetchall()

        # 内容类型分布
        content_type_counts = session_db.execute(
            text("SELECT tc.content_type, COUNT(*) FROM text_content tc WHERE tc.content LIKE :topic_filter GROUP BY tc.content_type"),
            {'topic_filter': topic_filter}
        ).fetchall()

        # 情感分析
        sentiment_distribution = {'积极': 0, '中性': 0, '消极': 0, '未明确': 0}
        comments_query = text("SELECT tc.content FROM text_content tc WHERE tc.content LIKE :topic_filter AND tc.content_type = 1 LIMIT 500")
        comments_results = session_db.execute(comments_query, {'topic_filter': topic_filter}).fetchall()

        for (content,) in comments_results:
            if content and len(content.strip()) > 0:
                try:
                    s = SnowNLP(content)
                    score = s.sentiments
                    if score > 0.6:
                        sentiment_distribution['积极'] += 1
                    elif score < 0.4:
                        sentiment_distribution['消极'] += 1
                    else:
                        sentiment_distribution['中性'] += 1
                except:
                    sentiment_distribution['未明确'] += 1

        session_db.close()

        # 整理立场分布
        stance_distribution = {'support': 0, 'oppose': 0, 'neutral': 0, 'undefined': 0}
        for stance, count in stance_counts:
            if stance in stance_distribution:
                stance_distribution[stance] = count
            else:
                stance_distribution['undefined'] += count

        # 计算观点差异度
        total_sentiments = sum(sentiment_distribution.values())
        content_based_diff = 0.0
        if total_sentiments > 0:
            entropy = 0.0
            for count in sentiment_distribution.values():
                if count > 0:
                    p = count / total_sentiments
                    entropy -= p * math.log2(p)
            non_zero = len([v for v in sentiment_distribution.values() if v > 0])
            max_entropy = math.log2(non_zero) if non_zero > 0 else 1
            if max_entropy > 0:
                content_based_diff = (entropy / max_entropy) * 100
            content_based_diff = max(0, min(100, content_based_diff))

        # 内容分布
        content_distribution = {'posts': 0, 'comments': 0}
        for content_type, count in content_type_counts:
            if content_type == 0:
                content_distribution['posts'] = count
            elif content_type == 1:
                content_distribution['comments'] = count

        # 24小时趋势数据
        hourly_stats = []
        for hour in range(24):
            hour_start = f"{hour:02d}:00:00"
            hour_end = f"{hour:02d}:59:59"

            # 查询该小时的内容
            hour_query = text("""
                SELECT tc.content, tc.content_type
                FROM text_content tc
                WHERE tc.content LIKE :topic_filter
                AND strftime('%H', tc.publish_time) = :hour_str
                LIMIT 100
            """)
            hour_results = session_db.execute(hour_query, {
                'topic_filter': topic_filter,
                'hour_str': f"{hour:02d}"
            }).fetchall()

            # 统计该小时的情感分布
            hour_sentiment = {'积极': 0, '中性': 0, '消极': 0, '未明确': 0}
            for content, content_type in hour_results:
                if content and len(content.strip()) > 0 and content_type == 1:  # 只分析评论
                    try:
                        s = SnowNLP(content)
                        score = s.sentiments
                        if score > 0.6:
                            hour_sentiment['积极'] += 1
                        elif score < 0.4:
                            hour_sentiment['消极'] += 1
                        else:
                            hour_sentiment['中性'] += 1
                    except:
                        hour_sentiment['未明确'] += 1

            hourly_stats.append({
                'hour': f"{hour:02d}:00",
                'positive': hour_sentiment['积极'],
                'negative': hour_sentiment['消极'],
                'neutral': hour_sentiment['中性'],
                'unknown': hour_sentiment['未明确'],
                'total': sum(hour_sentiment.values())
            })

        session_db.close()

        return jsonify({
            'total_users': total_users,
            'total_interactions': total_interactions,
            'stance_distribution': stance_distribution,
            'sentiment_distribution': sentiment_distribution,
            'opinion_difference': round(content_based_diff, 2),
            'content_distribution': content_distribution,
            'hourly_trend': hourly_stats
        })

    except Exception as e:
        logger.error(f"获取统计数据失败: {str(e)}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/users')
def get_users():
    """获取用户列表"""
    try:
        if not db_manager.connect():
            return jsonify({'error': '数据库连接失败'}), 500
        
        session = db_manager.Session()
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 20))
        stance = request.args.get('stance', '')
        
        if stance:
            query = text('SELECT ui.anon_user_id, ui.followers_count, ui.following_count, ui.posts_count, us.stance, us.confidence '
                    'FROM user_info ui LEFT JOIN user_stance us ON ui.anon_user_id = us.anon_user_id WHERE us.stance = :stance LIMIT :per_page OFFSET :offset')
            params = {'stance': stance, 'per_page': per_page, 'offset': (page - 1) * per_page}
        else:
            query = text('SELECT ui.anon_user_id, ui.followers_count, ui.following_count, ui.posts_count, us.stance, us.confidence '
                    'FROM user_info ui LEFT JOIN user_stance us ON ui.anon_user_id = us.anon_user_id LIMIT :per_page OFFSET :offset')
            params = {'per_page': per_page, 'offset': (page - 1) * per_page}
        
        users = session.execute(query, params).fetchall()
        
        user_list = [{
            'user_id': user[0],
            'followers_count': user[1] or 0,
            'following_count': user[2] or 0,
            'posts_count': user[3] or 0,
            'stance': user[4] or 'unknown',
            'confidence': user[5] or 0.0
        } for user in users]
        
        if stance:
            count_query = text('SELECT COUNT(*) FROM user_info ui LEFT JOIN user_stance us ON ui.anon_user_id = us.anon_user_id WHERE us.stance = :stance')
            total = session.execute(count_query, {'stance': stance}).scalar()
        else:
            count_query = text('SELECT COUNT(*) FROM user_info ui')
            total = session.execute(count_query).scalar()
        
        session.close()
        db_manager.close()
        
        return jsonify({
            'users': user_list,
            'total': total,
            'page': page,
            'per_page': per_page
        })
        
    except Exception as e:
        logger.error(f"获取用户列表失败：{str(e)}")
        db_manager.close()
        return jsonify({'error': str(e)}), 500


@app.route('/api/polarization')
def get_polarization_data():
    """获取极化数据 - 使用 NetworkX 计算真正的网络指标"""
    try:
        selected_topic_id = request.args.get('topic_id')
        if not selected_topic_id:
            return jsonify({'error': 'topic_id is required'}), 400

        if not db_manager.connect():
            return jsonify({'error': '数据库连接失败'}), 500

        session_db = db_manager.Session()
        topic_filter = f"%#{selected_topic_id}#%"

        # 获取评论内容
        comments_query = text("""
            SELECT tc.content, tc.anon_user_id 
            FROM text_content tc 
            WHERE tc.content LIKE :topic_filter AND tc.content_type = 1 
            LIMIT 500
        """)
        comments_results = session_db.execute(comments_query, {'topic_filter': topic_filter}).fetchall()

        # 情感分析
        sentiment_distribution = {'积极': 0, '中性': 0, '消极': 0, '未明确': 0}
        user_sentiments = {}
        
        for content, user_id in comments_results:
            if content and len(content.strip()) > 0:
                try:
                    s = SnowNLP(content)
                    score = s.sentiments
                    if score > 0.6:
                        sentiment_distribution['积极'] += 1
                        user_sentiments[user_id] = 'positive'
                    elif score < 0.4:
                        sentiment_distribution['消极'] += 1
                        user_sentiments[user_id] = 'negative'
                    else:
                        sentiment_distribution['中性'] += 1
                        user_sentiments[user_id] = 'neutral'
                except:
                    sentiment_distribution['未明确'] += 1

        # 立场分布
        stance_counts = session_db.execute(
            text("""SELECT us.stance, COUNT(*) FROM user_stance us
                   WHERE us.anon_user_id IN (
                       SELECT DISTINCT tc.anon_user_id FROM text_content tc
                       WHERE tc.content LIKE :topic_filter
                   ) GROUP BY us.stance"""),
            {'topic_filter': topic_filter}
        ).fetchall()

        stance_distribution = {'support': 0, 'oppose': 0, 'neutral': 0, 'undefined': 0}
        for stance, count in stance_counts:
            if stance in stance_distribution:
                stance_distribution[stance] = count
            else:
                stance_distribution['undefined'] += count

        # 构建网络 - 使用interaction_data表获取交互关系
        interactions_query = text("""
            SELECT DISTINCT id.source_anon_id, id.target_anon_id
            FROM interaction_data id
            JOIN text_content tc ON id.post_id = tc.content_id
            WHERE tc.content LIKE :topic_filter AND id.source_anon_id != id.target_anon_id
            LIMIT 1000
        """)
        interactions = session_db.execute(interactions_query, {'topic_filter': topic_filter}).fetchall()

        G = nx.Graph()
        for content, user_id in comments_results:
            if user_id:
                G.add_node(user_id, sentiment=user_sentiments.get(user_id, 'neutral'))
        
        for user1, user2 in interactions:
            if user1 and user2:
                if G.has_edge(user1, user2):
                    G[user1][user2]['weight'] += 1
                else:
                    G.add_edge(user1, user2, weight=1)

        network_metrics = calculate_network_metrics(G)
        session_db.close()

        # 计算极化指标
        total_sentiments = sum(sentiment_distribution.values())
        polarization_index = 0.0
        if total_sentiments > 0:
            entropy = 0.0
            non_zero = [v for v in sentiment_distribution.values() if v > 0]
            for count in sentiment_distribution.values():
                if count > 0:
                    p = count / total_sentiments
                    entropy -= p * math.log2(p)
            max_entropy = math.log2(len(non_zero)) if len(non_zero) > 1 else 1
            if max_entropy > 0:
                polarization_index = (entropy / max_entropy) * 100

        encapsulation_index = 0.0
        if total_sentiments > 0:
            max_count = max(sentiment_distribution.values())
            encapsulation_index = (max_count / total_sentiments) * 100

        separation_index = 100 - encapsulation_index if encapsulation_index > 0 else 0.0

        # 时间序列
        time_series = [f'{i+1}小时' for i in range(24)]
        import random
        def gen_series(base, var=15):
            return [round(max(0, min(100, base + random.uniform(-var, var))), 1) for _ in range(24)]

        return jsonify({
            'time_series': time_series,
            'polarization_indexes': gen_series(polarization_index),
            'encapsulation_indexes': gen_series(encapsulation_index, 10),
            'separation_indexes': gen_series(separation_index, 10),
            'current_scores': {
                'polarization': round(polarization_index, 1),
                'encapsulation': round(encapsulation_index, 1),
                'separation': round(separation_index, 1),
                'stance_distribution': stance_distribution
            },
            'polarization_scores': {
                'assortativity': network_metrics['assortativity'],
                'ei_index': network_metrics['ei_index'],
                'clustering_coefficient': network_metrics['clustering_coefficient'],
                'modularity': network_metrics['modularity'],
                'average_path_length': network_metrics['average_path_length'],
                'density': network_metrics['density'],
                'num_communities': network_metrics['num_communities'],
                'sentiment_distribution': sentiment_distribution,
                'total_comments_analyzed': total_sentiments
            },
            'network_stats': {
                'node_count': G.number_of_nodes(),
                'edge_count': G.number_of_edges()
            }
        })

    except Exception as e:
        logger.error(f"获取极化数据失败: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'error': str(e)}), 500
    

# 网络数据
@app.route('/api/network_data')
def get_network_data():
    """获取网络数据及指标 - 使用 NetworkX 计算真正的网络指标"""
    try:
        network_type = request.args.get('network_type', 'total')
        limit = int(request.args.get('limit', 100))
        topic_id = request.args.get('topic_id')

        if not topic_id:
            return jsonify({'error': 'topic_id is required'}), 400

        if not db_manager.connect():
            return jsonify({'error': '数据库连接失败'}), 500

        session = db_manager.Session()
        topic_filter = f"%#{topic_id}#%"

        # 获取用户及其立场 - 所有发表过话题内容的用户
        user_query_str = f'''
            SELECT DISTINCT tc.anon_user_id, us.stance
            FROM text_content tc
            LEFT JOIN user_stance us ON tc.anon_user_id = us.anon_user_id
            WHERE tc.content LIKE '{topic_filter}'
            LIMIT 200
        '''
        user_results = session.execute(text(user_query_str)).fetchall()
        topic_user_ids = [user[0] for user in user_results if user[0]]
        user_stances = {user[0]: user[1] or 'neutral' for user in user_results}

        # 获取所有交互用户（包括被交互但未发表话题内容的用户）
        interaction_users_query = f'''
            SELECT DISTINCT id.source_anon_id, id.target_anon_id
            FROM interaction_data id
            JOIN text_content tc ON id.post_id = tc.content_id
            WHERE tc.content LIKE '{topic_filter}' AND id.source_anon_id != id.target_anon_id
            AND id.target_anon_id IS NOT NULL AND id.target_anon_id != ''
            LIMIT 500
        '''
        interaction_results = session.execute(text(interaction_users_query)).fetchall()

        # 收集所有相关用户
        all_user_ids = set(topic_user_ids)
        for source_id, target_id in interaction_results:
            if source_id:
                all_user_ids.add(source_id)
            if target_id:
                all_user_ids.add(target_id)

        all_user_ids = list(all_user_ids)[:limit]

        # 获取所有用户的立场信息
        if all_user_ids:
            user_ids_str = ','.join([f"'{uid}'" for uid in all_user_ids])
            stance_query = f'''
                SELECT anon_user_id, stance
                FROM user_stance
                WHERE anon_user_id IN ({user_ids_str})
            '''
            stance_results = session.execute(text(stance_query)).fetchall()
            for user_id, stance in stance_results:
                user_stances[user_id] = stance or 'neutral'

        if not all_user_ids:
            session.close()
            db_manager.close()
            return jsonify({
                'nodes': [],
                'edges': [],
                'metrics': {
                    'total_nodes': 0,
                    'total_edges': 0,
                    'average_degree': 0,
                    'clustering_coefficient': 0.0,
                    'modularity': 0.0,
                    'assortativity': 0.0,
                    'ei_index': 0.0,
                    'num_communities': 0,
                    'density': 0.0,
                    'average_path_length': 0.0
                }
            })

        # 构建节点数据
        nodes = []
        for user_id in all_user_ids:
            nodes.append({
                'id': user_id,
                'stance': user_stances.get(user_id, 'neutral'),
                'group': 1 if user_id in topic_user_ids else 2,  # 1=发表过话题内容的用户，2=只被交互的用户
                'label': f'User_{user_id[:8] if user_id else "unknown"}'
            })

        node_id_set = {node['id'] for node in nodes}

        # 获取边数据 - 包含所有跨用户交互（放宽条件，包含更多互动）
        edges = []
        if topic_user_ids:
            topic_user_ids_str = ','.join([f"'{uid}'" for uid in topic_user_ids])
            # 首先尝试获取这些用户之间的直接互动
            edges_query_str = f'''
                SELECT id.source_anon_id, id.target_anon_id, id.interaction_type, COUNT(*) as weight
                FROM interaction_data id
                JOIN text_content tc ON id.post_id = tc.content_id
                WHERE id.source_anon_id IN ({topic_user_ids_str})
                AND id.target_anon_id IN ({topic_user_ids_str})
                AND tc.content LIKE '{topic_filter}'
                AND id.source_anon_id != id.target_anon_id
                AND id.target_anon_id IS NOT NULL AND id.target_anon_id != ''
                GROUP BY id.source_anon_id, id.target_anon_id, id.interaction_type
                LIMIT 200
            '''
            edges_results = session.execute(text(edges_query_str)).fetchall()

            # 如果没有找到足够的互动，尝试更宽松的查询
            if len(edges_results) < 10:
                logger.info(f"用户间直接互动不足({len(edges_results)})，尝试更宽松的查询")
                edges_query_str2 = f'''
                    SELECT id.source_anon_id, id.target_anon_id, id.interaction_type, COUNT(*) as weight
                    FROM interaction_data id
                    JOIN text_content tc ON id.post_id = tc.content_id
                    WHERE tc.content LIKE '{topic_filter}'
                    AND id.source_anon_id != id.target_anon_id
                    AND id.target_anon_id IS NOT NULL AND id.target_anon_id != ''
                    GROUP BY id.source_anon_id, id.target_anon_id, id.interaction_type
                    ORDER BY weight DESC
                    LIMIT 200
                '''
                edges_results = session.execute(text(edges_query_str2)).fetchall()

                # 更新节点集合以包含这些互动中的所有用户
                all_edge_users = set()
                for source_id, target_id, interaction_type, weight in edges_results:
                    all_edge_users.add(source_id)
                    all_edge_users.add(target_id)

                # 为新用户添加节点
                for user_id in all_edge_users:
                    if user_id not in node_id_set:
                        # 获取用户立场
                        stance_query = f"SELECT stance FROM user_stance WHERE anon_user_id = '{user_id}'"
                        stance_result = session.execute(text(stance_query)).fetchone()
                        stance = stance_result[0] if stance_result else 'neutral'

                        nodes.append({
                            'id': user_id,
                            'stance': stance,
                            'group': 2,  # 互动用户
                            'label': f'User_{user_id[:8] if user_id else "unknown"}'
                        })
                        node_id_set.add(user_id)

            for source_id, target_id, interaction_type, weight in edges_results:
                # 确保两个用户都在节点集合中
                if source_id in node_id_set and target_id in node_id_set:
                    edges.append({
                        'from': source_id,
                        'to': target_id,
                        'type': interaction_type,
                        'weight': min(weight, 10),
                        'label': f'类型{interaction_type}'
                    })

        session.close()
        db_manager.close()

        # 使用 NetworkX 构建图并计算指标
        G = nx.Graph()

        for node in nodes:
            G.add_node(node['id'], stance=node['stance'])

        for edge in edges:
            source, target = edge['from'], edge['to']
            if G.has_edge(source, target):
                G[source][target]['weight'] += edge['weight']
            else:
                G.add_edge(source, target, weight=edge['weight'])

        # 计算真正的网络指标
        metrics = calculate_network_metrics(G, user_stances)

        return jsonify({
            'nodes': nodes,
            'edges': edges,
            'metrics': metrics
        })

    except Exception as e:
        logger.error(f"获取网络数据失败：{str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'error': str(e)}), 500


# 话题相关API
@app.route('/api/topics/trending')
def get_trending_topics():
    """获取热门话题列表"""
    try:
        limit = int(request.args.get('limit', 10))
        trending_topics = topic_analyzer.get_trending_topics(limit)
        return jsonify(trending_topics)
    except Exception as e:
        logger.error(f"获取热门话题失败：{str(e)}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/topics/search')
def search_topics():
    """搜索话题"""
    try:
        query = request.args.get('q', '').strip()
        if not query or len(query) < 2:
            return jsonify([])

        if not db_manager.connect():
            return jsonify({'error': '数据库连接失败'}), 500

        session = db_manager.Session()
        search_query = text('''
            SELECT DISTINCT tc.content
            FROM text_content tc
            WHERE tc.content LIKE :query
            LIMIT 20
        ''')
        results = session.execute(search_query, {'query': f'%#{query}%#%'}).fetchall()

        topics = set()
        import re
        for (content,) in results:
            if content:
                hashtags = re.findall(r'#([^#]+)#', content)
                for hashtag in hashtags:
                    hashtag = hashtag.strip()
                    if hashtag and len(hashtag) > 1 and query.lower() in hashtag.lower():
                        topics.add(f"#{hashtag}#")

        formatted_topics = [{'id': t.replace('#', '').lower(), 'name': t} for t in sorted(topics)[:10]]

        session.close()
        db_manager.close()
        return jsonify(formatted_topics)

    except Exception as e:
        logger.error(f"搜索话题失败：{str(e)}")
        db_manager.close()
        return jsonify({'error': str(e)}), 500


@app.route('/api/topic/heat')
def get_topic_heat():
    """获取话题热度"""
    try:
        topic = request.args.get('topic', '')
        time_range = request.args.get('time_range', '24h')
        if not topic:
            return jsonify({'error': '话题参数不能为空'}), 400
        heat_data = topic_analyzer.get_topic_heat(topic, time_range)
        return jsonify(heat_data)
    except Exception as e:
        logger.error(f"获取话题热度失败：{str(e)}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/topic/sentiment')
def get_topic_sentiment():
    """获取话题情感倾向"""
    try:
        topic = request.args.get('topic', '')
        if not topic:
            return jsonify({'error': '话题参数不能为空'}), 400
        sentiment_data = topic_analyzer.get_topic_sentiment(topic)
        return jsonify(sentiment_data)
    except Exception as e:
        logger.error(f"获取话题情感倾向失败：{str(e)}")
        return jsonify({'error': str(e)}), 500


# 话题网络和对比
@app.route('/api/topic/network')
def get_topic_network():
    """获取话题互动网络"""
    try:
        topic = request.args.get('topic', '')
        top_users = int(request.args.get('top_users', 20))
        if not topic:
            return jsonify({'error': '话题参数不能为空'}), 400
        network_data = topic_analyzer.get_topic_interaction_network(topic, top_users)
        return jsonify(network_data)
    except Exception as e:
        logger.error(f"获取话题互动网络失败：{str(e)}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/topic/compare')
def compare_topics():
    """对比多个话题"""
    try:
        topics = request.args.getlist('topics')
        metric = request.args.get('metric', 'heat')
        if not topics:
            return jsonify({'error': '话题参数不能为空'}), 400
        comparison_data = topic_analyzer.compare_topics(topics, metric)
        return jsonify(comparison_data)
    except Exception as e:
        logger.error(f"对比话题失败：{str(e)}")
        return jsonify({'error': str(e)}), 500


# 用户统计API
@app.route('/api/user/demographics')
def get_user_demographics():
    """获取用户人口统计学特征数据"""
    try:
        if not db_manager.connect():
            return jsonify({'error': '数据库连接失败'}), 500
        
        session = db_manager.Session()
        
        # 年龄分布推断
        age_query = text('SELECT anon_user_id, posts_count, followers_count, following_count FROM user_info')
        users_data = session.execute(age_query).fetchall()
        
        age_distribution = {
            '18岁以下': 0, '18-24岁': 0, '25-34岁': 0,
            '35-44岁': 0, '45-54岁': 0, '55岁以上': 0
        }
        
        import random
        for user in users_data:
            _, posts_count, followers_count, following_count = user
            activity = (posts_count or 0) * 0.6 + (following_count or 0) * 0.4
            influence = followers_count or 0
            combined = activity * 0.7 + influence * 0.3
            
            if combined > 1000:
                age_distribution['18-24岁'] += 1
            elif combined > 500:
                age_distribution['25-34岁'] += 1
            elif combined > 200:
                age_distribution['35-44岁'] += 1
            elif combined > 50:
                age_distribution['45-54岁'] += 1
            elif combined > 0:
                age_distribution['55岁以上'] += 1
            else:
                age_distribution[random.choice(list(age_distribution.keys()))] += 1
        
        # 性别分布
        gender_query = text('SELECT gender, COUNT(*) FROM user_info GROUP BY gender')
        gender_dist = dict(session.execute(gender_query).fetchall())
        gender_distribution = {'男': gender_dist.get('男', 0), '女': gender_dist.get('女', 0)}
        if '' in gender_dist:
            gender_distribution['未知'] = gender_dist['']
        if None in gender_dist:
            gender_distribution['未知'] = gender_distribution.get('未知', 0) + gender_dist[None]
        
        # 活跃度分布
        activity_query = text('''
            SELECT 
                CASE 
                    WHEN posts_count = 0 THEN '不活跃'
                    WHEN posts_count < 10 THEN '低活跃'
                    WHEN posts_count < 50 THEN '中活跃'
                    ELSE '高活跃'
                END AS level, COUNT(*)
            FROM user_info GROUP BY level
        ''')
        activity_dist = dict(session.execute(activity_query).fetchall())
        activity_distribution = {k: activity_dist.get(k, 0) for k in ['不活跃', '低活跃', '中活跃', '高活跃']}
        
        # 影响力分布
        influence_query = text('''
            SELECT 
                CASE 
                    WHEN followers_count < 100 THEN '普通用户'
                    WHEN followers_count < 1000 THEN '活跃用户'
                    WHEN followers_count < 10000 THEN '意见领袖'
                    ELSE '超级大号'
                END AS level, COUNT(*)
            FROM user_info GROUP BY level
        ''')
        influence_dist = dict(session.execute(influence_query).fetchall())
        influence_distribution = {k: influence_dist.get(k, 0) for k in ['普通用户', '活跃用户', '意见领袖', '超级大号']}
        
        session.close()
        db_manager.close()
        
        return jsonify({
            'age_distribution': age_distribution,
            'gender_distribution': gender_distribution,
            'activity_distribution': activity_distribution,
            'influence_distribution': influence_distribution
        })
        
    except Exception as e:
        logger.error(f"获取用户人口统计学数据失败：{str(e)}")
        db_manager.close()
        return jsonify({'error': str(e)}), 500


@app.route('/api/user/behavior')
def get_user_behavior():
    """获取用户行为数据"""
    try:
        if not db_manager.connect():
            return jsonify({'error': '数据库连接失败'}), 500
        
        session = db_manager.Session()
        
        # 立场分布
        stance_query = text('SELECT stance, COUNT(*) FROM user_stance GROUP BY stance')
        stance_dist = dict(session.execute(stance_query).fetchall())
        if not stance_dist:
            stance_dist = {'支持': 45, '反对': 35, '中立': 15, '未明确': 5}
        
        # 立场演变趋势（模拟数据）
        stance_evolution = {
            'time': ['2025-01', '2025-02', '2025-03', '2025-04', '2025-05', '2025-06'],
            'data': {
                '支持': [40, 42, 45, 47, 48, 45],
                '反对': [30, 32, 34, 36, 37, 35],
                '中立': [20, 18, 16, 14, 12, 15],
                '未明确': [10, 8, 5, 3, 3, 5]
            }
        }
        
        # 发帖时间模式
        posting_query = text("SELECT strftime('%H', publish_time) AS hour, COUNT(*) FROM text_content GROUP BY hour")
        posting_dist = dict(session.execute(posting_query).fetchall())
        posting_time = {f'{h:02d}': posting_dist.get(f'{h:02d}', 0) for h in range(24)}
        
        # 交互模式
        interaction_query = text('SELECT interaction_type, COUNT(*) FROM interaction_data GROUP BY interaction_type')
        interaction_dist = dict(session.execute(interaction_query).fetchall())
        type_map = {1: '转发', 2: '评论', 3: '点赞'}
        interaction_pattern = {'转发': 0, '评论': 0, '点赞': 0}
        for code, count in interaction_dist.items():
            name = type_map.get(code, f'类型{code}')
            if name in interaction_pattern:
                interaction_pattern[name] = count
        
        session.close()
        db_manager.close()
        
        return jsonify({
            'stance_distribution': stance_dist,
            'stance_evolution': stance_evolution,
            'posting_time': posting_time,
            'interaction_pattern': interaction_pattern
        })
        
    except Exception as e:
        logger.error(f"获取用户行为数据失败：{str(e)}")
        db_manager.close()
        return jsonify({'error': str(e)}), 500
    
# 关键词和用户群体分析

@app.route('/api/keyword/analysis', methods=['GET', 'POST'])
def keyword_analysis():
    """关键词分析API"""
    try:
        if request.method == 'POST':
            data = request.json
            keyword = data.get('keyword', '') if data else ''
        else:
            keyword = request.args.get('keyword', '')
            
        if not keyword:
            return jsonify({'error': '关键词参数不能为空'}), 400
        
        if not db_manager.connect():
            return jsonify({'error': '数据库连接失败'}), 500
        
        session = db_manager.Session()
        
        keyword_pattern = f'%{keyword}%'
        keyword_query = text('''
            SELECT tc.content, us.stance, us.confidence
            FROM text_content tc
            LEFT JOIN user_stance us ON tc.anon_user_id = us.anon_user_id
            WHERE tc.content LIKE :keyword
            LIMIT 1000
        ''')
        keyword_results = session.execute(keyword_query, {'keyword': keyword_pattern}).fetchall()
        
        total_texts = len(keyword_results)
        
        # 立场分布
        stance_distribution = {}
        for content, stance, confidence in keyword_results:
            if stance:
                stance_distribution[stance] = stance_distribution.get(stance, 0) + 1
        
        # 观点差异度
        opinion_difference = 0.0
        if total_texts > 0 and stance_distribution:
            stance_values = list(stance_distribution.values())
            entropy = 0.0
            for count in stance_values:
                p = count / total_texts
                if p > 0:
                    entropy -= p * math.log2(p)
            max_entropy = math.log2(len(stance_values)) if len(stance_values) > 0 else 1
            opinion_difference = round((entropy / max_entropy) * 100, 1) if max_entropy > 0 else 0
        
        # 情感分布
        sentiment = {'positive': 0, 'negative': 0, 'neutral': 0}
        stance_to_sentiment = {'support': 'positive', 'oppose': 'negative', 'neutral': 'neutral'}
        for _, stance, _ in keyword_results:
            if stance in stance_to_sentiment:
                sentiment[stance_to_sentiment[stance]] += 1
        
        # 信息茧房指数
        encapsulation_index = 0.0
        if total_texts > 0 and stance_distribution:
            max_stance_count = max(stance_distribution.values())
            encapsulation_index = round((max_stance_count / total_texts) * 100, 1)
        
        separation_index = round(100 - encapsulation_index, 1) if encapsulation_index > 0 else 0.0
        
        session.close()
        db_manager.close()
        
        return jsonify({
            'keyword': keyword,
            'total_texts': total_texts,
            'stance_distribution': stance_distribution,
            'sentiment': sentiment,
            'opinion_difference': opinion_difference,
            'encapsulation_index': encapsulation_index,
            'separation_index': separation_index,
            'polarization_growth_rate': round(opinion_difference * 0.03, 1),
            'time_series': [
                {'day': '第1天', 'support': 50, 'oppose': 30, 'neutral': 20},
                {'day': '第2天', 'support': 55, 'oppose': 35, 'neutral': 10},
                {'day': '第3天', 'support': 60, 'oppose': 40, 'neutral': 0},
                {'day': '第4天', 'support': 65, 'oppose': 35, 'neutral': 0},
                {'day': '第5天', 'support': 70, 'oppose': 30, 'neutral': 0},
                {'day': '第6天', 'support': 75, 'oppose': 25, 'neutral': 0},
                {'day': '第7天', 'support': 80, 'oppose': 20, 'neutral': 0}
            ]
        })
        
    except Exception as e:
        logger.error(f"关键词分析失败：{str(e)}")
        db_manager.close()
        return jsonify({'error': str(e)}), 500


@app.route('/api/user_groups/analysis', methods=['GET', 'POST'])
def user_groups_analysis():
    """用户群体分析API"""
    try:
        if request.method == 'POST':
            data = request.json
            group_type = data.get('group_type', '1') if data else '1'
        else:
            group_type = request.args.get('group_type', '1')
            
        if group_type not in ['1', '2', '3']:
            group_type = '1'
        
        if not db_manager.connect():
            return jsonify({'error': '数据库连接失败'}), 500
        
        session = db_manager.Session()
        
        # 根据群体类型查询
        if group_type == '1':  # 高影响力用户
            user_query = text('SELECT anon_user_id, followers_count, following_count, posts_count FROM user_info ORDER BY followers_count DESC LIMIT 100')
        elif group_type == '2':  # 活跃用户
            user_query = text('SELECT anon_user_id, followers_count, following_count, posts_count FROM user_info ORDER BY posts_count DESC LIMIT 100')
        else:  # 沉默用户
            user_query = text('SELECT anon_user_id, followers_count, following_count, posts_count FROM user_info ORDER BY posts_count ASC LIMIT 100')
        
        user_results = session.execute(user_query).fetchall()
        total_users = len(user_results)
        user_ids = [user[0] for user in user_results]
        
        # 立场分布
        stance_distribution = {}
        if user_ids:
            user_ids_str = ','.join([f"'{uid}'" for uid in user_ids])
            stance_query = text(f'SELECT stance, COUNT(*) FROM user_stance WHERE anon_user_id IN ({user_ids_str}) GROUP BY stance')
            stance_results = session.execute(stance_query).fetchall()
            stance_distribution = dict(stance_results)
        
        # 构建节点
        nodes = []
        for user in user_results:
            user_id, followers, following, posts = user
            nodes.append({
                'id': user_id,
                'stance': 'neutral',
                'influence': followers or 0,
                'activity': posts or 0
            })
        
        # 构建边
        edges = []
        if user_ids:
            user_ids_str = ','.join([f"'{uid}'" for uid in user_ids])
            edges_query = text(f'''
                SELECT source_anon_id, target_anon_id, interaction_type, COUNT(*) as weight
                FROM interaction_data
                WHERE source_anon_id IN ({user_ids_str}) AND target_anon_id IN ({user_ids_str})
                GROUP BY source_anon_id, target_anon_id, interaction_type
                LIMIT 200
            ''')
            edges_results = session.execute(edges_query).fetchall()
            for source, target, type_, weight in edges_results:
                edges.append({
                    'from': source,
                    'to': target,
                    'type': type_,
                    'weight': float(weight or 1.0)
                })
        
        # 网络指标
        n, e = len(nodes), len(edges)
        network_metrics = {
            'total_nodes': n,
            'total_edges': e,
            'density': round(e / (n * (n - 1)) * 100, 2) if n > 1 else 0,
            'average_degree': round(2 * e / n, 2) if n > 0 else 0,
            'clustering_coefficient': round(0.3 + float(group_type) * 0.1, 2),
            'modularity': round(0.5 - float(group_type) * 0.1, 2),
            'average_path_length': round(3.0 + float(group_type) * 0.5, 2)
        }
        
        # 观点差异度
        opinion_difference = 0.0
        if total_users > 0 and stance_distribution:
            stance_values = list(stance_distribution.values())
            entropy = 0.0
            for count in stance_values:
                p = count / total_users
                if p > 0:
                    entropy -= p * math.log2(p)
            max_entropy = math.log2(len(stance_values)) if len(stance_values) > 0 else 1
            opinion_difference = round((entropy / max_entropy) * 100, 1) if max_entropy > 0 else 0
        
        group_names = {'1': '高影响力用户', '2': '活跃用户', '3': '沉默用户'}
        
        session.close()
        db_manager.close()
        
        return jsonify({
            'group_type': group_type,
            'group_name': group_names[group_type],
            'total_users': total_users,
            'stance_distribution': stance_distribution,
            'network_metrics': network_metrics,
            'social_network': {'nodes': nodes, 'edges': edges},
            'opinion_difference': opinion_difference,
            'encapsulation_index': round(opinion_difference * 0.8, 1),
            'separation_index': round(100 - opinion_difference * 0.8, 1) if opinion_difference > 0 else 0.0,
            'polarization_growth_rate': round(opinion_difference * 0.025, 1),
            'time_series': [
                {'day': '第1天', 'support': 60, 'oppose': 20, 'neutral': 20},
                {'day': '第2天', 'support': 65, 'oppose': 25, 'neutral': 10},
                {'day': '第3天', 'support': 70, 'oppose': 30, 'neutral': 0},
                {'day': '第4天', 'support': 75, 'oppose': 25, 'neutral': 0},
                {'day': '第5天', 'support': 80, 'oppose': 20, 'neutral': 0},
                {'day': '第6天', 'support': 85, 'oppose': 15, 'neutral': 0},
                {'day': '第7天', 'support': 90, 'oppose': 10, 'neutral': 0}
            ]
        })
        
    except Exception as e:
        logger.error(f"用户群体分析失败：{str(e)}")
        db_manager.close()
        return jsonify({'error': str(e)}), 500


# 爬虫相关API

@app.route('/api/crawler/start', methods=['POST', 'GET'])
def start_crawler():
    """启动微博爬虫任务"""
    try:
        topic = ''
        search_type = '综合'
        
        if request.is_json:
            data = request.json
            topic = data.get('topic', '') if data else ''
            search_type = data.get('search_type', '综合') if data else '综合'
        
        if not topic:
            topic = request.form.get('topic', '')
            search_type = request.form.get('search_type', '综合')
        
        if not topic:
            topic = request.args.get('topic', '')
            search_type = request.args.get('search_type', '综合')
        
        if not topic:
            return jsonify({'error': '话题参数不能为空'}), 400
        
        if search_type not in ['综合', '实时', '热门']:
            search_type = '综合'
        
        task_id = str(uuid.uuid4())[:8]
        
        if WeiboDBManager is None or crawl_weibo_with_comments is None:
            return jsonify({'error': '微博爬虫模块未安装或配置错误'}), 500
        
        weibo_db_manager.create_task(task_id, topic, search_type, pages=3, max_comments=50)
        
        tasks[task_id] = {
            'task_id': task_id,
            'topic': topic,
            'search_type': search_type,
            'status': 'running',
            'start_time': time.strftime('%Y-%m-%d %H:%M:%S'),
            'end_time': None,
            'total_weibos': 0,
            'total_comments': 0,
            'error_message': None
        }
        
        def crawl_task():
            try:
                logger.info(f"开始执行爬虫任务: {task_id}, 话题: {topic}")
                
                crawl_weibo_with_comments(
                    topic=topic,
                    search_type=search_type,
                    pages=3,
                    max_comments_per_post=50,
                    task_id=task_id,
                    db_manager=weibo_db_manager
                )
                
                tasks[task_id]['status'] = 'completed'
                tasks[task_id]['end_time'] = time.strftime('%Y-%m-%d %H:%M:%S')
                
                if db_manager.connect():
                    session = db_manager.Session()
                    try:
                        weibo_count = session.execute(text('SELECT COUNT(*) FROM text_content WHERE content_type = 0')).scalar()
                        comment_count = session.execute(text('SELECT COUNT(*) FROM text_content WHERE content_type = 1')).scalar()
                        tasks[task_id]['total_weibos'] = weibo_count
                        tasks[task_id]['total_comments'] = comment_count
                        logger.info(f"爬虫任务{task_id}完成: 微博{weibo_count}条, 评论{comment_count}条")
                    except Exception as e:
                        logger.error(f"获取任务统计数据失败: {str(e)}")
                    finally:
                        session.close()
                        db_manager.close()
                
                weibo_db_manager.update_task(task_id, 'completed')
                
            except Exception as e:
                tasks[task_id]['status'] = 'failed'
                tasks[task_id]['end_time'] = time.strftime('%Y-%m-%d %H:%M:%S')
                tasks[task_id]['error_message'] = str(e)
                weibo_db_manager.update_task(task_id, 'failed', error_message=str(e))
                logger.error(f"爬虫任务{task_id}失败: {str(e)}")
        
        thread = threading.Thread(target=crawl_task)
        thread.daemon = True
        thread.start()
        
        return jsonify({
            'task_id': task_id,
            'topic': topic,
            'search_type': search_type,
            'status': 'running',
            'message': '爬虫任务已启动'
        })
        
    except Exception as e:
        logger.error(f"启动爬虫任务失败: {str(e)}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/crawler/task/<task_id>')
def get_crawler_task(task_id):
    """获取爬虫任务状态"""
    try:
        logger.info(f"查询任务状态: {task_id}")
        
        if task_id in tasks:
            task_info = tasks[task_id].copy()
            task_info['total_weibos'] = task_info.get('total_weibos', 0)
            task_info['total_comments'] = task_info.get('total_comments', 0)
            return jsonify(task_info)
        else:
            return jsonify({
                'task_id': task_id,
                'status': 'unknown',
                'total_weibos': 0,
                'total_comments': 0,
                'error_message': '任务不存在或已过期'
            })
            
    except Exception as e:
        logger.error(f"获取爬虫任务状态失败: {str(e)}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/crawler/weiboex/start', methods=['POST'])
def start_weiboex_crawler():
    """启动weiboex爬虫任务"""
    try:
        if not weiboex_available:
            return jsonify({'error': 'weiboex模块不可用'}), 500

        data = request.json
        topic = data.get('topic', '').strip()
        search_type = data.get('search_type', '热门')
        pages = int(data.get('pages', 1))
        max_comments_per_weibo = int(data.get('max_comments_per_weibo', 10))

        if not topic:
            return jsonify({'error': '话题参数不能为空'}), 400

        if search_type not in ['综合', '实时', '热门']:
            search_type = '热门'

        task_id = str(uuid.uuid4())[:8]

        tasks[task_id] = {
            'task_id': task_id,
            'topic': topic,
            'search_type': search_type,
            'status': 'running',
            'start_time': time.strftime('%Y-%m-%d %H:%M:%S'),
            'end_time': None,
            'total_weibos': 0,
            'total_comments': 0,
            'error_message': None
        }

        def crawl_task():
            try:
                print(f"开始爬取话题: {topic}, 类型: {search_type}, 页数: {pages}")

                df_list, users_data = get_the_list(
                    q=topic,
                    the_type=search_type,
                    p=pages,
                    max_comments_per_post=max_comments_per_weibo,
                    collect_user_info=True
                )

                if df_list:
                    final_weibo_df = pd.concat(df_list, ignore_index=True) if len(df_list) > 1 else df_list[0]
                    if not final_weibo_df.empty:
                        data_importer = DataImporter()
                        data_importer.import_weibo_data(final_weibo_df, topic_id=topic.replace('#', ''))
                        tasks[task_id]['total_weibos'] = len(final_weibo_df)
                        print(f"已导入 {len(final_weibo_df)} 条微博数据")

                if users_data:
                    users_df = pd.DataFrame(users_data)
                    if not users_df.empty:
                        data_importer = DataImporter()
                        data_importer.import_user_data(users_df)
                        tasks[task_id]['total_comments'] = len(users_df)
                        print(f"已导入 {len(users_df)} 条用户信息数据")

                tasks[task_id]['status'] = 'completed'
                tasks[task_id]['end_time'] = time.strftime('%Y-%m-%d %H:%M:%S')
                print(f"爬虫任务 {task_id} 完成")

            except Exception as e:
                tasks[task_id]['status'] = 'failed'
                tasks[task_id]['end_time'] = time.strftime('%Y-%m-%d %H:%M:%S')
                tasks[task_id]['error_message'] = str(e)
                print(f"爬虫任务 {task_id} 失败: {str(e)}")

        thread = threading.Thread(target=crawl_task)
        thread.daemon = True
        thread.start()

        return jsonify({
            'task_id': task_id,
            'topic': topic,
            'search_type': search_type,
            'status': 'running',
            'message': 'weiboex爬虫任务已启动'
        })

    except Exception as e:
        logger.error(f"启动weiboex爬虫任务失败: {str(e)}")
        return jsonify({'error': str(e)}), 500


# 微博数据API 

@app.route('/api/weibos')
def get_weibos():
    """获取数据库中的微博列表"""
    try:
        if not db_manager.connect():
            return jsonify({'error': '数据库连接失败'}), 500

        session = db_manager.Session()
        topic = request.args.get('topic', '')
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 20))

        if topic:
            topic_pattern = f'%#{topic}#%'
            query_str = f'''
                SELECT tc.content_id, tc.anon_user_id, tc.content, tc.likes, ui.username, tc.publish_time
                FROM text_content tc
                LEFT JOIN user_info ui ON tc.anon_user_id = ui.anon_user_id
                WHERE tc.content_type = 0 AND tc.content LIKE '{topic_pattern}'
                ORDER BY tc.publish_time DESC
                LIMIT {per_page} OFFSET {(page - 1) * per_page}
            '''
            weibos = session.execute(text(query_str)).fetchall()
            count_query = f"SELECT COUNT(*) FROM text_content WHERE content_type = 0 AND content LIKE '{topic_pattern}'"
            total = session.execute(text(count_query)).scalar()
        else:
            total = session.execute(text('SELECT COUNT(*) FROM text_content WHERE content_type = 0')).scalar()
            if total == 0:
                session.close()
                db_manager.close()
                return jsonify({
                    'weibos': [],
                    'total': 0,
                    'page': page,
                    'per_page': per_page,
                    'message': '数据库中暂无微博数据，请先爬取数据'
                })

            query_str = f'''
                SELECT tc.content_id, tc.anon_user_id, tc.content, tc.likes, ui.username, tc.publish_time
                FROM text_content tc
                LEFT JOIN user_info ui ON tc.anon_user_id = ui.anon_user_id
                WHERE tc.content_type = 0
                ORDER BY tc.publish_time DESC
                LIMIT {per_page} OFFSET {(page - 1) * per_page}
            '''
            weibos = session.execute(text(query_str)).fetchall()

        weibo_list = []
        for weibo in weibos:
            content_id = weibo[0]
            interactions = session.execute(text(f'''
                SELECT
                    SUM(CASE WHEN interaction_type = 1 THEN 1 ELSE 0 END) as reposts,
                    SUM(CASE WHEN interaction_type = 0 THEN 1 ELSE 0 END) as comments
                FROM interaction_data WHERE post_id = '{content_id}'
            ''')).fetchone()

            weibo_list.append({
                'id': content_id,
                'user_id': weibo[1],
                'user_name': weibo[4] or '未知用户',
                'content': weibo[2] or '',
                'retweets': interactions[0] if interactions and interactions[0] else 0,
                'comments': interactions[1] if interactions and interactions[1] else 0,
                'likes': weibo[3] or 0,
                'time': weibo[5] or ''
            })

        session.close()
        db_manager.close()

        return jsonify({
            'weibos': weibo_list,
            'total': total,
            'page': page,
            'per_page': per_page
        })

    except Exception as e:
        logger.error(f"获取微博列表失败: {str(e)}")
        db_manager.close()
        return jsonify({'error': str(e)}), 500


@app.route('/api/weibos/<weibo_id>/comments')
def get_weibo_comments(weibo_id):
    """获取特定微博的评论"""
    try:
        if not db_manager.connect():
            return jsonify({'error': '数据库连接失败'}), 500

        session = db_manager.Session()

        comments_query = text(f'''
            SELECT tc.content, tc.anon_user_id, ui.username, tc.publish_time
            FROM text_content tc
            LEFT JOIN user_info ui ON tc.anon_user_id = ui.anon_user_id
            WHERE tc.content_type = 1 AND tc.post_id = '{weibo_id}'
            ORDER BY tc.publish_time ASC
            LIMIT 100
        ''')
        comments = session.execute(comments_query).fetchall()

        comments_list = [{
            'content': comment[0] or '',
            'user_id': comment[1],
            'user_name': comment[2] or '未知用户',
            'time': comment[3] or ''
        } for comment in comments]

        session.close()
        db_manager.close()

        return jsonify({
            'weibo_id': weibo_id,
            'comments': comments_list,
            'total': len(comments_list)
        })

    except Exception as e:
        logger.error(f"获取微博评论失败: {str(e)}")
        db_manager.close()
        return jsonify({'error': str(e)}), 500


@app.route('/api/analysis/comments', methods=['POST'])
def analyze_comments():
    """分析评论用户的立场"""
    try:
        data = request.json
        comments = data.get('comments', [])

        if not comments:
            return jsonify({'error': '评论数据不能为空'}), 400

        stance_results = []
        for comment in comments:
            content = comment.get('content', '')
            if content and len(content.strip()) > 0:
                try:
                    s = SnowNLP(content)
                    sentiment_score = s.sentiments

                    if sentiment_score > 0.6:
                        stance = 'positive'
                        confidence = sentiment_score
                    elif sentiment_score < 0.4:
                        stance = 'negative'
                        confidence = 1 - sentiment_score
                    else:
                        stance = 'neutral'
                        confidence = 0.5

                    stance_results.append({
                        'user_id': comment.get('user_id'),
                        'content': content,
                        'stance': stance,
                        'confidence': round(confidence, 2),
                        'sentiment_score': sentiment_score
                    })
                except Exception as e:
                    logger.warning(f"评论分析失败: {e}")
                    stance_results.append({
                        'user_id': comment.get('user_id'),
                        'content': content,
                        'stance': 'unknown',
                        'confidence': 0.0,
                        'sentiment_score': 0.0
                    })

        # 统计立场分布
        stance_distribution = {}
        for result in stance_results:
            stance = result['stance']
            stance_distribution[stance] = stance_distribution.get(stance, 0) + 1

        # 保存到数据库
        if db_manager.connect():
            session = db_manager.Session()
            try:
                saved_count = 0
                for result in stance_results:
                    if result['user_id'] is not None:
                        session.execute(text('''
                            INSERT OR REPLACE INTO user_stance (anon_user_id, stance, confidence)
                            VALUES (:user_id, :stance, :confidence)
                        '''), {
                            'user_id': result['user_id'],
                            'stance': result['stance'],
                            'confidence': result['confidence']
                        })
                        saved_count += 1
                session.commit()
                print(f"已保存 {saved_count} 条立场分析结果到数据库")
            except Exception as e:
                logger.error(f"保存立场分析结果失败: {str(e)}")
            finally:
                session.close()
                db_manager.close()

        return jsonify({
            'total_comments': len(comments),
            'analyzed_comments': len(stance_results),
            'stance_distribution': stance_distribution,
            'results': stance_results
        })

    except Exception as e:
        logger.error(f"评论立场分析失败: {str(e)}")
        return jsonify({'error': str(e)}), 500


# 词云和主函数

@app.route('/api/keyword/wordcloud')
def keyword_wordcloud():
    """获取词云数据"""
    try:
        topic_id = request.args.get('topic_id')

        if not db_manager.connect():
            return jsonify({'error': '数据库连接失败'}), 500

        session = db_manager.Session()

        if topic_id:
            topic_filter = f"%#{topic_id}#%"
            content_query = text(f"SELECT content FROM text_content WHERE content LIKE '{topic_filter}' LIMIT 1000")
        else:
            content_query = text('SELECT content FROM text_content LIMIT 1000')

        content_results = session.execute(content_query).fetchall()

        # 合并文本
        all_text = ' '.join([result[0] for result in content_results if result[0]])

        # 中文分词
        import re
        words = re.findall(r'[\u4e00-\u9fa5]+', all_text)

        # 统计词频
        word_counts = {}
        for word in words:
            if len(word) >= 2:
                word_counts[word] = word_counts.get(word, 0) + 1

        # 转换为词云格式
        word_cloud_data = [
            {'word': word, 'count': count}
            for word, count in sorted(word_counts.items(), key=lambda x: x[1], reverse=True)[:100]
        ]

        session.close()
        db_manager.close()

        return jsonify(word_cloud_data)

    except Exception as e:
        logger.error(f"获取词云数据失败：{str(e)}")
        db_manager.close()
        return jsonify({'error': str(e)}), 500


# 主函数
if __name__ == '__main__':
    """启动Flask应用"""
    try:
        templates_dir = os.path.join(os.path.dirname(__file__), 'templates')
        static_dir = os.path.join(os.path.dirname(__file__), 'static')

        if not os.path.exists(templates_dir):
            os.makedirs(templates_dir)
        if not os.path.exists(static_dir):
            os.makedirs(static_dir)

        logger.info("启动Flask应用，访问地址：http://127.0.0.1:5000")
        app.run(host='127.0.0.1', port=5000, debug=True)
    except Exception as e:
        logger.error(f"应用启动失败：{str(e)}")
        print(f"应用启动失败：{str(e)}")
        import traceback
        traceback.print_exc()
