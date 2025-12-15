#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
微博数据采集系统 - 后端API
整合requests + BeautifulSoup4的爬虫功能与Flask API接口
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import json
import time
import random
import logging
from datetime import datetime
from bs4 import BeautifulSoup
import pandas as pd
import requests
from urllib import parse
import sqlite3
from threading import Thread

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('weibo_crawler.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('weibo_api')

# Flask应用
app = Flask(__name__)
CORS(app)

# 全局配置
OUTPUT_FOLDER = "weibo_data"
DB_PATH = "weibo_data.db"

# 设置为自己的cookies
cookies_str = "SCF=AodJ5pqEwwqmzEiI6SKzTAs3O5gb-Do3NfhV5uS463R3M8W0YH3PQEHYWpHOzPTDhvPWPUKHXe2P4VJeyWQ2_R4.; SINAGLOBAL=881401193256.0217.1761878360923; ULV=1761878360928:1:1:1:881401193256.0217.1761878360923:; SUBP=0033WrSXqPxfM725Ws9jqgMF55529P9D9W5McRWeh2_rRRSVnCC8-_Es5JpX5KMhUgL.Foq7Shq0eon4S0e2dJLoIp7LxKML1KBLBKnLxKqL1hnLBoMcehBce0zR1KM0; ALF=1767968303; SUB=_2A25EPfF_DeRhGeBO71QS8ibFzD-IHXVnMwy3rDV8PUJbkNAbLVbFkW1NResEpluD7jPyUCZqCtgsWi1PGLqA4bt3; XSRF-TOKEN=xykL3TY4OGowowuOtm4Q1R0N; WBPSESS=OkvUcdmb2x44mXwnCOwS4P4iuvQl4k6oj-__Z37UwBpUPqeMSafHEunWH-filYOCzasXm3jQ710IIbGon6gIXjoLxo4qTjRuSIeMR4uLiDIR1Cj9xMlNU2dMxeSJukHfwtSkqDkUcS3frhyylNZY6g=="

# 创建输出文件夹
if not os.path.exists(OUTPUT_FOLDER):
    os.makedirs(OUTPUT_FOLDER)

# ==================== 数据库模块 ====================
class DatabaseManager:
    """数据库管理类"""
    
    def __init__(self, db_path=DB_PATH):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """初始化数据库表"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 创建微博表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS weibo_posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                weibo_id TEXT UNIQUE,
                user_id TEXT,
                username TEXT,
                content TEXT,
                post_time TEXT,
                reposts INTEGER DEFAULT 0,
                comments INTEGER DEFAULT 0,
                likes INTEGER DEFAULT 0,
                topic TEXT,
                crawl_time TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 创建评论表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS weibo_comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                comment_id TEXT,
                weibo_id TEXT,
                user_id TEXT,
                username TEXT,
                content TEXT,
                comment_level TEXT,
                comment_time TEXT,
                likes INTEGER DEFAULT 0,
                reply_to TEXT,
                crawl_time TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (weibo_id) REFERENCES weibo_posts(weibo_id)
            )
        ''')
        
        # 创建任务表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS crawl_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT UNIQUE,
                topic TEXT,
                search_type TEXT,
                pages INTEGER,
                max_comments INTEGER,
                status TEXT,
                total_weibos INTEGER DEFAULT 0,
                total_comments INTEGER DEFAULT 0,
                start_time TEXT,
                end_time TEXT,
                error_message TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
        logger.info("数据库初始化完成")
    
    def save_weibo(self, weibo_data, topic):
        """保存微博数据"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT OR REPLACE INTO weibo_posts 
                (weibo_id, user_id, username, content, post_time, reposts, comments, likes, topic, crawl_time)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                weibo_data['微博ID'],
                weibo_data['用户ID'],
                weibo_data['用户名'],
                weibo_data['微博内容'],
                weibo_data['发布时间'],
                weibo_data['转发数'],
                weibo_data['评论数'],
                weibo_data['点赞数'],
                topic,
                weibo_data['爬取时间']
            ))
            conn.commit()
        except Exception as e:
            logger.error(f"保存微博失败: {e}")
        finally:
            conn.close()
    
    def save_comment(self, comment_data):
        """保存评论数据"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO weibo_comments 
                (weibo_id, user_id, username, content, comment_level, comment_time, likes, reply_to, crawl_time)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                comment_data['微博ID'],
                comment_data['用户ID'],
                comment_data['用户昵称'],
                comment_data['评论内容'],
                comment_data['评论级别'],
                comment_data['发布时间'],
                comment_data['点赞数'],
                comment_data['回复人'],
                comment_data['爬取时间']
            ))
            conn.commit()
        except Exception as e:
            logger.error(f"保存评论失败: {e}")
        finally:
            conn.close()
    
    def create_task(self, task_id, topic, search_type, pages, max_comments):
        """创建爬取任务"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO crawl_tasks (task_id, topic, search_type, pages, max_comments, status, start_time)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (task_id, topic, search_type, pages, max_comments, 'running', datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        
        conn.commit()
        conn.close()
    
    def update_task(self, task_id, status, total_weibos=0, total_comments=0, error_message=None):
        """更新任务状态"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE crawl_tasks 
            SET status=?, total_weibos=?, total_comments=?, end_time=?, error_message=?
            WHERE task_id=?
        ''', (status, total_weibos, total_comments, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), error_message, task_id))
        
        conn.commit()
        conn.close()
    
    def get_task_status(self, task_id):
        """获取任务状态"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM crawl_tasks WHERE task_id=?', (task_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return {
                'task_id': row[1],
                'topic': row[2],
                'search_type': row[3],
                'pages': row[4],
                'max_comments': row[5],
                'status': row[6],
                'total_weibos': row[7],
                'total_comments': row[8],
                'start_time': row[9],
                'end_time': row[10],
                'error_message': row[11]
            }
        return None

