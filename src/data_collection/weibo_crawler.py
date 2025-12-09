#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
微博数据采集模块
功能：使用requests + BeautifulSoup4采集微博数据，支持用户基础信息、互动行为、文本内容的采集
作者：WebA项目组
时间：2024-05-05
"""

import requests
import json
import time
import random
import logging
import csv
from datetime import datetime
from bs4 import BeautifulSoup
from fake_useragent import UserAgent
import sys
import os

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# 导入配置
from config.config import LOG_FILE, RAW_DATA_DIR, WEIBO_CONFIG

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('weibo_crawler')

class WeiboCrawler:
    """微博爬虫类"""
    
    def __init__(self):
        """初始化爬虫"""
        self.ua = UserAgent()
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': self.ua.random,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.8,en-US;q=0.5,en;q=0.3',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        })
        
        # 数据保存路径
        self.raw_data_path = RAW_DATA_DIR
        
        # 采集参数
        self.delay = WEIBO_CONFIG['SLEEP_TIME']
        self.max_retries = WEIBO_CONFIG['MAX_RETRIES']
    
    def get_random_headers(self):
        """生成随机请求头"""
        return {
            'User-Agent': self.ua.random,
            'Referer': 'https://weibo.com/'
        }
    
    def crawl_topic(self, topic, max_pages=5):
        """采集指定话题下的微博数据
        
        Args:
            topic: 话题名称
            max_pages: 最大采集页数
            
        Returns:
            list: 采集到的微博数据列表
        """
        logger.info(f"开始采集话题: {topic}")
        all_posts = []
        
        for page in range(1, max_pages + 1):
            try:
                # 微博搜索话题URL (模拟，实际需要根据微博API调整)
                url = f"https://s.weibo.com/weibo?q={topic}&page={page}"
                
                # 发送请求
                headers = self.get_random_headers()
                response = self.session.get(url, headers=headers, timeout=10)
                response.raise_for_status()
                
                # 解析页面
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # 提取微博内容 (实际选择器需要根据微博页面结构调整)
                posts = soup.find_all('div', class_='card-wrap')
                
                if not posts:
                    logger.warning(f"第{page}页未找到微博内容")
                    break
                
                for post in posts:
                    try:
                        post_data = self.parse_post(post)
                        if post_data:
                            all_posts.append(post_data)
                            logger.info(f"成功采集微博: {post_data['post_id']}")
                    except Exception as e:
                        logger.error(f"解析微博失败: {str(e)}")
                        continue
                
                # 随机延迟，避免被封IP
                time.sleep(random.uniform(self.delay, self.delay + 2))
                
            except requests.exceptions.RequestException as e:
                logger.error(f"请求失败 (页面{page}): {str(e)}")
                # 重试机制
                retries = 0
                while retries < self.max_retries:
                    try:
                        logger.info(f"正在重试 (第{retries+1}次)...")
                        time.sleep(random.uniform(5, 10))
                        headers = self.get_random_headers()
                        response = self.session.get(url, headers=headers, timeout=10)
                        response.raise_for_status()
                        break
                    except Exception as retry_e:
                        retries += 1
                        if retries == self.max_retries:
                            logger.error(f"重试失败，跳过第{page}页")
                continue
            except Exception as e:
                logger.error(f"采集页面{page}失败: {str(e)}")
                continue
        
        logger.info(f"话题{topic}采集完成，共采集{len(all_posts)}条微博")
        return all_posts
    
    def parse_post(self, post_html):
        """解析单条微博内容
        
        Args:
            post_html: 微博HTML元素
            
        Returns:
            dict: 解析后的微博数据
        """
        try:
            # 提取用户信息
            user_info = post_html.find('div', class_='info')
            if not user_info:
                return None
            
            # 用户名和用户ID
            user_link = user_info.find('a', class_='name')
            if not user_link:
                return None
            
            username = user_link.text.strip()
            user_url = user_link.get('href')
            user_id = user_url.split('/')[-1] if user_url else ''
            
            # 提取微博内容
            content_div = post_html.find('div', class_='content')
            if not content_div:
                return None
            
            text_content = content_div.find('p', class_='txt').text.strip() if content_div.find('p', class_='txt') else ''
            
            # 提取发布时间
            time_info = post_html.find('p', class_='from')
            post_time = time_info.find('a').text.strip() if time_info and time_info.find('a') else ''
            
            # 提取互动信息
            action_div = post_html.find('div', class_='card-act')
            if not action_div:
                return None
            
            actions = action_div.find_all('li')
            
            # 解析互动数据
            reposts = 0
            comments = 0
            likes = 0
            
            if len(actions) >= 3:
                reposts = int(actions[1].text.strip()) if actions[1].text.strip().isdigit() else 0
                comments = int(actions[2].text.strip()) if actions[2].text.strip().isdigit() else 0
                likes = int(actions[3].text.strip()) if len(actions) > 3 and actions[3].text.strip().isdigit() else 0
            
            # 构建微博数据字典
            post_data = {
                'post_id': f"weibo_{int(time.time() * 1000)}_{random.randint(1000, 9999)}",
                'user_id': user_id,
                'username': username,
                'content': text_content,
                'post_time': post_time,
                'reposts': reposts,
                'comments': comments,
                'likes': likes,
                'crawl_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'source_url': post_html.find('a', class_='name').get('href', '') if post_html.find('a', class_='name') else ''
            }
            
            return post_data
            
        except Exception as e:
            logger.error(f"解析微博内容失败: {str(e)}")
            return None
    
    def crawl_user_info(self, user_id):
        """采集用户详细信息
        
        Args:
            user_id: 用户ID
            
        Returns:
            dict: 用户信息
        """
        try:
            # 用户主页URL (模拟)
            url = f"https://weibo.com/{user_id}"
            headers = self.get_random_headers()
            response = self.session.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 提取用户信息 (实际选择器需要根据微博页面结构调整)
            user_info = {
                'user_id': user_id,
                'username': '',
                'gender': '',
                'location': '',
                'description': '',
                'followers_count': 0,
                'following_count': 0,
                'posts_count': 0,
                'crawl_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            
            # 提取基本信息
            profile = soup.find('div', class_='pf-detail')
            if profile:
                # 用户名
                name = profile.find('h1')
                if name:
                    user_info['username'] = name.text.strip()
                
                # 其他信息
                info_items = profile.find_all('div', class_='info-item')
                for item in info_items:
                    if '性别' in item.text:
                        user_info['gender'] = '男' if '男' in item.text else '女' if '女' in item.text else '未知'
                    elif '地区' in item.text:
                        user_info['location'] = item.text.replace('地区', '').strip()
            
            # 提取统计信息
            stats = soup.find_all('div', class_='stat')
            if len(stats) >= 3:
                user_info['posts_count'] = int(stats[0].text.strip()) if stats[0].text.strip().isdigit() else 0
                user_info['following_count'] = int(stats[1].text.strip()) if stats[1].text.strip().isdigit() else 0
                user_info['followers_count'] = int(stats[2].text.strip()) if stats[2].text.strip().isdigit() else 0
            
            logger.info(f"成功采集用户信息: {user_id}")
            return user_info
            
        except Exception as e:
            logger.error(f"采集用户{user_id}信息失败: {str(e)}")
            return None
    
    def crawl_comments(self, post_id, max_comments=100):
        """采集指定微博的评论
        
        Args:
            post_id: 微博ID
            max_comments: 最大采集评论数
            
        Returns:
            list: 评论列表
        """
        logger.info(f"开始采集微博{post_id}的评论")
        all_comments = []
        
        # 模拟评论API URL (实际需要根据微博API调整)
        url = f"https://weibo.com/ajax/statuses/comments?id={post_id}&page=1"
        
        try:
            headers = self.get_random_headers()
            response = self.session.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            
            # 假设返回JSON数据 (实际需要根据微博API调整)
            comments_data = response.json()
            
            if 'data' in comments_data and 'comments' in comments_data['data']:
                comments = comments_data['data']['comments'][:max_comments]
                
                for comment in comments:
                    comment_info = {
                        'comment_id': comment.get('id', ''),
                        'post_id': post_id,
                        'user_id': comment.get('user', {}).get('id', ''),
                        'username': comment.get('user', {}).get('screen_name', ''),
                        'content': comment.get('text', ''),
                        'comment_time': comment.get('created_at', ''),
                        'likes': comment.get('like_counts', 0),
                        'reply_to': comment.get('reply_comment', {}).get('user', {}).get('id', ''),
                        'crawl_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    }
                    all_comments.append(comment_info)
            
            logger.info(f"微博{post_id}评论采集完成，共采集{len(all_comments)}条评论")
            
        except Exception as e:
            logger.error(f"采集微博{post_id}评论失败: {str(e)}")
        
        return all_comments
    
    def save_data(self, data, filename, data_type='json'):
        """保存采集到的数据
        
        Args:
            data: 要保存的数据
            filename: 保存文件名
            data_type: 保存格式 (json/csv)
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filepath = f"{self.raw_data_path}/{filename}_{timestamp}.{data_type}"
        
        try:
            if data_type == 'json':
                with open(filepath, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
            elif data_type == 'csv':
                if not data:
                    logger.warning("没有数据可保存")
                    return
                
                keys = data[0].keys()
                with open(filepath, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.DictWriter(f, fieldnames=keys)
                    writer.writeheader()
                    writer.writerows(data)
            
            logger.info(f"数据已保存到: {filepath}")
            return filepath
            
        except Exception as e:
            logger.error(f"保存数据失败: {str(e)}")
            return None
    
    def run(self, topics, max_pages=5, collect_comments=True):
        """运行爬虫主程序
        
        Args:
            topics: 要采集的话题列表
            max_pages: 每个话题的最大采集页数
            collect_comments: 是否采集评论
        """
        logger.info("微博爬虫开始运行")
        
        all_results = {
            'posts': [],
            'comments': [],
            'users': []
        }
        
        for topic in topics:
            # 采集话题下的微博
            posts = self.crawl_topic(topic, max_pages)
            all_results['posts'].extend(posts)
            
            # 保存微博数据
            self.save_data(posts, f"weibo_posts_{topic}")
            
            # 采集评论和用户信息
            if collect_comments and posts:
                for post in posts[:10]:  # 只采集前10条微博的评论
                    post_id = post['post_id']
                    
                    # 采集评论
                    comments = self.crawl_comments(post_id)
                    all_results['comments'].extend(comments)
                    
                    # 保存评论数据
                    self.save_data(comments, f"weibo_comments_{post_id}")
                    
                    # 采集用户信息
                    user_id = post['user_id']
                    if user_id:
                        user_info = self.crawl_user_info(user_id)
                        if user_info:
                            all_results['users'].append(user_info)
                    
                    # 延迟
                    time.sleep(random.uniform(self.delay, self.delay + 1))
            
        # 保存所有数据
        if all_results['users']:
            self.save_data(all_results['users'], "weibo_users")
        
        logger.info("微博爬虫运行结束")
        logger.info(f"总采集: {len(all_results['posts'])}条微博, {len(all_results['comments'])}条评论, {len(all_results['users'])}个用户")
        
        return all_results

if __name__ == "__main__":
    # 测试爬虫
    crawler = WeiboCrawler()
    
    # 采集示例话题
    topics = ["#微博回声室效应#"]
    results = crawler.run(topics, max_pages=2, collect_comments=True)
    
    logger.info(f"测试采集完成: {len(results['posts'])}条微博")