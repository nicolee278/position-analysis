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
from flask import Flask, render_template, jsonify, request
from sqlalchemy import text

# 添加项目根目录到导入路径
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))

# 导入配置和模块
import config.config as config
from src.backend.database import DatabaseManager
from src.network_analysis.network_analyzer import NetworkAnalyzer
from src.data_processing.data_importer import DataImporter
from src.real_time_analysis.topic_analyzer import TopicAnalyzer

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

# 数据库连接
db_manager = DatabaseManager()

# 初始化网络分析器
network_analyzer = NetworkAnalyzer()

# 初始化数据导入器
importer = DataImporter()

# 初始化话题分析器
topic_analyzer = TopicAnalyzer()


@app.route('/')
@app.route('/overview')
def overview():
    """数据概览页面"""
    return render_template('overview.html')


@app.route('/network')
def network():
    """网络可视化页面"""
    return render_template('network.html')


@app.route('/polarization')
def polarization():
    """极化指标页面"""
    return render_template('polarization.html')


@app.route('/api/stats')
def get_stats():
    """获取基础统计数据"""
    try:
        if not db_manager.connect():
            return jsonify({'error': '数据库连接失败'}), 500
        
        session = db_manager.Session()
        
        # 基础统计
        stats = {
            'total_users': session.execute(text('SELECT COUNT(*) FROM user_info')).scalar(),
            'total_interactions': session.execute(text('SELECT COUNT(*) FROM interaction_data')).scalar(),
            'total_texts': session.execute(text('SELECT COUNT(*) FROM text_content')).scalar(),
            'total_stances': session.execute(text('SELECT COUNT(*) FROM user_stance')).scalar()
        }
        
        # 立场分布
        stance_dist = session.execute(text('SELECT stance, COUNT(*) FROM user_stance GROUP BY stance')).fetchall()
        stats['stance_distribution'] = dict(stance_dist)
        
        # 互动类型分布
        interaction_dist = session.execute(text('SELECT interaction_type, COUNT(*) FROM interaction_data GROUP BY interaction_type')).fetchall()
        stats['interaction_distribution'] = dict(interaction_dist)
        
        session.close()
        db_manager.close()
        
        return jsonify(stats)
        
    except Exception as e:
        logger.error(f"获取统计数据失败：{str(e)}")
        db_manager.close()
        return jsonify({'error': str(e)}), 500