# ==================== 爬虫模块 ====================
def parse_cookie_string(cookie_str):
    """将cookie字符串转换为字典格式"""
    cookies_dict = {}
    items = cookie_str.split('; ')
    for item in items:
        if '=' in item:
            key, value = item.split('=', 1)
            cookies_dict[key.strip()] = value.strip()
    return cookies_dict

class WeiboCommentCrawler:
    """微博评论爬虫"""
    
    def __init__(self, cookie_str):
        self.cookie_str = cookie_str
        self.cookies = parse_cookie_string(cookie_str)
        self.session = requests.Session()
        self.session.headers.update({
            'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Cookie': cookie_str
        })
    
    def fetch_comments(self, post_id, user_id, max_comments=200):
        """获取微博评论"""
        url = "https://weibo.com/ajax/statuses/buildComments"
        all_comments_data = []
        
        max_id = 0
        page = 1
        comment_count = 0
        
        while comment_count < max_comments:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Cookie": self.cookie_str,
                "Referer": f"https://weibo.com/{user_id}/{post_id}",
            }
            
            params = {
                "flow": 0,
                "is_reload": 1,
                "id": post_id,
                "is_show_bulletin": 2,
                "is_mix": 0,
                "max_id": max_id,
                "count": 20,
                "uid": user_id,
                "fetch_level": 0,
                "locale": "zh-CN"
            }
            
            try:
                response = self.session.get(url, headers=headers, params=params)
                response.raise_for_status()
                json_data = response.json()
                
                if not json_data or "data" not in json_data or not json_data["data"]:
                    break
                
                for comment in json_data["data"]:
                    if comment_count >= max_comments:
                        break
                    
                    comment_data = self.parse_comment(comment, "1", user_id)
                    all_comments_data.append(comment_data)
                    comment_count += 1
                    
                    if comment_count < max_comments:
                        second_comments = self.fetch_second_comments(comment["id"], user_id, 5)
                        all_comments_data.extend(second_comments)
                        comment_count += len(second_comments)
                
                max_id = json_data.get("max_id", 0)
                if max_id == 0:
                    break
                
                page += 1
                time.sleep(random.uniform(1, 3))
                
            except Exception as e:
                logger.error(f"获取评论失败: {e}")
                break
        
        return all_comments_data
    
    def fetch_second_comments(self, comment_id, user_id, max_second_comments=20):
        """获取二级评论"""
        url = "https://weibo.com/ajax/statuses/buildComments"
        second_comments_data = []
        
        cmax_id = 0
        count = 0
        
        while count < max_second_comments:
            params = {
                "flow": 0,
                "is_reload": 1,
                "id": comment_id,
                "is_show_bulletin": 2,
                "is_mix": 1,
                "max_id": cmax_id,
                "count": 20,
                "uid": user_id,
                "fetch_level": 1,
                "locale": "zh-CN"
            }
            
            try:
                response = self.session.get(url, params=params)
                response.raise_for_status()
                json_data = response.json()
                
                if not json_data or "data" not in json_data or not json_data["data"]:
                    break
                
                for comment in json_data["data"]:
                    if count >= max_second_comments:
                        break
                    
                    comment_data = self.parse_second_comment(comment, "2")
                    second_comments_data.append(comment_data)
                    count += 1
                
                cmax_id = json_data.get("max_id", 0)
                if cmax_id == 0:
                    break
                
                time.sleep(random.uniform(0.5, 1.5))
                
            except Exception as e:
                logger.error(f"获取二级评论失败: {e}")
                break
        
        return second_comments_data
    
    def parse_comment(self, comment, level, post_user_id):
        """解析评论数据"""
        try:
            user = comment["user"]
            content = BeautifulSoup(comment["text"], "html.parser").text
            respondent = "博主" if level == "1" else ""
            
            if level == "2" and "reply_comment" in comment:
                respondent = comment["reply_comment"]["user"]["screen_name"]
            
            return {
                '微博ID': '',
                '评论级别': level,
                '发布时间': comment["created_at"],
                '用户ID': user["id"],
                '用户昵称': user["screen_name"],
                '点赞数': comment["like_counts"],
                '评论内容': content,
                '回复人': respondent,
                '爬取时间': time.strftime('%Y-%m-%d %H:%M:%S')
            }
        except Exception as e:
            logger.error(f"解析评论失败: {e}")
            return None
    
    def parse_second_comment(self, comment, level):
        """解析二级评论"""
        try:
            user = comment["user"]
            content = BeautifulSoup(comment["text"], "html.parser").text
            
            respondent = ""
            if "reply_comment" in comment:
                respondent = comment["reply_comment"]["user"]["screen_name"]
            
            return {
                '微博ID': '',
                '评论级别': level,
                '发布时间': comment["created_at"],
                '用户ID': user["id"],
                '用户昵称': user["screen_name"],
                '点赞数': comment["like_counts"],
                '评论内容': content,
                '回复人': respondent,
                '爬取时间': time.strftime('%Y-%m-%d %H:%M:%S')
            }
        except Exception as e:
            return None

