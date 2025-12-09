#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
话题实时分析模块
功能：
1. 实时监控和分析网络话题
2. 提供话题热度、情感倾向、用户参与度等分析指标
3. 支持话题选择和对比分析
作者：WebA项目组
时间：2024-05-05
"""

import os
import sys
import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# 添加项目根目录到导入路径
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))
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

class TopicAnalyzer:
    """话题分析类"""
    
    def __init__(self):
        """初始化话题分析器"""
        self.db_manager = DatabaseManager()
    
    def get_topic_heat(self, topic, time_range='24h'):
        """获取话题热度
        
        Args:
            topic: 话题名称
            time_range: 时间范围 (24h, 7d, 30d, all)
            
        Returns:
            dict: 话题热度分析结果
        """
        logger.info(f"获取话题热度: {topic}, 时间范围: {time_range}")
        
        if not self.db_manager.connect():
            logger.error("数据库连接失败")
            return {'error': '数据库连接失败'}
        
        try:
            session = self.db_manager.Session()
            
            # 计算时间范围
            end_time = datetime.now()
            if time_range == '24h':
                start_time = end_time - timedelta(hours=24)
            elif time_range == '7d':
                start_time = end_time - timedelta(days=7)
            elif time_range == '30d':
                start_time = end_time - timedelta(days=30)
            else:
                start_time = datetime.min
            
            # 查询包含话题的文本内容
            query = '''
                SELECT COUNT(*) as post_count,
                       SUM(tc.likes) as total_likes,
                       COUNT(DISTINCT tc.anon_user_id) as unique_users,
                       DATE(tc.publish_time) as publish_date
                FROM text_content tc
                WHERE tc.content LIKE :topic
                AND tc.publish_time BETWEEN :start_time AND :end_time
                GROUP BY publish_date
                ORDER BY publish_date
            '''
            
            results = session.execute(query, {
                'topic': f'%{topic}%',
                'start_time': start_time,
                'end_time': end_time
            }).fetchall()
            
            session.close()
            self.db_manager.close()
            
            # 计算总热度
            total_posts = sum(r.post_count for r in results)
            total_likes = sum(r.total_likes for r in results)
            total_users = max(r.unique_users for r in results) if results else 0
            
            # 构建时间序列数据
            date_series = [r.publish_date.strftime('%Y-%m-%d') if r.publish_date else '未知' for r in results]
            post_series = [r.post_count for r in results]
            like_series = [r.total_likes for r in results]
            user_series = [r.unique_users for r in results]
            
            return {
                'topic': topic,
                'time_range': time_range,
                'total_posts': total_posts,
                'total_likes': total_likes,
                'unique_users': total_users,
                'heat_score': total_posts * 2 + total_likes * 0.1 + total_users * 5,  # 热度计算公式
                'time_series': {
                    'dates': date_series,
                    'posts': post_series,
                    'likes': like_series,
                    'users': user_series
                }
            }
            
        except Exception as e:
            logger.error(f"获取话题热度失败: {str(e)}")
            self.db_manager.close()
            return {'error': str(e)}
    
    def get_topic_sentiment(self, topic):
        """获取话题情感倾向
        
        Args:
            topic: 话题名称
            
        Returns:
            dict: 话题情感分析结果
        """
        logger.info(f"获取话题情感倾向: {topic}")
        
        if not self.db_manager.connect():
            logger.error("数据库连接失败")
            return {'error': '数据库连接失败'}
        
        try:
            session = self.db_manager.Session()
            
            # 查询用户立场分布
            query = '''
                SELECT us.stance, COUNT(*) as count
                FROM text_content tc
                LEFT JOIN user_stance us ON tc.anon_user_id = us.anon_user_id
                WHERE tc.content LIKE :topic
                GROUP BY us.stance
            '''
            
            results = session.execute(query, {'topic': f'%{topic}%'}).fetchall()
            
            session.close()
            self.db_manager.close()
            
            # 计算情感分布
            sentiment_dist = {
                'support': 0,
                'oppose': 0,
                'neutral': 0,
                'unknown': 0
            }
            
            for r in results:
                if r.stance in sentiment_dist:
                    sentiment_dist[r.stance] = r.count
                else:
                    sentiment_dist['unknown'] += r.count
            
            # 计算极化程度
            total = sum(sentiment_dist.values())
            if total > 0:
                support_ratio = sentiment_dist['support'] / total
                oppose_ratio = sentiment_dist['oppose'] / total
                neutral_ratio = sentiment_dist['neutral'] / total
                
                polarization = abs(support_ratio - oppose_ratio)  # 极化程度 (0-1)
                consensus = neutral_ratio  # 共识程度 (0-1)
            else:
                support_ratio = oppose_ratio = neutral_ratio = polarization = consensus = 0
            
            return {
                'topic': topic,
                'sentiment_distribution': sentiment_dist,
                'support_ratio': support_ratio,
                'oppose_ratio': oppose_ratio,
                'neutral_ratio': neutral_ratio,
                'polarization': polarization,
                'consensus': consensus
            }
            
        except Exception as e:
            logger.error(f"获取话题情感倾向失败: {str(e)}")
            self.db_manager.close()
            return {'error': str(e)}
    
    def get_topic_interaction_network(self, topic, top_users=20):
        """获取话题互动网络
        
        Args:
            topic: 话题名称
            top_users: 最多返回的用户数
            
        Returns:
            dict: 话题互动网络数据
        """
        logger.info(f"获取话题互动网络: {topic}, 前{top_users}个用户")
        
        if not self.db_manager.connect():
            logger.error("数据库连接失败")
            return {'error': '数据库连接失败'}
        
        try:
            session = self.db_manager.Session()
            
            # 查询参与话题的用户
            user_query = '''
                SELECT tc.anon_user_id,
                       COUNT(*) as post_count,
                       SUM(tc.likes) as total_likes,
                       us.stance
                FROM text_content tc
                LEFT JOIN user_stance us ON tc.anon_user_id = us.anon_user_id
                WHERE tc.content LIKE :topic
                GROUP BY tc.anon_user_id, us.stance
                ORDER BY post_count DESC, total_likes DESC
                LIMIT :top_users
            '''
            
            users = session.execute(user_query, {
                'topic': f'%{topic}%',
                'top_users': top_users
            }).fetchall()
            
            if not users:
                session.close()
                self.db_manager.close()
                return {
                    'topic': topic,
                    'nodes': [],
                    'edges': []
                }
            
            # 获取用户ID列表
            user_ids = [u.anon_user_id for u in users]
            
            # 查询用户间的互动
            interaction_query = '''
                SELECT id.source_anon_id,
                       id.target_anon_id,
                       COUNT(*) as interaction_count,
                       id.interaction_type
                FROM interaction_data id
                WHERE id.source_anon_id IN :user_ids
                AND id.target_anon_id IN :user_ids
                GROUP BY id.source_anon_id, id.target_anon_id, id.interaction_type
            '''
            
            interactions = session.execute(interaction_query, {
                'user_ids': tuple(user_ids)
            }).fetchall()
            
            session.close()
            self.db_manager.close()
            
            # 构建节点数据
            nodes = []
            for user in users:
                nodes.append({
                    'id': user.anon_user_id,
                    'name': user.anon_user_id[:8],  # 只显示前8位匿名ID
                    'stance': user.stance if user.stance else 'unknown',
                    'post_count': user.post_count,
                    'total_likes': user.total_likes
                })
            
            # 构建边数据
            edges = []
            for interaction in interactions:
                edges.append({
                    'from': interaction.source_anon_id,
                    'to': interaction.target_anon_id,
                    'weight': interaction.interaction_count,
                    'type': interaction.interaction_type
                })
            
            return {
                'topic': topic,
                'nodes': nodes,
                'edges': edges,
                'total_nodes': len(nodes),
                'total_edges': len(edges)
            }
            
        except Exception as e:
            logger.error(f"获取话题互动网络失败: {str(e)}")
            self.db_manager.close()
            return {'error': str(e)}
    
    def compare_topics(self, topics, metric='heat'):
        """对比多个话题
        
        Args:
            topics: 话题列表
            metric: 对比指标 (heat, sentiment, polarization)
            
        Returns:
            dict: 话题对比结果
        """
        logger.info(f"对比话题: {topics}, 指标: {metric}")
        
        results = []
        
        for topic in topics:
            if metric == 'heat':
                data = self.get_topic_heat(topic)
                if 'error' not in data:
                    results.append({
                        'topic': topic,
                        'heat_score': data['heat_score'],
                        'total_posts': data['total_posts'],
                        'total_likes': data['total_likes'],
                        'unique_users': data['unique_users']
                    })
            elif metric == 'sentiment':
                data = self.get_topic_sentiment(topic)
                if 'error' not in data:
                    results.append({
                        'topic': topic,
                        'support_ratio': data['support_ratio'],
                        'oppose_ratio': data['oppose_ratio'],
                        'neutral_ratio': data['neutral_ratio']
                    })
            elif metric == 'polarization':
                data = self.get_topic_sentiment(topic)
                if 'error' not in data:
                    results.append({
                        'topic': topic,
                        'polarization': data['polarization'],
                        'consensus': data['consensus']
                    })
        
        # 排序结果
        if metric == 'heat':
            results.sort(key=lambda x: x['heat_score'], reverse=True)
        elif metric == 'polarization':
            results.sort(key=lambda x: x['polarization'], reverse=True)
        
        return {
            'topics': topics,
            'metric': metric,
            'results': results
        }
    
    def get_trending_topics(self, limit=10):
        """获取热门话题
        
        Args:
            limit: 最多返回的话题数
            
        Returns:
            list: 热门话题列表
        """
        logger.info(f"获取热门话题，前{limit}个")
        
        if not self.db_manager.connect():
            logger.error("数据库连接失败")
            return {'error': '数据库连接失败'}
        
        try:
            session = self.db_manager.Session()
            
            # 查询最近24小时的热门话题
            query = '''
                SELECT 
                    REGEXP_SUBSTR(tc.content, '#[^#]+#') as topic,
                    COUNT(*) as post_count,
                    SUM(tc.likes) as total_likes,
                    COUNT(DISTINCT tc.anon_user_id) as unique_users
                FROM text_content tc
                WHERE tc.publish_time > DATE_SUB(NOW(), INTERVAL 24 HOUR)
                AND tc.content LIKE '#%#'
                GROUP BY topic
                HAVING topic IS NOT NULL
                ORDER BY post_count DESC, total_likes DESC
                LIMIT :limit
            '''
            
            results = session.execute(query, {'limit': limit}).fetchall()
            
            session.close()
            self.db_manager.close()
            
            # 构建热门话题列表
            trending_topics = []
            for r in results:
                if r.topic:
                    trending_topics.append({
                        'topic': r.topic.strip(),
                        'post_count': r.post_count,
                        'total_likes': r.total_likes,
                        'unique_users': r.unique_users,
                        'heat_score': r.post_count * 2 + r.total_likes * 0.1 + r.unique_users * 5
                    })
            
            return trending_topics
            
        except Exception as e:
            logger.error(f"获取热门话题失败: {str(e)}")
            self.db_manager.close()
            return {'error': str(e)}

if __name__ == "__main__":
    # 测试话题分析器
    analyzer = TopicAnalyzer()
    
    # 测试获取话题热度
    heat = analyzer.get_topic_heat("#微博回声室效应#")
    print(f"话题热度: {heat}")
    
    # 测试获取话题情感
    sentiment = analyzer.get_topic_sentiment("#微博回声室效应#")
    print(f"话题情感: {sentiment}")
    
    # 测试对比话题
    comparison = analyzer.compare_topics(["#微博回声室效应#", "#网络舆论#"], metric='heat')
    print(f"话题对比: {comparison}")