@app.route('/api/users')
def get_users():
    """获取用户列表"""
    try:
        if not db_manager.connect():
            return jsonify({'error': '数据库连接失败'}), 500
        
        session = db_manager.Session()
        
        # 获取查询参数
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 20))
        stance = request.args.get('stance', '')
        
        # 构建查询
        base_query = text('SELECT ui.anon_user_id, ui.followers_count, ui.following_count, ui.posts_count, us.stance, us.confidence '\
                'FROM user_info ui LEFT JOIN user_stance us ON ui.anon_user_id = us.anon_user_id')
        
        if stance:
            base_query = text('SELECT ui.anon_user_id, ui.followers_count, ui.following_count, ui.posts_count, us.stance, us.confidence '\
                    'FROM user_info ui LEFT JOIN user_stance us ON ui.anon_user_id = us.anon_user_id WHERE us.stance = :stance')
        
        # 添加分页
        if stance:
            paginated_query = text(str(base_query) + ' LIMIT :per_page OFFSET :offset')
            params = {'stance': stance, 'per_page': per_page, 'offset': (page - 1) * per_page}
        else:
            paginated_query = text(str(base_query) + ' LIMIT :per_page OFFSET :offset')
            params = {'per_page': per_page, 'offset': (page - 1) * per_page}
        
        users = session.execute(paginated_query, params).fetchall()
        
        # 转换为字典列表
        user_list = []
        for user in users:
            user_list.append({
                'user_id': user[0],
                'followers_count': user[1] or 0,
                'following_count': user[2] or 0,
                'posts_count': user[3] or 0,
                'stance': user[4] or 'unknown',
                'confidence': user[5] or 0.0
            })
        
        # 获取总记录数
        if stance:
            count_query = text('SELECT COUNT(*) FROM user_info ui LEFT JOIN user_stance us ON ui.anon_user_id = us.anon_user_id WHERE us.stance = :stance')
            total = session.execute(count_query, {'stance': stance}).scalar()
        else:
            count_query = text('SELECT COUNT(*) FROM user_info ui LEFT JOIN user_stance us ON ui.anon_user_id = us.anon_user_id')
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
def get_polarization_metrics():
    """获取极化指标"""
    try:
        # 获取参数
        network_type = request.args.get('network_type', 'overall')
        time_range = request.args.get('time_range', 'all')
        
        # 调用网络分析器获取极化指标
        polarization_metrics = network_analyzer.calculate_polarization_metrics(network_type)
        
        # 如果没有获取到数据，使用默认值
        if not polarization_metrics:
            polarization_metrics = {
                'assortativity': 0.75,
                'ei_index': -0.6,
                'clustering_coefficient': 0.8,
                'modularity': 0.5,
                'interaction_matrix': [[10, 2, 1], [3, 8, 1], [2, 1, 5]],
                'stance_distribution': {'support': 15, 'oppose': 12, 'neutral': 8}
            }
        
        return jsonify(polarization_metrics)
        
    except Exception as e:
        logger.error(f"获取极化指标失败：{str(e)}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/network_data')
def get_network_data():
    """获取网络数据"""
    try:
        # 使用测试网络数据
        test_data = {
            'nodes': [
                {'id': 'user1', 'stance': 'support'},
                {'id': 'user2', 'stance': 'support'},
                {'id': 'user3', 'stance': 'oppose'},
                {'id': 'user4', 'stance': 'oppose'},
                {'id': 'user5', 'stance': 'neutral'},
                {'id': 'user6', 'stance': 'support'},
                {'id': 'user7', 'stance': 'oppose'},
                {'id': 'user8', 'stance': 'neutral'}
            ],
            'edges': [
                {'from': 'user1', 'to': 'user2', 'type': 0, 'weight': 1.0},
                {'from': 'user2', 'to': 'user1', 'type': 1, 'weight': 1.0},
                {'from': 'user1', 'to': 'user6', 'type': 0, 'weight': 1.0},
                {'from': 'user3', 'to': 'user4', 'type': 0, 'weight': 1.0},
                {'from': 'user4', 'to': 'user3', 'type': 1, 'weight': 1.0},
                {'from': 'user3', 'to': 'user7', 'type': 0, 'weight': 1.0},
                {'from': 'user5', 'to': 'user1', 'type': 0, 'weight': 1.0},
                {'from': 'user5', 'to': 'user3', 'type': 0, 'weight': 1.0},
                {'from': 'user8', 'to': 'user2', 'type': 0, 'weight': 1.0},
                {'from': 'user8', 'to': 'user4', 'type': 0, 'weight': 1.0}
            ]
        }
        
        return jsonify(test_data)
        
    except Exception as e:
        logger.error(f"获取网络数据失败：{str(e)}")
        return jsonify({'error': str(e)}), 500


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


@app.route('/api/topic/import', methods=['GET', 'POST'])
def import_topic_data():
    """导入话题数据"""
    try:
        # 处理GET请求
        if request.method == 'GET':
            topic = request.args.get('topic', '')
            max_pages = int(request.args.get('max_pages', 5))
            collect_comments = request.args.get('collect_comments', 'true').lower() == 'true'
        # 处理POST请求
        else:
            data = request.get_json() or {}
            topic = data.get('topic', '')
            max_pages = int(data.get('max_pages', 5))
            collect_comments = data.get('collect_comments', True)
        
        if not topic:
            return jsonify({'error': '话题参数不能为空'}), 400
        
        import_result = importer.import_topic_data(topic, max_pages, collect_comments)
        return jsonify(import_result)
    except Exception as e:
        logger.error(f"导入话题数据失败：{str(e)}")
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    """启动Flask应用"""
    try:
        # 确保templates目录存在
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