def get_weibo_list(q, the_type, p):
    """获取微博列表"""
    cookies = parse_cookie_string(cookies_str)
    
    type_params_url = {
        '综合': [{"q": q, "Refer": "weibo_weibo", "page": p}, 'https://s.weibo.com/weibo'],
        '实时': [{"q": q, "rd": "realtime", "tw": "realtime", "Refer": "realtime_realtime", "page": p}, 'https://s.weibo.com/realtime'],
        '热门': [{"q": q, "xsort": "hot", "suball": "1", "tw": "hotweibo", "Refer": "realtime_hot", "page": p}, 'https://s.weibo.com/hot']
    }
    
    params, url = type_params_url[the_type]
    
    headers = {
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'referer': url
    }
    
    response = requests.get(url, params=params, cookies=cookies, headers=headers)
    return response

def parse_weibo_list(text):
    """解析微博列表"""
    soup = BeautifulSoup(text, 'html.parser')
    divs = soup.select('div[action-type="feed_list_item"]')
    lst = []
    
    for div in divs:
        try:
            mid = div.get('mid')
            uid_elem = div.select('div.card-feed > div.avator > a')
            uid = uid_elem[0].get('href').replace('.com/', '?').split('?')[1] if uid_elem else None
            
            username_elem = div.select('div.card-feed > div.content > div.info > div:nth-child(2) > a')
            username = username_elem[0].text.strip() if username_elem else ""
            
            time_elem = div.select('div.card-feed > div.content > div.from > a:first-of-type')
            post_time = time_elem[0].string.strip() if time_elem else ""
            
            p = div.select('div.card-feed > div.content > p:last-of-type')
            content = ""
            if p:
                content = '\n'.join([para.replace('\u200b', '').strip() for para in p[0].strings]).replace('收起\nd', '').strip()
            
            star_elem = div.select('div.card-act > ul > li:nth-child(3) > a > button > span.woo-like-count')
            star = list(star_elem[0].strings)[0] if star_elem else 0
            
            comments_elem = div.select('div.card-act > ul > li:nth-child(2) > a')
            comments = list(comments_elem[0].strings)[0] if comments_elem else 0
            
            retweets_elem = div.select('div.card-act > ul > li:nth-child(1) > a')
            retweets = list(retweets_elem[0].strings)[1] if retweets_elem else 0
            
            lst.append({
                '微博ID': mid,
                '用户ID': uid,
                '用户名': username,
                '微博内容': content,
                '发布时间': post_time,
                '转发数': retweets,
                '评论数': comments,
                '点赞数': star,
                '爬取时间': time.strftime('%Y-%m-%d %H:%M:%S')
            })
        except Exception as e:
            logger.error(f"解析微博失败: {e}")
            continue
    
    return pd.DataFrame(lst)

