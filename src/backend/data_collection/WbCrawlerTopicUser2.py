import os
from bs4 import BeautifulSoup
import pandas as pd
import json
from urllib import parse
import requests
import time
import random
import hashlib
from datetime import datetime
import logging

# 添加项目根目录到导入路径
import sys
# 获取当前文件的绝对路径
current_file_path = os.path.abspath(__file__)
# 获取项目根目录路径（向上两级：当前目录 -> backend -> src -> 项目根目录）
project_root = os.path.abspath(os.path.join(os.path.dirname(current_file_path), '../../../'))
# 添加项目根目录到sys.path
sys.path.append(project_root)

# 导入数据库管理类
from src.backend.database import DatabaseManager
# 导入数据导入器
from src.backend.data_processing.data_importer import DataImporter

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('weibo_crawler.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def parse_cookie_string(cookie_str):
    """将cookie字符串转换为字典格式"""
    cookies_dict = {}
    items = cookie_str.split('; ')
    for item in items:
        if '=' in item:
            key, value = item.split('=', 1)
            cookies_dict[key.strip()] = value.strip()
    return cookies_dict

def anonymize_user_id(original_id):
    """将原始用户ID匿名化
    
    Args:
        original_id: 原始用户ID
        
    Returns:
        str: 匿名化后的用户ID
    """
    if not original_id:
        return ""
    return hashlib.md5(str(original_id).encode('utf-8')).hexdigest()[:32]

# 设置为自己的cookies
cookies_str = "SCF=ApEqVVXYKrF_7P-7erpoXaw5vUcJY0DvtGDsNoPSssC5AZp-Ip4pyoAWk2nQcdwUZv2m2yZh6ptNdxSWbVicpAo.; SINAGLOBAL=2391512617170.286.1762272152059; ULV=1763523298624:2:2:1:9169220023163.777.1763523298621:1762272152062; PC_TOKEN=67157041f0; SUB=_2A25EUxjhDeRhGeFN7lsS9yjLyD2IHXVnERQprDV8PUNbmtAbLRLRkW9NQBb75SDvVcsy0WSI5CT2fKmLznyeAUSC; SUBP=0033WrSXqPxfM725Ws9jqgMF55529P9D9WF4V3Cq-V4UkW6vOid4viSw5JpX5KzhUgL.FoM0SK.0S0qNe022dJLoIpRLxK-LB-qL1hBLxKqL1KnLBK-LxK-L1K5L1-iyqcXt; ALF=02_1769928115; XSRF-TOKEN=1kTwgkxEILfc9SAQHuHfkR-c; WBPSESS=AGdECpS3qV2SmuehtSN33y0KLUd_xK9BCX8M9Ki9PEEbDqvvEjXJ7WzuCm6fzskTIivG3uUNhAGVj5y0Iu2auOYXHCHn7neTPQEbozpl1Y4ekjWJ_HqmrJpIDkrpVNW5MZbQ_SR3Ppu4PJfy0mE0lw=="""

class WeiboCommentCrawler:
    """微博评论爬虫"""
    
    def __init__(self, cookie_str):
        self.cookie_str = cookie_str
        self.cookies = parse_cookie_string(cookie_str)
        self.session = requests.Session()
        self.session.headers.update({
            'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Encoding': 'gzip, deflate, br',
            'Accept-Language': 'zh-CN,zh;q=0.9',
            'Cookie': cookie_str
        })
    
    def fetch_comments(self, post_id, user_id, max_comments=200):
        """
        获取微博评论（一级和二级）
        返回：评论数据列表
        """
        url = "https://weibo.com/ajax/statuses/buildComments"
        all_comments_data = []
        
        max_id = 0
        page = 1
        comment_count = 0
        
        while comment_count < max_comments:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36",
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
                print(f"正在获取微博{post_id}的评论第{page}页...")
                response = self.session.get(url, headers=headers, params=params)
                response.raise_for_status()
                json_data = response.json()
                
                if not json_data or "data" not in json_data or not json_data["data"]:
                    print("没有更多评论")
                    break
                
                # 解析一级评论
                for comment in json_data["data"]:
                    if comment_count >= max_comments:
                        break
                    
                    # 解析一级评论
                    comment_data = self.parse_comment(comment, "1", user_id)
                    all_comments_data.append(comment_data)
                    comment_count += 1
                    
                    # 获取二级评论
                    if comment_count < max_comments:
                        second_comments = self.fetch_second_comments(
                            comment["id"], user_id, 
                            max_second_comments=5  # 每条一级评论最多获取5条二级评论
                        )
                        all_comments_data.extend(second_comments)
                        comment_count += len(second_comments)
                
                # 更新max_id
                max_id = json_data.get("max_id", 0)
                if max_id == 0:
                    break
                
                page += 1
                
                # 随机延迟，避免被封
                time.sleep(random.uniform(1, 3))
                
            except Exception as e:
                print(f"获取评论失败: {e}")
                break
        
        return all_comments_data
    
    def fetch_second_comments(self, comment_id, user_id, max_second_comments=20):
        """
        获取二级评论
        """
        url = "https://weibo.com/ajax/statuses/buildComments"
        second_comments_data = []
        
        cmax_id = 0
        count = 0
        
        while count < max_second_comments:
            headers = {
                'Cookie': self.cookie_str,
                "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/111.0.0.0 Safari/537.36",
                "Referer": "https://weibo.com/",
                'Accept': 'application/json, text/plain, */*',
                'Accept-Encoding': 'gzip, deflate, br',
                'Accept-Language': 'zh-CN,zh;q=0.9'
            }
            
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
                response = self.session.get(url, headers=headers, params=params)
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
                print(f"获取二级评论失败: {e}")
                break

        return second_comments_data

    def parse_comment(self, comment, level, post_user_id):
        """解析评论数据"""
        try:
            # 评论者信息
            user = comment["user"]
            user_id = user["id"]
            user_name = user["screen_name"]

            # 评论内容
            content = BeautifulSoup(comment["text"], "html.parser").text

            # 基础信息
            created_at = comment["created_at"]
            like_counts = comment["like_counts"]

            # 回复人信息（一级评论的回复人是博主）
            respondent = "博主" if level == "1" else ""

            # 如果是二级评论，需要获取回复人
            if level == "2" and "reply_comment" in comment:
                respondent = comment["reply_comment"]["user"]["screen_name"]

            return {
                '微博ID': '',
                '评论级别': level,
                '发布时间': created_at,
                '用户ID': user_id,
                '用户昵称': user_name,
                '点赞数': like_counts,
                '评论内容': content,
                '回复人': respondent,
                '爬取时间': time.strftime('%Y-%m-%d %H:%M:%S')
            }
        except Exception as e:
            print(f"解析评论失败: {e}")
            return None

    def parse_second_comment(self, comment, level):
        """解析二级评论"""
        try:
            user = comment["user"]
            user_id = user["id"]
            user_name = user["screen_name"]

            content = BeautifulSoup(comment["text"], "html.parser").text
            created_at = comment["created_at"]
            like_counts = comment["like_counts"]

            # 二级评论的回复人
            respondent = ""
            if "reply_comment" in comment:
                respondent = comment["reply_comment"]["user"]["screen_name"]

            return {
                '微博ID': '',
                '评论级别': level,
                '发布时间': created_at,
                '用户ID': user_id,
                '用户昵称': user_name,
                '点赞数': like_counts,
                '评论内容': content,
                '回复人': respondent,
                '爬取时间': time.strftime('%Y-%m-%d %H:%M:%S')
            }
        except Exception as e:
            print(f"解析二级评论失败: {e}")
            return None

def crawl_weibo_with_comments(topic, search_type, pages, max_comments_per_post, task_id, db_manager):
    """
    爬取微博及其评论的主函数
    支持任务状态更新
    """
    try:
        logger.info(f"开始执行爬虫任务: {task_id}, 话题: {topic}")

        # 调用现有的爬取函数
        weibo_df, comments_df = get_weibo_with_comments(
            q=topic,
            the_type=search_type,
            p=pages,
            max_comments_per_post=max_comments_per_post
        )

        # 保存数据到数据库
        if not weibo_df.empty or not comments_df.empty:
            # 导入微博数据到数据库
            importer = DataImporter()
            weibo_result = importer.import_weibo_data(weibo_df, topic_id=topic.replace('#', ''))

            # 导入评论用户数据到数据库
            if not comments_df.empty:
                user_result = importer.import_user_data(comments_df, topic_id=topic.replace('#', ''))

            logger.info(f"数据导入完成: 微博{len(weibo_df)}条, 评论{len(comments_df)}条")

        logger.info(f"爬虫任务{task_id}完成")

    except Exception as e:
        logger.error(f"爬虫任务{task_id}失败: {str(e)}")
        raise

def get_the_list_response(q='话题', the_type='实时', p='页码', timescope="2024-03-01-0:2024-03-27-16"):
    """
    获取微博列表响应
    """
    # 在函数内部解析cookies
    cookies = parse_cookie_string(cookies_str)
    
    type_params_url = {
        '综合': [{"q": q, "Refer": "weibo_weibo", "page": p, }, 'https://s.weibo.com/weibo'],
        '实时': [{"q": q, "rd": "realtime", "tw": "realtime", "Refer": "realtime_realtime", "page": p, },
                 'https://s.weibo.com/realtime'],
        '热门': [{"q": q, "xsort": "hot", "suball": "1", "tw": "hotweibo", "Refer": "realtime_hot", "page": p},
                 'https://s.weibo.com/hot'],
        '高级': [{"q": q, "xsort": "hot", "suball": "1", "timescope": f"custom:{timescope}", "Refer": "g", "page": p},
                 'https://s.weibo.com/weibo']
    }

    params, url = type_params_url[the_type]

    headers = {
        'authority': 's.weibo.com',
        'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
        'accept-language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
        'referer': url + "?" + parse.urlencode(params).replace(f'&page={params["page"]}',
                                                               f'&page={int(params["page"]) - 1}'),
        'sec-ch-ua': '"Chromium";v="116", "Not)A;Brand";v="24", "Microsoft Edge";v="116"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-platform': '"Windows"',
        'sec-fetch-dest': 'document',
        'sec-fetch-mode': 'navigate',
        'sec-fetch-site': 'same-origin',
        'sec-fetch-user': '?1',
        'upgrade-insecure-requests': '1',
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Safari/537.36 Edg/116.0.1938.69',
    }
    
    response = requests.get(url, params=params, cookies=cookies, headers=headers)
    return response

def parse_the_list(text):
    """解析微博列表页面"""
    soup = BeautifulSoup(text, 'html.parser')
    divs = soup.select('div[action-type="feed_list_item"]')
    lst = []
    
    for div in divs:
        try:
            mid = div.get('mid')
            
            # 用户信息
            uid = div.select('div.card-feed > div.avator > a')
            if uid:
                uid = uid[0].get('href').replace('.com/', '?').split('?')[1]
            else:
                uid = None
            
            # 用户名
            username_elem = div.select('div.card-feed > div.content > div.info > div:nth-child(2) > a')
            username = username_elem[0].text.strip() if username_elem else ""
            
            # 发布时间
            time_elem = div.select('div.card-feed > div.content > div.from > a:first-of-type')
            post_time = time_elem[0].string.strip() if time_elem else ""
            
            # 微博内容
            p = div.select('div.card-feed > div.content > p:last-of-type')
            if p:
                p = p[0].strings
                content = '\n'.join([para.replace('\u200b', '').strip() for para in list(p)]).replace('收起\nd', '').strip()
            else:
                content = ""
            
            # 互动数据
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
            print(f"解析微博失败: {e}")
            continue
    
    return pd.DataFrame(lst)

def get_weibo_with_comments(q, the_type, p, max_comments_per_post=20, db_manager=None):
    """
    获取微博及其评论
    """
    all_weibo_data = []
    all_comments_data = []
    
    # 初始化评论爬虫
    comment_crawler = WeiboCommentCrawler(cookies_str)
    
    for i in range(1, p + 1):
        try:
            logger.info(f"\n{'='*50}")
            logger.info(f"正在处理第{i}页...")
            logger.info(f"{'='*50}")
            
            # 获取微博列表
            response = get_the_list_response(q=q, the_type=the_type, p=i)
            
            if response.status_code != 200:
                logger.error(f"第{i}页请求失败，状态码: {response.status_code}")
                continue
            
            # 解析微博列表
            weibo_df = parse_the_list(response.text)
            
            if weibo_df.empty:
                logger.info(f"第{i}页没有找到微博数据")
                continue
            
            logger.info(f"第{i}页解析成功！共{len(weibo_df)}条微博")
            
            # 将微博数据添加到总列表
            all_weibo_data.append(weibo_df)
            
            # 对每条微博爬取评论
            for idx, row in weibo_df.iterrows():
                try:
                    mid = row['微博ID']
                    uid = row['用户ID']
                    
                    if pd.isna(mid) or pd.isna(uid):
                        logger.warning(f"跳过无效微博: MID={mid}, UID={uid}")
                        continue
                    
                    logger.info(f"\n正在处理微博{idx+1}/{len(weibo_df)}: ID={mid}")
                    logger.info(f"微博内容预览: {row['微博内容'][:50]}...")
                    
                    # 爬取该微博的评论
                    comments = comment_crawler.fetch_comments(mid, uid, max_comments_per_post)
                    
                    # 为每条评论添加微博ID
                    for comment in comments:
                        if comment:  # 确保不是None
                            comment['微博ID'] = mid
                            all_comments_data.append(comment)
                    
                    logger.info(f"微博{mid}评论爬取完成，共{len(comments)}条评论")
                    
                    # 随机延迟，避免被封
                    delay_time = random.uniform(3, 8)
                    logger.info(f"等待{delay_time:.1f}秒后继续...")
                    time.sleep(delay_time)
                    
                except Exception as e:
                    logger.error(f"处理微博{mid}时出错: {e}")
                    continue
            
            # 页间延迟
            if i < p:
                page_delay = random.uniform(5, 10)
                logger.info(f"\n第{i}页处理完成，等待{page_delay:.1f}秒后处理下一页...")
                time.sleep(page_delay)
                
        except Exception as e:
            logger.error(f"处理第{i}页时出错: {e}")
            continue
    
    # 合并所有微博数据
    final_weibo_df = pd.concat(all_weibo_data, ignore_index=True) if all_weibo_data else pd.DataFrame()
    
    # 合并所有评论数据
    final_comments_df = pd.DataFrame(all_comments_data) if all_comments_data else pd.DataFrame()
    
    return final_weibo_df, final_comments_df

def save_to_csv(df, filename, folder="output"):
    """保存数据到CSV文件"""
    try:
        # 创建输出文件夹
        if not os.path.exists(folder):
            os.makedirs(folder)
        
        # 生成文件名
        safe_filename = filename.replace('#', '').replace('/', '_')
        filepath = os.path.join(folder, safe_filename)
        
        df.to_csv(filepath, index=False, encoding='utf_8_sig')
        print(f"数据已保存到: {filepath} (共{len(df)}条记录)")
        return True
    except Exception as e:
        print(f"保存数据失败: {e}")
        return False

if __name__ == '__main__':
    # 配置参数
    topic = '#中美卫星#'
    search_type = '热门'
    pages = 1  # 采集页数
    max_comments_per_weibo = 10  # 每条微博最多采集10条评论
    
    logger.info(f"{'='*60}")
    logger.info(f"微博话题爬虫开始运行")
    logger.info(f"{'='*60}")
    logger.info(f"话题: {topic}")
    logger.info(f"搜索类型: {search_type}")
    logger.info(f"采集页数: {pages}")
    logger.info(f"每条微博评论数: {max_comments_per_weibo}")
    logger.info(f"{'='*60}\n")
    
    # 初始化数据库管理器
    logger.info("正在初始化数据库...")
    db_manager = DatabaseManager()
    
    # 连接数据库
    if db_manager.connect():
        logger.info("数据库连接成功！")
        
        # 创建表
        db_manager.create_tables()
        
        # 开始爬取
        start_time = time.time()
        
        weibo_df, comments_df = get_weibo_with_comments(
            q=topic,
            the_type=search_type,
            p=pages,
            max_comments_per_post=max_comments_per_weibo
        )
        
        end_time = time.time()
        total_time = end_time - start_time
        
        logger.info(f"\n{'='*60}")
        logger.info(f"爬取完成!")
        logger.info(f"总用时: {total_time:.1f}秒")
        logger.info(f"共采集微博: {len(weibo_df)}条")
        logger.info(f"共采集评论: {len(comments_df)}条")
        logger.info(f"{'='*60}\n")

        # 保存数据到数据库
        try:
            logger.info("正在导入数据到数据库...")
            importer = DataImporter()

            # 导入微博数据到数据库
            if not weibo_df.empty:
                weibo_result = importer.import_weibo_data(weibo_df, topic_id=topic.replace('#', ''))
                logger.info(f"微博数据导入结果: {weibo_result}")

            # 导入评论用户数据到数据库
            if not comments_df.empty:
                user_result = importer.import_user_data(comments_df, topic_id=topic.replace('#', ''))
                logger.info(f"评论用户数据导入结果: {user_result}")

            logger.info("数据库导入完成!")

        except Exception as e:
            logger.error(f"数据库导入失败: {str(e)}")

        # 保存数据到CSV
        if not weibo_df.empty:
            # 保存微博数据
            weibo_filename = f"{topic}_微博数据.csv"
            save_to_csv(weibo_df, weibo_filename, "weibo_data")
            
            # 显示微博数据预览
            logger.info("\n微博数据预览:")
            logger.info(weibo_df.head().to_string())
            logger.info(f"\n微博数据列名: {list(weibo_df.columns)}")
        
        if not comments_df.empty:
            # 保存评论数据
            comments_filename = f"{topic}_评论数据.csv"
            save_to_csv(comments_df, comments_filename, "weibo_data")
            
            # 显示评论数据预览
            logger.info("\n评论数据预览:")
            logger.info(comments_df.head().to_string())
            logger.info(f"\n评论数据列名: {list(comments_df.columns)}")
        
        logger.info(f"\n所有数据已保存到 weibo_data 文件夹中!")
        
        # 关闭数据库连接
        db_manager.close()
    else:
        logger.error("数据库连接失败，仅保存到CSV文件")
        
        # 开始爬取
        start_time = time.time()
        
        weibo_df, comments_df = get_weibo_with_comments(
            q=topic,
            the_type=search_type,
            p=pages,
            max_comments_per_post=max_comments_per_weibo
        )
        
        end_time = time.time()
        total_time = end_time - start_time
        
        logger.info(f"\n{'='*60}")
        logger.info(f"爬取完成!")
        logger.info(f"总用时: {total_time:.1f}秒")
        logger.info(f"共采集微博: {len(weibo_df)}条")
        logger.info(f"共采集评论: {len(comments_df)}条")
        logger.info(f"{'='*60}\n")
        
        # 保存数据到CSV
        if not weibo_df.empty:
            weibo_filename = f"{topic}_微博数据.csv"
            save_to_csv(weibo_df, weibo_filename, "weibo_data")
        
        if not comments_df.empty:
            comments_filename = f"{topic}_评论数据.csv"
            save_to_csv(comments_df, comments_filename, "weibo_data")
        
        logger.info(f"\n所有数据已保存到 weibo_data 文件夹中!")
