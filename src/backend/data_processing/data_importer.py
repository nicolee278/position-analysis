#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据导入模块
功能：将爬虫采集的数据转换为数据库模型格式并导入数据库
作者：WebA项目组
时间：2024-05-05
"""

import os
import sys
import logging
import hashlib
from datetime import datetime
from src.backend.database import DatabaseManager

# 尝试导入微博爬虫，如果失败则使用空对象
# 注意：在CSV导入功能中，weibo_crawler实际上没有被使用
WeiboCrawler = None

# 添加项目根目录到导入路径
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))
import config.config as config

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

class DataImporter:
    """数据导入类"""
    
    def __init__(self):
        """初始化数据导入器"""
        self.db_manager = DatabaseManager()
        self.crawler = None
        # 如果WeiboCrawler可用，初始化它
        if WeiboCrawler is not None:
            try:
                self.crawler = WeiboCrawler()
            except Exception as e:
                logger.error(f"初始化微博爬虫失败: {str(e)}")
                self.crawler = None
        
    def anonymize_user_id(self, original_id):
        """将原始用户ID匿名化
        
        Args:
            original_id: 原始用户ID
            
        Returns:
            str: 匿名化后的用户ID
        """
        if not original_id:
            return ""
        return hashlib.md5(original_id.encode('utf-8')).hexdigest()[:32]
    
    def convert_posts_to_db(self, posts):
        """将微博帖子转换为数据库格式
        
        Args:
            posts: 爬虫采集的微博帖子列表
            
        Returns:
            tuple: (用户信息列表, 文本内容列表, 互动数据列表)
        """
        users = []
        texts = []
        interactions = []
        
        for post in posts:
            # 转换用户信息
            anon_user_id = self.anonymize_user_id(post.get('user_id', ''))
            
            user = {
                'anon_user_id': anon_user_id,
                'username': post.get('username', ''),
                'gender': '',  # 爬虫没有采集性别信息
                'location': '',  # 爬虫没有采集地区信息
                'description': '',  # 爬虫没有采集个人简介
                'followers_count': 0,  # 爬虫没有采集粉丝数
                'following_count': 0,  # 爬虫没有采集关注数
                'posts_count': 0,  # 爬虫没有采集发帖数
                'crawl_time': datetime.strptime(post.get('crawl_time', ''), '%Y-%m-%d %H:%M:%S')
            }
            users.append(user)
            
            # 转换文本内容
            text = {
                'content_id': post.get('post_id', ''),
                'anon_user_id': anon_user_id,
                'content': post.get('content', ''),
                'tokenized_content': '',  # 分词内容需要后续处理
                'content_type': 0,  # 0表示帖子
                'post_id': post.get('post_id', ''),
                'likes': post.get('likes', 0),
                'publish_time': None,  # 爬虫采集的时间格式需要转换
                'crawl_time': datetime.strptime(post.get('crawl_time', ''), '%Y-%m-%d %H:%M:%S')
            }
            texts.append(text)
            
            # 转换互动数据 - 这里只处理转发和评论作为互动
            # 转发互动
            if post.get('reposts', 0) > 0:
                repost_interaction = {
                    'source_anon_id': anon_user_id,
                    'target_anon_id': anon_user_id,  # 自己转发自己的微博
                    'interaction_type': 1,  # 1表示转发
                    'interaction_time': None,
                    'post_id': post.get('post_id', ''),
                    'weight': 1.0,
                    'crawl_time': datetime.strptime(post.get('crawl_time', ''), '%Y-%m-%d %H:%M:%S')
                }
                interactions.append(repost_interaction)
                
            # 评论互动
            if post.get('comments', 0) > 0:
                comment_interaction = {
                    'source_anon_id': anon_user_id,
                    'target_anon_id': anon_user_id,  # 自己评论自己的微博
                    'interaction_type': 0,  # 0表示回复/评论
                    'interaction_time': None,
                    'post_id': post.get('post_id', ''),
                    'weight': 1.0,
                    'crawl_time': datetime.strptime(post.get('crawl_time', ''), '%Y-%m-%d %H:%M:%S')
                }
                interactions.append(comment_interaction)
        
        return users, texts, interactions
    
    def convert_comments_to_db(self, comments, post_id):
        """将评论转换为数据库格式
        
        Args:
            comments: 爬虫采集的评论列表
            post_id: 关联的帖子ID
            
        Returns:
            tuple: (用户信息列表, 文本内容列表, 互动数据列表)
        """
        users = []
        texts = []
        interactions = []
        
        for comment in comments:
            # 转换用户信息
            anon_user_id = self.anonymize_user_id(comment.get('user_id', ''))
            
            user = {
                'anon_user_id': anon_user_id,
                'username': comment.get('username', ''),
                'gender': '',
                'location': '',
                'description': '',
                'followers_count': 0,
                'following_count': 0,
                'posts_count': 0,
                'crawl_time': datetime.strptime(comment.get('crawl_time', ''), '%Y-%m-%d %H:%M:%S')
            }
            users.append(user)
            
            # 转换文本内容
            text = {
                'content_id': comment.get('comment_id', ''),
                'anon_user_id': anon_user_id,
                'content': comment.get('content', ''),
                'tokenized_content': '',
                'content_type': 1,  # 1表示评论
                'post_id': post_id,
                'likes': comment.get('likes', 0),
                'publish_time': None,
                'crawl_time': datetime.strptime(comment.get('crawl_time', ''), '%Y-%m-%d %H:%M:%S')
            }
            texts.append(text)
            
            # 转换互动数据 - 评论作为互动
            reply_to_user_id = comment.get('reply_to', '')
            target_anon_id = self.anonymize_user_id(reply_to_user_id) if reply_to_user_id else anon_user_id
            
            interaction = {
                'source_anon_id': anon_user_id,
                'target_anon_id': target_anon_id,
                'interaction_type': 0,  # 0表示回复/评论
                'interaction_time': None,
                'post_id': post_id,
                'weight': 1.0,
                'crawl_time': datetime.strptime(comment.get('crawl_time', ''), '%Y-%m-%d %H:%M:%S')
            }
            interactions.append(interaction)
        
        return users, texts, interactions
    
    def convert_users_to_db(self, users):
        """将用户信息转换为数据库格式
        
        Args:
            users: 爬虫采集的用户信息列表
            
        Returns:
            list: 数据库格式的用户信息列表
        """
        db_users = []
        
        for user in users:
            db_user = {
                'anon_user_id': self.anonymize_user_id(user.get('user_id', '')),
                'username': user.get('username', ''),
                'gender': user.get('gender', ''),
                'location': user.get('location', ''),
                'description': user.get('description', ''),
                'followers_count': user.get('followers_count', 0),
                'following_count': user.get('following_count', 0),
                'posts_count': user.get('posts_count', 0),
                'crawl_time': datetime.strptime(user.get('crawl_time', ''), '%Y-%m-%d %H:%M:%S')
            }
            db_users.append(db_user)
        
        return db_users
    
    def import_topic_data(self, topic, max_pages=5, collect_comments=True):
        """导入指定话题的数据
        
        Args:
            topic: 话题名称
            max_pages: 最大采集页数
            collect_comments: 是否采集评论
            
        Returns:
            dict: 导入结果统计
        """
        logger.info(f"开始导入话题: {topic}")
        
        # 连接数据库
        if not self.db_manager.connect():
            logger.error("数据库连接失败")
            return {'error': '数据库连接失败'}
        
        try:
            # 采集话题数据
            results = self.crawler.run([topic], max_pages, collect_comments)
            
            # 转换并导入数据
            all_users = []
            all_texts = []
            all_interactions = []
            
            # 转换帖子数据
            if results.get('posts', []):
                users, texts, interactions = self.convert_posts_to_db(results['posts'])
                all_users.extend(users)
                all_texts.extend(texts)
                all_interactions.extend(interactions)
                
            # 转换评论数据
            if results.get('comments', []):
                for comment in results['comments']:
                    post_id = comment.get('post_id', '')
                    users, texts, interactions = self.convert_comments_to_db([comment], post_id)
                    all_users.extend(users)
                    all_texts.extend(texts)
                    all_interactions.extend(interactions)
            
            # 转换用户信息
            if results.get('users', []):
                db_users = self.convert_users_to_db(results['users'])
                all_users.extend(db_users)
            
            # 去重
            unique_users = {user['anon_user_id']: user for user in all_users}.values()
            unique_texts = {text['content_id']: text for text in all_texts}.values()
            
            # 导入数据库
            user_count = self.db_manager.insert_user_info(list(unique_users))
            text_count = self.db_manager.insert_text_content(list(unique_texts))
            interaction_count = self.db_manager.insert_interaction_data(all_interactions)
            
            # 关闭数据库连接
            self.db_manager.close()
            
            logger.info(f"话题{topic}数据导入完成")
            
            return {
                'topic': topic,
                'users_imported': user_count,
                'texts_imported': text_count,
                'interactions_imported': interaction_count,
                'posts_collected': len(results.get('posts', [])),
                'comments_collected': len(results.get('comments', [])),
                'users_collected': len(results.get('users', []))
            }
            
        except Exception as e:
            logger.error(f"导入话题{topic}数据失败: {str(e)}")
            self.db_manager.close()
            return {'error': str(e)}
    
    def import_from_weibo_csv(self, posts_file, comments_file, topic):
        """从CSV文件导入微博数据
        
        Args:
            posts_file: 微博帖子CSV文件路径
            comments_file: 评论CSV文件路径
            topic: 话题名称
            
        Returns:
            dict: 导入结果统计
        """
        import pandas as pd
        from datetime import datetime
        
        logger.info(f"开始从CSV文件导入话题{topic}数据")
        
        # 连接数据库
        if not self.db_manager.connect():
            logger.error("数据库连接失败")
            return {'error': '数据库连接失败'}
        
        try:
            # 读取微博帖子CSV
            posts_df = pd.read_csv(posts_file, encoding='utf-8')
            
            # 转换帖子数据
            all_users = []
            all_texts = []
            all_interactions = []
            
            # 处理帖子
            for _, post in posts_df.iterrows():
                # 转换用户信息
                user_id = str(post.get('用户ID', ''))
                anon_user_id = self.anonymize_user_id(user_id)
                
                user = {
                    'anon_user_id': anon_user_id,
                    'username': post.get('用户名', ''),
                    'gender': '',
                    'location': '',
                    'description': '',
                    'followers_count': 0,
                    'following_count': 0,
                    'posts_count': 0,
                    'crawl_time': datetime.strptime(post.get('爬取时间', ''), '%Y-%m-%d %H:%M:%S')
                }
                all_users.append(user)
                
                # 转换文本内容
                publish_time_str = post.get('发布时间', '')
                publish_time = None
                try:
                    # 尝试解析不同格式的时间
                    if '月' in publish_time_str and '日' in publish_time_str:
                        # 格式：11月27日 18:29
                        publish_time = datetime.strptime(publish_time_str.strip(), '%m月%d日 %H:%M')
                        publish_time = publish_time.replace(year=2025)  # 假设是2025年的数据
                    else:
                        # 格式：Thu Nov 27 20:08:08 +0800 2025
                        publish_time = datetime.strptime(publish_time_str.strip(), '%a %b %d %H:%M:%S %z %Y')
                except:
                    pass
                    
                # 处理点赞数字段
                likes = post.get('点赞数', 0)
                try:
                    likes = int(str(likes).strip())
                except:
                    likes = 0
                    
                text = {
                    'content_id': str(post.get('微博ID', '')),
                    'anon_user_id': anon_user_id,
                    'content': post.get('微博内容', ''),
                    'tokenized_content': '',
                    'content_type': 0,  # 0表示帖子
                    'post_id': str(post.get('微博ID', '')),
                    'likes': likes,
                    'publish_time': publish_time,
                    'crawl_time': datetime.strptime(post.get('爬取时间', ''), '%Y-%m-%d %H:%M:%S')
                }
                all_texts.append(text)
                
                # 转换互动数据 - 转发
                reposts = post.get('转发数', 0)
                try:
                    reposts = int(str(reposts).strip())
                except:
                    reposts = 0
                    
                if reposts > 0:
                    repost_interaction = {
                        'source_anon_id': anon_user_id,
                        'target_anon_id': anon_user_id,  # 自己转发自己的微博
                        'interaction_type': 1,  # 1表示转发
                        'interaction_time': publish_time,
                        'post_id': str(post.get('微博ID', '')),
                        'weight': 1.0,
                        'crawl_time': datetime.strptime(post.get('爬取时间', ''), '%Y-%m-%d %H:%M:%S')
                    }
                    all_interactions.append(repost_interaction)
                    
                # 转换互动数据 - 评论
                comments = post.get('评论数', 0)
                try:
                    comments = int(str(comments).strip())
                except:
                    comments = 0
                    
                if comments > 0:
                    comment_interaction = {
                        'source_anon_id': anon_user_id,
                        'target_anon_id': anon_user_id,  # 自己评论自己的微博
                        'interaction_type': 0,  # 0表示回复/评论
                        'interaction_time': publish_time,
                        'post_id': str(post.get('微博ID', '')),
                        'weight': 1.0,
                        'crawl_time': datetime.strptime(post.get('爬取时间', ''), '%Y-%m-%d %H:%M:%S')
                    }
                    all_interactions.append(comment_interaction)
            
            # 读取评论CSV
            comments_df = pd.read_csv(comments_file, encoding='utf-8')
            
            # 处理评论
            for _, comment in comments_df.iterrows():
                # 转换用户信息
                user_id = str(comment.get('用户ID', ''))
                anon_user_id = self.anonymize_user_id(user_id)
                
                user = {
                    'anon_user_id': anon_user_id,
                    'username': comment.get('用户昵称', ''),
                    'gender': '',
                    'location': '',
                    'description': '',
                    'followers_count': 0,
                    'following_count': 0,
                    'posts_count': 0,
                    'crawl_time': datetime.strptime(comment.get('爬取时间', ''), '%Y-%m-%d %H:%M:%S')
                }
                all_users.append(user)
                
                # 转换文本内容
                publish_time_str = comment.get('发布时间', '')
                publish_time = None
                try:
                    # 尝试解析不同格式的时间
                    if '月' in publish_time_str and '日' in publish_time_str:
                        # 格式：11月27日 18:29
                        publish_time = datetime.strptime(publish_time_str.strip(), '%m月%d日 %H:%M')
                        publish_time = publish_time.replace(year=2025)  # 假设是2025年的数据
                    else:
                        # 格式：Thu Nov 27 20:08:08 +0800 2025
                        publish_time = datetime.strptime(publish_time_str.strip(), '%a %b %d %H:%M:%S %z %Y')
                except:
                    pass
                    
                text = {
                    'content_id': f"comment_{comment.name}",  # 使用行索引作为评论ID
                    'anon_user_id': anon_user_id,
                    'content': comment.get('评论内容', ''),
                    'tokenized_content': '',
                    'content_type': 1,  # 1表示评论
                    'post_id': str(comment.get('微博ID', '')),
                    'likes': comment.get('点赞数', 0),
                    'publish_time': publish_time,
                    'crawl_time': datetime.strptime(comment.get('爬取时间', ''), '%Y-%m-%d %H:%M:%S')
                }
                all_texts.append(text)
                
                # 转换互动数据 - 评论
                reply_to = comment.get('回复人', '')
                # 对于回复人，我们没有其用户ID，所以只能匿名化为空
                target_anon_id = self.anonymize_user_id('') if reply_to else anon_user_id
                
                interaction = {
                    'source_anon_id': anon_user_id,
                    'target_anon_id': target_anon_id,
                    'interaction_type': 0,  # 0表示回复/评论
                    'interaction_time': publish_time,
                    'post_id': str(comment.get('微博ID', '')),
                    'weight': 1.0,
                    'crawl_time': datetime.strptime(comment.get('爬取时间', ''), '%Y-%m-%d %H:%M:%S')
                }
                all_interactions.append(interaction)
            
            # 去重
            unique_users = {user['anon_user_id']: user for user in all_users}.values()
            unique_texts = {text['content_id']: text for text in all_texts}.values()
            
            # 导入数据库
            user_count = self.db_manager.insert_user_info(list(unique_users))
            text_count = self.db_manager.insert_text_content(list(unique_texts))
            interaction_count = self.db_manager.insert_interaction_data(all_interactions)
            
            # 关闭数据库连接
            self.db_manager.close()
            
            logger.info(f"CSV文件数据导入完成")
            
            return {
                'topic': topic,
                'users_imported': user_count,
                'texts_imported': text_count,
                'interactions_imported': interaction_count,
                'posts_collected': len(posts_df),
                'comments_collected': len(comments_df)
            }
            
        except Exception as e:
            logger.error(f"导入CSV文件数据失败: {str(e)}")
            self.db_manager.close()
            return {'error': str(e)}


if __name__ == "__main__":
    # 测试数据导入
    importer = DataImporter()
    
    # 导入CSV数据示例
    posts_file = "d:\\GitProjects\\position-analysis\\weibo_data\\香港大火_微博数据.csv"
    comments_file = "d:\\GitProjects\\position-analysis\\weibo_data\\香港大火_评论数据.csv"
    topic = "香港大火"
    
    result = importer.import_from_weibo_csv(posts_file, comments_file, topic)
    print(f"导入结果: {result}")