def crawl_weibo_with_comments(topic, search_type, pages, max_comments_per_post, task_id, db_manager):
    """爬取微博和评论（后台任务）"""
    try:
        logger.info(f"任务{task_id}开始: 话题={topic}, 页数={pages}")
        
        all_weibo_data = []
        all_comments_data = []
        comment_crawler = WeiboCommentCrawler(cookies_str)
        
        for i in range(1, pages + 1):
            try:
                logger.info(f"任务{task_id}: 处理第{i}页")
                response = get_weibo_list(q=topic, the_type=search_type, p=i)
                
                if response.status_code != 200:
                    logger.warning(f"第{i}页请求失败")
                    continue
                
                weibo_df = parse_weibo_list(response.text)
                
                if weibo_df.empty:
                    logger.warning(f"第{i}页无数据")
                    continue
                
                for idx, row in weibo_df.iterrows():
                    try:
                        mid = row['微博ID']
                        uid = row['用户ID']
                        
                        if pd.isna(mid) or pd.isna(uid):
                            continue
                        
                        # 保存微博到数据库
                        db_manager.save_weibo(row, topic)
                        all_weibo_data.append(row)
                        
                        # 爬取评论
                        comments = comment_crawler.fetch_comments(mid, uid, max_comments_per_post)
                        
                        for comment in comments:
                            if comment:
                                comment['微博ID'] = mid
                                db_manager.save_comment(comment)
                                all_comments_data.append(comment)
                        
                        time.sleep(random.uniform(3, 8))
                        
                    except Exception as e:
                        logger.error(f"处理微博{mid}失败: {e}")
                        continue
                
                if i < pages:
                    time.sleep(random.uniform(5, 10))
                    
            except Exception as e:
                logger.error(f"处理第{i}页失败: {e}")
                continue
        
        # 保存CSV文件
        if all_weibo_data:
            weibo_df = pd.DataFrame(all_weibo_data)
            weibo_file = f"{OUTPUT_FOLDER}/{topic}_微博数据_{task_id}.csv"
            weibo_df.to_csv(weibo_file, index=False, encoding='utf_8_sig')
        
        if all_comments_data:
            comments_df = pd.DataFrame(all_comments_data)
            comments_file = f"{OUTPUT_FOLDER}/{topic}_评论数据_{task_id}.csv"
            comments_df.to_csv(comments_file, index=False, encoding='utf_8_sig')
        
        # 更新任务状态
        db_manager.update_task(task_id, 'completed', len(all_weibo_data), len(all_comments_data))
        logger.info(f"任务{task_id}完成: {len(all_weibo_data)}条微博, {len(all_comments_data)}条评论")
        
    except Exception as e:
        logger.error(f"任务{task_id}失败: {e}")
        db_manager.update_task(task_id, 'failed', 0, 0, str(e))

# ==================== API接口 ====================
db_manager = DatabaseManager()

@app.route('/api/start_crawl', methods=['POST'])
def start_crawl():
    """启动爬取任务"""
    try:
        data = request.json
        topic = data.get('topic', '')
        search_type = data.get('search_type', '热门')
        pages = int(data.get('pages', 1))
        max_comments = int(data.get('max_comments', 20))
        
        if not topic:
            return jsonify({'success': False, 'message': '请输入话题'})
        
        # 生成任务ID
        task_id = f"task_{int(time.time())}_{random.randint(1000, 9999)}"
        
        # 创建任务记录
        db_manager.create_task(task_id, topic, search_type, pages, max_comments)
        
        # 启动后台爬取线程
        thread = Thread(target=crawl_weibo_with_comments, 
                       args=(topic, search_type, pages, max_comments, task_id, db_manager))
        thread.daemon = True
        thread.start()
        
        return jsonify({
            'success': True,
            'message': '爬取任务已启动',
            'task_id': task_id
        })
        
    except Exception as e:
        logger.error(f"启动任务失败: {e}")
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/task_status/<task_id>', methods=['GET'])
def task_status(task_id):
    """查询任务状态"""
    try:
        status = db_manager.get_task_status(task_id)
        if status:
            return jsonify({'success': True, 'data': status})
        else:
            return jsonify({'success': False, 'message': '任务不存在'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/tasks', methods=['GET'])
def list_tasks():
    """获取所有任务列表"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM crawl_tasks ORDER BY created_at DESC LIMIT 50')
        rows = cursor.fetchall()
        conn.close()
        
        tasks = []
        for row in rows:
            tasks.append({
                'task_id': row[1],
                'topic': row[2],
                'search_type': row[3],
                'pages': row[4],
                'status': row[6],
                'total_weibos': row[7],
                'total_comments': row[8],
                'start_time': row[9],
                'end_time': row[10]
            })
        
        return jsonify({'success': True, 'data': tasks})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/health', methods=['GET'])
def health():
    """健康检查"""
    return jsonify({'status': 'ok', 'timestamp': datetime.now().isoformat()})

if __name__ == '__main__':
    logger.info("微博爬虫API服务启动")
    app.run(host='0.0.0.0', port=5000, debug=True)