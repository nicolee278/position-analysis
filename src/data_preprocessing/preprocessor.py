#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据预处理模块
功能：实现文本清洗、数据过滤、用户匿名化等功能，为后续分析准备干净的数据
作者：WebA项目组
时间：2024-05-05
"""

import json
import csv
import os
import re
import hashlib
import logging
import string
import pandas as pd
import numpy as np
from datetime import datetime
from bs4 import BeautifulSoup
from config import config

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(config['LOG_PATH']),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('data_preprocessor')

class DataPreprocessor:
    """数据预处理类"""
    
    def __init__(self):
        """初始化预处理模块"""
        self.raw_data_path = config['RAW_DATA_PATH']
        self.processed_data_path = config['PROCESSED_DATA_PATH']
        self.stopwords_path = config['STOPWORDS_PATH']
        
        # 加载停用词
        self.stopwords = self.load_stopwords()
        
        # 创建输出目录
        os.makedirs(self.processed_data_path, exist_ok=True)
    
    def load_stopwords(self):
        """加载中文停用词列表
        
        Returns:
            set: 停用词集合
        """
        stopwords = set()
        try:
            with open(self.stopwords_path, 'r', encoding='utf-8') as f:
                for line in f:
                    word = line.strip()
                    if word:
                        stopwords.add(word)
            logger.info(f"成功加载停用词，共{len(stopwords)}个")
        except Exception as e:
            logger.error(f"加载停用词失败: {str(e)}")
            # 使用默认停用词
            stopwords = set(['的', '了', '和', '是', '在', '我', '有', '不是', '就', '人'])
        return stopwords
    
    def anonymize_user_id(self, user_id):
        """用户ID匿名化处理（MD5加密）
        
        Args:
            user_id: 原始用户ID
            
        Returns:
            string: 匿名化后的用户ID
        """
        if not user_id:
            return ''
        return hashlib.md5(str(user_id).encode('utf-8')).hexdigest()
    
    def clean_text(self, text):
        """文本清洗，实现至少6项基础技术
        
        Args:
            text: 原始文本
            
        Returns:
            string: 清洗后的文本
        """
        if not text:
            return ''
        
        # 1. BeautifulSoup去除HTML标签
        text = BeautifulSoup(text, 'html.parser').get_text()
        
        # 2. strip()去除空白字符
        text = text.strip()
        
        # 3. replace()去除多余空白
        text = re.sub(r'\s+', ' ', text)
        
        # 4. re.sub()去除URL
        text = re.sub(r'http\S+|www\S+|https\S+', '', text, flags=re.MULTILINE)
        
        # 5. re.sub()去除数字
        text = re.sub(r'\d+', '', text)
        
        # 6. string.punctuation去除标点
        translator = str.maketrans('', '', string.punctuation + '，。！？；：【】（）《》“”‘’、')
        text = text.translate(translator)
        
        return text
    
    def tokenize_text(self, text):
        """中文分词
        
        Args:
            text: 清洗后的文本
            
        Returns:
            list: 分词后的词语列表
        """
        if not text:
            return []
        
        # 使用简单的分词方法（实际项目中可使用jieba等更专业的分词库）
        # 这里为了演示，使用基本的字符级分词，实际项目应替换为jieba
        words = list(text)  # 简单的字符级分词，实际应使用：import jieba; words = jieba.lcut(text)
        
        # 去停用词
        words = [word for word in words if word not in self.stopwords and len(word) > 0]
        
        return words
    
    def filter_users_by_interactions(self, users_data, interactions_data, min_interactions=3):
        """根据互动次数过滤无效用户
        
        Args:
            users_data: 用户数据
            interactions_data: 互动数据
            min_interactions: 最小互动次数阈值
            
        Returns:
            tuple: (过滤后的用户数据, 过滤后的互动数据)
        """
        logger.info(f"开始过滤互动次数<{min_interactions}的用户")
        
        # 统计每个用户的互动次数
        user_interaction_count = {}
        for interaction in interactions_data:
            source_id = interaction.get('source_user_id', '')
            target_id = interaction.get('target_user_id', '')
            
            if source_id:
                user_interaction_count[source_id] = user_interaction_count.get(source_id, 0) + 1
            if target_id:
                user_interaction_count[target_id] = user_interaction_count.get(target_id, 0) + 1
        
        # 过滤有效用户
        valid_user_ids = set()
        for user_id, count in user_interaction_count.items():
            if count >= min_interactions:
                valid_user_ids.add(user_id)
        
        # 过滤用户数据
        filtered_users = [user for user in users_data if user.get('user_id', '') in valid_user_ids]
        
        # 过滤互动数据
        filtered_interactions = [
            interaction for interaction in interactions_data 
            if interaction.get('source_user_id', '') in valid_user_ids 
            and interaction.get('target_user_id', '') in valid_user_ids
        ]
        
        logger.info(f"用户过滤完成：原始{len(users_data)}个用户，过滤后{len(filtered_users)}个用户")
        logger.info(f"互动过滤完成：原始{len(interactions_data)}条互动，过滤后{len(filtered_interactions)}条互动")
        
        return filtered_users, filtered_interactions
    
    def detect_bots(self, users_data, interactions_data):
        """基于行为频率的机器人检测
        
        Args:
            users_data: 用户数据
            interactions_data: 互动数据
            
        Returns:
            tuple: (非机器人用户数据, 非机器人互动数据)
        """
        logger.info("开始检测机器人用户")
        
        # 简单的机器人检测规则：
        # 1. 关注数远大于粉丝数（比例>10）
        # 2. 发布微博数极少（<5）
        # 3. 互动频率异常高（互动次数>1000）
        
        bot_user_ids = set()
        
        for user in users_data:
            followers = user.get('followers_count', 0)
            following = user.get('following_count', 0)
            posts = user.get('posts_count', 0)
            
            # 规则1：关注数远大于粉丝数
            if followers > 0 and following / followers > 10:
                bot_user_ids.add(user.get('user_id', ''))
            
            # 规则2：发布微博数极少
            if posts < 5:
                bot_user_ids.add(user.get('user_id', ''))
        
        # 规则3：互动频率异常高
        user_interaction_count = {}
        for interaction in interactions_data:
            source_id = interaction.get('source_user_id', '')
            if source_id:
                user_interaction_count[source_id] = user_interaction_count.get(source_id, 0) + 1
        
        for user_id, count in user_interaction_count.items():
            if count > 1000:
                bot_user_ids.add(user_id)
        
        # 过滤非机器人用户
        non_bot_users = [user for user in users_data if user.get('user_id', '') not in bot_user_ids]
        
        # 过滤非机器人互动
        non_bot_interactions = [
            interaction for interaction in interactions_data 
            if interaction.get('source_user_id', '') not in bot_user_ids
        ]
        
        logger.info(f"机器人检测完成：检测到{len(bot_user_ids)}个机器人用户")
        logger.info(f"非机器人用户数：{len(non_bot_users)}个")
        logger.info(f"非机器人互动数：{len(non_bot_interactions)}条")
        
        return non_bot_users, non_bot_interactions
    
    def process_user_data(self, user_data):
        """处理用户数据
        
        Args:
            user_data: 原始用户数据
            
        Returns:
            list: 处理后的用户数据
        """
        processed_users = []
        
        for user in user_data:
            processed_user = {
                'user_id': user.get('user_id', ''),
                'anon_user_id': self.anonymize_user_id(user.get('user_id', '')),
                'username': user.get('username', ''),
                'gender': user.get('gender', '未知'),
                'location': user.get('location', ''),
                'description': self.clean_text(user.get('description', '')),
                'followers_count': user.get('followers_count', 0),
                'following_count': user.get('following_count', 0),
                'posts_count': user.get('posts_count', 0),
                'crawl_time': user.get('crawl_time', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
            }
            processed_users.append(processed_user)
        
        return processed_users
    
    def process_posts_data(self, posts_data):
        """处理微博帖子数据
        
        Args:
            posts_data: 原始帖子数据
            
        Returns:
            list: 处理后的帖子数据
        """
        processed_posts = []
        
        for post in posts_data:
            cleaned_content = self.clean_text(post.get('content', ''))
            tokenized_content = self.tokenize_text(cleaned_content)
            
            processed_post = {
                'post_id': post.get('post_id', ''),
                'user_id': post.get('user_id', ''),
                'anon_user_id': self.anonymize_user_id(post.get('user_id', '')),
                'content': cleaned_content,
                'tokenized_content': ' '.join(tokenized_content),  # 分词后的内容，空格分隔
                'reposts': post.get('reposts', 0),
                'comments': post.get('comments', 0),
                'likes': post.get('likes', 0),
                'post_time': post.get('post_time', ''),
                'source_url': post.get('source_url', ''),
                'crawl_time': post.get('crawl_time', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
            }
            processed_posts.append(processed_post)
        
        return processed_posts
    
    def process_comments_data(self, comments_data):
        """处理评论数据
        
        Args:
            comments_data: 原始评论数据
            
        Returns:
            tuple: (处理后的评论数据, 处理后的互动数据)
        """
        processed_comments = []
        processed_interactions = []
        
        for comment in comments_data:
            cleaned_content = self.clean_text(comment.get('content', ''))
            tokenized_content = self.tokenize_text(cleaned_content)
            
            processed_comment = {
                'comment_id': comment.get('comment_id', ''),
                'post_id': comment.get('post_id', ''),
                'user_id': comment.get('user_id', ''),
                'anon_user_id': self.anonymize_user_id(comment.get('user_id', '')),
                'content': cleaned_content,
                'tokenized_content': ' '.join(tokenized_content),
                'comment_time': comment.get('comment_time', ''),
                'likes': comment.get('likes', 0),
                'reply_to': comment.get('reply_to', ''),
                'anon_reply_to': self.anonymize_user_id(comment.get('reply_to', '')),
                'crawl_time': comment.get('crawl_time', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
            }
            processed_comments.append(processed_comment)
            
            # 生成互动数据
            source_user_id = comment.get('user_id', '')
            target_user_id = comment.get('reply_to', '')
            
            if source_user_id and target_user_id:
                interaction = {
                    'interaction_id': f"interaction_{comment.get('comment_id', '')}",
                    'source_user_id': source_user_id,
                    'target_user_id': target_user_id,
                    'anon_source_user_id': self.anonymize_user_id(source_user_id),
                    'anon_target_user_id': self.anonymize_user_id(target_user_id),
                    'interaction_type': 0,  # 0=回复
                    'interaction_time': comment.get('comment_time', ''),
                    'post_id': comment.get('post_id', ''),
                    'weight': 1.0,
                    'crawl_time': comment.get('crawl_time', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
                }
                processed_interactions.append(interaction)
        
        return processed_comments, processed_interactions
    
    def load_raw_data(self, filename):
        """加载原始数据文件
        
        Args:
            filename: 文件名
            
        Returns:
            list: 原始数据列表
        """
        filepath = os.path.join(self.raw_data_path, filename)
        
        try:
            if filename.endswith('.json'):
                with open(filepath, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            elif filename.endswith('.csv'):
                df = pd.read_csv(filepath, encoding='utf-8')
                data = df.to_dict('records')
            else:
                logger.error(f"不支持的数据格式：{filename}")
                return []
            
            logger.info(f"成功加载原始数据：{filepath}，共{len(data)}条记录")
            return data
            
        except Exception as e:
            logger.error(f"加载原始数据{filepath}失败: {str(e)}")
            return []
    
    def save_processed_data(self, data, filename, data_type='json'):
        """保存预处理后的数据
        
        Args:
            data: 预处理后的数据
            filename: 保存文件名
            data_type: 保存格式 (json/csv)
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filepath = os.path.join(self.processed_data_path, f"{filename}_{timestamp}.{data_type}")
        
        try:
            if data_type == 'json':
                with open(filepath, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
            elif data_type == 'csv':
                if data:
                    df = pd.DataFrame(data)
                    df.to_csv(filepath, index=False, encoding='utf-8-sig')
                else:
                    logger.warning("没有数据可保存")
                    return None
            
            logger.info(f"预处理后数据已保存到: {filepath}")
            return filepath
            
        except Exception as e:
            logger.error(f"保存预处理后数据失败: {str(e)}")
            return None
    
    def run(self, raw_files):
        """运行预处理主程序
        
        Args:
            raw_files: 原始数据文件列表
            
        Returns:
            dict: 预处理结果
        """
        logger.info("数据预处理模块开始运行")
        
        # 加载原始数据
        raw_users = []
        raw_posts = []
        raw_comments = []
        
        for file in raw_files:
            data = self.load_raw_data(file)
            if 'user' in file.lower():
                raw_users.extend(data)
            elif 'post' in file.lower():
                raw_posts.extend(data)
            elif 'comment' in file.lower():
                raw_comments.extend(data)
        
        # 数据预处理
        logger.info("开始处理用户数据")
        processed_users = self.process_user_data(raw_users)
        
        logger.info("开始处理帖子数据")
        processed_posts = self.process_posts_data(raw_posts)
        
        logger.info("开始处理评论数据")
        processed_comments, processed_interactions = self.process_comments_data(raw_comments)
        
        # 数据过滤
        logger.info("开始数据过滤")
        filtered_users, filtered_interactions = self.filter_users_by_interactions(
            processed_users, processed_interactions, min_interactions=3
        )
        
        # 机器人检测
        logger.info("开始机器人检测")
        non_bot_users, non_bot_interactions = self.detect_bots(
            filtered_users, filtered_interactions
        )
        
        # 保存预处理后的数据
        logger.info("开始保存预处理后的数据")
        
        # 保存用户数据（SQLite导入格式）
        self.save_processed_data(non_bot_users, "users", "csv")
        
        # 保存帖子数据
        self.save_processed_data(processed_posts, "posts", "csv")
        
        # 保存评论数据
        self.save_processed_data(processed_comments, "comments", "csv")
        
        # 保存互动数据
        self.save_processed_data(non_bot_interactions, "interactions", "csv")
        
        # 生成统计报告
        stats = {
            'raw_users_count': len(raw_users),
            'processed_users_count': len(processed_users),
            'filtered_users_count': len(filtered_users),
            'non_bot_users_count': len(non_bot_users),
            'raw_posts_count': len(raw_posts),
            'processed_posts_count': len(processed_posts),
            'raw_comments_count': len(raw_comments),
            'processed_comments_count': len(processed_comments),
            'raw_interactions_count': len(processed_interactions),
            'filtered_interactions_count': len(filtered_interactions),
            'non_bot_interactions_count': len(non_bot_interactions)
        }
        
        # 保存统计报告
        stats_file = os.path.join(self.processed_data_path, f"preprocessing_stats_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        with open(stats_file, 'w', encoding='utf-8') as f:
            json.dump(stats, f, ensure_ascii=False, indent=2)
        
        logger.info("数据预处理模块运行结束")
        logger.info(f"预处理统计：{json.dumps(stats, ensure_ascii=False)}")
        
        return {
            'users': non_bot_users,
            'posts': processed_posts,
            'comments': processed_comments,
            'interactions': non_bot_interactions,
            'stats': stats
        }

if __name__ == "__main__":
    # 测试预处理模块
    preprocessor = DataPreprocessor()
    
    # 假设存在原始数据文件
    raw_files = [
        "weibo_users_#微博回声室效应#_20240505_103000.json",
        "weibo_posts_#微博回声室效应#_20240505_103000.json",
        "weibo_comments_weibo_1234567890_20240505_103000.json"
    ]
    
    # 运行预处理
    results = preprocessor.run(raw_files)
    
    logger.info(f"预处理测试完成：处理了{results['stats']['non_bot_users_count']}个有效用户")