import os
from bs4 import BeautifulSoup
import pandas as pd
import json
from urllib import parse
import requests
import time
import random

def parse_cookie_string(cookie_str):
    """将cookie字符串转换为字典格式"""
    cookies_dict = {}
    items = cookie_str.split('; ')
    for item in items:
        if '=' in item:
            key, value = item.split('=', 1)
            cookies_dict[key.strip()] = value.strip()
    return cookies_dict

# 设置为自己的cookies
cookies_str = "SCF=ApEqVVXYKrF_7P-7erpoXaw5vUcJY0DvtGDsNoPSssC5AZp-Ip4pyoAWk2nQcdwUZv2m2yZh6ptNdxSWbVicpAo.; SINAGLOBAL=2391512617170.286.1762272152059; ULV=1763523298624:2:2:1:9169220023163.777.1763523298621:1762272152062; PC_TOKEN=67157041f0; SUB=_2A25EUxjhDeRhGeFN7lsS9yjLyD2IHXVnERQprDV8PUNbmtAbLRLRkW9NQBb75SDvVcsy0WSI5CT2fKmLznyeAUSC; SUBP=0033WrSXqPxfM725Ws9jqgMF55529P9D9WF4V3Cq-V4UkW6vOid4viSw5JpX5KzhUgL.FoM0SK.0S0qNe022dJLoIpRLxK-LB-qL1hBLxKqL1KnLBK-LxK-L1K5L1-iyqcXt; ALF=02_1769928115; XSRF-TOKEN=1kTwgkxEILfc9SAQHuHfkR-c; WBPSESS=AGdECpS3qV2SmuehtSN33y0KLUd_xK9BCX8M9Ki9PEEbDqvvEjXJ7WzuCm6fzskTIivG3uUNhAGVj5y0Iu2auOYXHCHn7neTPQEbozpl1Y4ekjWJ_HqmrJpIDkrpVNW5MZbQ_SR3Ppu4PJfy0mE0lw=="


class WeiboUserInfoCrawler:
    """微博用户信息爬虫"""
    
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
        self.collected_users = set()  # 用于去重
    
    def get_user_info(self, user_id):
        """
        获取用户详细信息
        返回：用户ID, 用户昵称, 关注数, 粉丝数, 认证信息, ip地址, 个人简介，转评赞数据
        """
        url = 'https://weibo.com/ajax/profile/info'
        
        headers = {
            'Cookie': self.cookie_str,
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
            'Accept': 'application/json, text/plain, */*',
            'Accept-Encoding': 'gzip, deflate, br',
            'Accept-Language': 'zh-CN,zh;q=0.9',
            "Referer": f"https://weibo.com/u/{user_id}",
        }
        
        params = {'uid': user_id}
        
        try:
            response = self.session.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()
            
            user = data["data"]["user"]
            
            # 获取转评赞数据（如果存在）
            status_counter = user.get('status_total_counter', {})
            
            user_info = {
                '用户ID': user['id'],  # 用户ID
                '用户昵称': user['screen_name'],  # 用户昵称
                '关注数': user['friends_count'],  # 关注数
                '粉丝数': user['followers_count'],  # 粉丝数
                '认证信息': user.get('verified_reason', ''),  # 认证信息
                '个人简介': user.get('description', ''),  # 个人简介
                'ip地址': user.get('location', ''),  # ip地址

                # 转评赞数据字段
                '累计转评赞总数': status_counter.get('total_cnt', ''),  # 累计转评赞总数
                '累计转评赞总数(格式化)': status_counter.get('total_cnt_format', ''),  # 格式化显示
                '累计评论数': status_counter.get('comment_cnt', ''),  # 累计评论数
                '累计转发数': status_counter.get('repost_cnt', ''),  # 累计转发数
                '累计点赞数': status_counter.get('like_cnt', ''),  # 累计点赞数

                '爬取时间': time.strftime('%Y-%m-%d %H:%M:%S')
            }
            return user_info
        except Exception as e:
            print(f"获取用户{user_id}信息失败: {e}")
            return None

    def get_post_author_info(self, post_id, user_id):
        """
        获取微博发帖人信息
        """
        try:
            # 方法1：直接使用用户ID获取
            author_info = self.get_user_info(user_id)
            if author_info:
                author_info['用户类型'] = '发帖人'
                return author_info

            # 方法2：通过微博详情页获取
            detail_url = f"https://weibo.com/ajax/statuses/show?id={post_id}"

            headers = {
                "Cookie": self.cookie_str,
                "Referer": f"https://weibo.com/{user_id}/{post_id}",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }

            response = self.session.get(detail_url, headers=headers)
            if response.status_code == 200:
                data = response.json()
                if data.get("ok") == 1:
                    user = data.get("user", {})
                    if user:
                        return {
                            '用户ID': user.get('id'),
                            '用户昵称': user.get('screen_name'),
                            '关注数': user.get('friends_count'),
                            '粉丝数': user.get('followers_count'),
                            '认证信息': user.get('verified_reason', ''),
                            '个人简介': user.get('description', ''),
                            'ip地址': data.get('region_name', ''),
                            '用户类型': '发帖人',
                            '爬取时间': time.strftime('%Y-%m-%d %H:%M:%S')
                        }

        except Exception as e:
            print(f"获取发帖人信息失败: {e}")

        return None

    def get_comments_and_collect_users(self, post_id, user_id, max_comments=200):
        """
        获取微博评论并收集评论者用户信息，包括子评论
        参考用户提供的代码，正确区分一级评论和二级评论的获取方式
        """
        collected_users_data = []
        total_collected = 0

        # 首先获取发帖人信息
        author_info = self.get_post_author_info(post_id, user_id)
        if author_info:
            collected_users_data.append(author_info)
            total_collected += 1
            print(f"已收集发帖人: {author_info['用户昵称']}")

        # 获取一级评论
        max_id = 0
        page = 1

        while total_collected < max_comments:
            # 获取一级评论
            json_data = self._fetch_comments(post_id, user_id, max_id, is_level2=False)
            if not json_data or "data" not in json_data or not json_data["data"]:
                print("没有更多一级评论")
                break

            # 处理一级评论
            for comment in json_data["data"]:
                if total_collected >= max_comments:
                    break

                # 处理当前一级评论的用户
                users_from_comment = self._process_comment(comment, max_comments - total_collected, is_level1=True)
                collected_users_data.extend(users_from_comment)
                total_collected += len(users_from_comment)

                # 获取该评论的二级评论
                if total_collected < max_comments and comment.get("count", 0) > 0:
                    reply_users = self._get_comment_replies_level2(comment["id"], user_id, max_comments - total_collected)
                    collected_users_data.extend(reply_users)
                    total_collected += len(reply_users)

            # 更新max_id
            max_id = json_data.get("max_id", 0)
            if max_id == 0:
                break

            page += 1

            # 随机延迟，避免被封
            time.sleep(random.uniform(1, 3))

        print(f"共收集到{total_collected}个评论用户")
        return collected_users_data

    def _fetch_comments(self, post_id, user_id, max_id, is_level2=False, comment_id=None):
        """
        获取评论数据（一级或二级评论）
        参考用户提供的代码实现
        """
        url = "https://weibo.com/ajax/statuses/buildComments"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36",
            "Cookie": self.cookie_str,
            "Referer": f"https://weibo.com/{user_id}/{post_id}",
            "Accept": "application/json, text/plain, */*",
            "Accept-Encoding": "gzip, deflate, br, zstd",
            "Accept-Language": "zh-CN,zh;q=0.9"
        }

        if not is_level2:
            # 一级评论参数
            params = {
                "flow": 0,
                "is_reload": 1,
                "id": post_id,
                "is_show_bulletin": 2,
                "is_mix": 0,
                "max_id": max_id,
                "count": 50,
                "uid": user_id,
                "fetch_level": 0,
                "locale": "zh-CN"
            }
        else:
            # 二级评论参数
            params = {
                "flow": 0,
                "is_reload": 1,
                "id": comment_id,  # 对于二级评论，id设为评论ID
                "is_show_bulletin": 2,
                "is_mix": 1,
                "max_id": max_id,
                "count": 20,
                "uid": user_id,
                "fetch_level": 1,  # 二级评论
                "locale": "zh-CN"
            }

        try:
            response = self.session.get(url, headers=headers, params=params)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            print(f"获取评论失败: {e}")
            return None

    def _process_comment(self, comment, remaining_slots, is_level1=True):
        """
        处理单个评论的用户信息
        """
        collected_users = []

        # 处理当前评论的用户
        comment_user_id = comment["user"]["id"]
        comment_id = comment.get("id")

        if comment_id and comment_id not in self.collected_users:
            user_info = self.get_user_info(comment_user_id)
            if user_info:
                # 添加评论信息
                user_info['评论内容'] = BeautifulSoup(comment.get("text", ""), "html.parser").text[:100]
                user_info['评论时间'] = comment.get("created_at", "")
                user_info['评论ID'] = comment_id
                user_info['父评论ID'] = comment.get("rootid", "") if not is_level1 else ""
                user_info['用户类型'] = '评论用户'

                collected_users.append(user_info)
                self.collected_users.add(comment_id)

                print(f"已收集{'一级' if is_level1 else '二级'}评论用户: {user_info['用户昵称']}")

        return collected_users[:remaining_slots]

    def _get_comment_replies_level2(self, comment_id, user_id, max_replies):
        """
        获取指定评论的二级评论
        参考用户提供的二级评论获取逻辑
        """
        collected_users = []
        max_id = 0

        while len(collected_users) < max_replies:
            # 获取二级评论
            json_data = self._fetch_comments(None, user_id, max_id, is_level2=True, comment_id=comment_id)
            if not json_data or "data" not in json_data:
                break

            comments_data = json_data["data"]
            if not comments_data:
                break

            # 处理二级评论
            for reply in comments_data:
                if len(collected_users) >= max_replies:
                    break

                # 处理二级评论的用户
                users_from_reply = self._process_comment(reply, max_replies - len(collected_users), is_level1=False)
                collected_users.extend(users_from_reply)

            # 更新max_id
            max_id = json_data.get("max_id", 0)
            if max_id == 0:
                break

            time.sleep(random.uniform(1, 2))

        return collected_users

    def _process_comment_and_replies(self, comment, remaining_slots):
        """
        处理单个评论及其所有子评论
        """
        collected_users = []

        # 处理当前评论的用户
        comment_user_id = comment["user"]["id"]
        comment_id = comment.get("id")

        if comment_id and comment_id not in self.collected_users:
            user_info = self.get_user_info(comment_user_id)
            if user_info:
                # 添加评论信息
                user_info['评论内容'] = comment.get("text", "")[:100]
                user_info['评论时间'] = comment.get("created_at", "")
                user_info['评论ID'] = comment_id
                user_info['父评论ID'] = comment.get("rootid", "")  # 如果是子评论，记录父评论ID

                collected_users.append(user_info)
                self.collected_users.add(comment_id)

                print(f"已收集评论用户: {user_info['用户昵称']}")

        # 如果还有剩余槽位且该评论有回复，获取子评论
        if remaining_slots > len(collected_users) and comment.get("count", 0) > 0:
            replies = self._get_comment_replies(comment_id, remaining_slots - len(collected_users))
            collected_users.extend(replies)

        return collected_users[:remaining_slots]  # 确保不超过剩余槽位

    def _get_comment_replies(self, comment_id, max_replies):
        """
        获取指定评论的子评论
        """
        url = "https://weibo.com/ajax/statuses/buildComments"
        collected_users = []

        max_id = 0
        page = 1

        while len(collected_users) < max_replies:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36",
                "Cookie": self.cookie_str,
                "Referer": f"https://weibo.com/",
            }

            params = {
                "flow": 0,
                "is_reload": 1,
                "id": "",  # 对于子评论，可能不需要主post_id
                "cid": comment_id,  # 指定父评论ID
                "is_show_bulletin": 2,
                "is_mix": 0,
                "max_id": max_id,
                "count": 20,
                "fetch_level": 0,
                "locale": "zh-CN"
            }

            try:
                response = self.session.get(url, headers=headers, params=params)
                response.raise_for_status()
                json_data = response.json()

                if not json_data or "data" not in json_data or not json_data["data"]:
                    break

                for reply in json_data["data"]:
                    if len(collected_users) >= max_replies:
                        break

                    reply_user_id = reply["user"]["id"]
                    reply_id = reply.get("id")

                    if reply_id and reply_id not in self.collected_users:
                        user_info = self.get_user_info(reply_user_id)
                        if user_info:
                            user_info['评论内容'] = reply.get("text", "")[:100]
                            user_info['评论时间'] = reply.get("created_at", "")
                            user_info['评论ID'] = reply_id
                            user_info['父评论ID'] = comment_id

                            collected_users.append(user_info)
                            self.collected_users.add(reply_id)

                            print(f"已收集子评论用户: {user_info['用户昵称']}")

                # 更新max_id
                max_id = json_data.get("max_id", 0)
                if max_id == 0:
                    break

                page += 1
                time.sleep(random.uniform(1, 2))

            except Exception as e:
                print(f"获取子评论失败: {e}")
                break

        return collected_users

def get_the_list_response(q='话题', the_type='实时', p='页码', timescope="2024-03-01-0:2024-03-27-16"):
    """
    q表示的是话题，type表示的是类别，有：综合，实时，热门，高级，p表示的页码，timescope表示高级的时间，不用高级无需带入
    """
    # 在函数内部解析cookies
    cookies = parse_cookie_string(cookies_str)  # 转换为字典
    
    type_params_url = {
        '综合': [{"q": q, "Refer": "weibo_weibo", "page": p, }, 'https://s.weibo.com/weibo'],
        '实时': [{"q": q, "rd": "realtime", "tw": "realtime", "Refer": "realtime_realtime", "page": p, },
                 'https://s.weibo.com/realtime'],
        '热门': [{"q": q, "xsort": "hot", "suball": "1", "tw": "hotweibo", "Refer": "realtime_hot", "page": p},
                 'https://s.weibo.com/hot'],
        # 高级中的xsort删除后就是普通的排序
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
    """该函数就是解析网页主题内容的"""
    soup = BeautifulSoup(text, 'html.parser')
    divs = soup.select('div[action-type="feed_list_item"]')
    lst = []
    for div in divs:
        mid = div.get('mid')
        uid = div.select('div.card-feed > div.avator > a')
        if uid:
            uid = uid[0].get('href').replace('.com/', '?').split('?')[1]
        else:
            uid = None
        time = div.select('div.card-feed > div.content > div.from > a:first-of-type')
        if time:
            time = time[0].string.strip()
        else:
            time = None
        p = div.select('div.card-feed > div.content > p:last-of-type')
        if p:
            p = p[0].strings
            content = '\n'.join([para.replace('\u200b', '').strip() for para in list(p)]).replace('收起\nd', '').strip()
        else:
            content = None
        star = div.select('div.card-act > ul > li:nth-child(3) > a > button > span.woo-like-count')
        if star:
            star = list(star[0].strings)[0]
        else:
            star = None
        comments = div.select('div.card-act > ul > li:nth-child(2) > a')
        if comments:
            comments = list(comments[0].strings)[0]
        else:
            comments = None
        retweets = div.select('div.card-act > ul > li:nth-child(1) > a')
        if retweets:
            retweets = list(retweets[0].strings)[1]
        else:
            retweets = None
        lst.append((mid, uid, content, retweets, comments, star, time))
    df = pd.DataFrame(lst, columns=['mid', 'uid', 'content', 'retweets', 'comments', 'star', 'time'])
    return df


def get_the_list(q, the_type, p, max_comments_per_post=200, collect_user_info=False):
    """
    获取微博列表
    q: 话题
    the_type: 类型
    p: 页数
    max_comments_per_post: 每条微博最多采集的评论用户数
    collect_user_info: 是否采集用户信息
    """
    df_list = []
    all_users_data = []
    
    # 如果需要采集用户信息，初始化爬虫
    user_crawler = None
    if collect_user_info:
        user_crawler = WeiboUserInfoCrawler(cookies_str)
    
    for i in range(1, p + 1):
        response = get_the_list_response(q=q, the_type=the_type, p=i)
        if response.status_code == 200:
            df = parse_the_list(response.text)
            df_list.append(df)
            print(f'第{i}页解析成功！共{len(df)}条微博', flush=True)
            
            # 如果采集用户信息且当前页有微博
            if collect_user_info and len(df) > 0:
                print(f"开始采集第{i}页微博的用户信息...")
                
                for idx, row in df.iterrows():
                    try:
                        if idx >= 5:  # 每页只采集前5条微博的用户信息
                            break
                            
                        mid = row['mid']
                        uid = row['uid']
                        
                        if pd.isna(mid) or pd.isna(uid):
                            continue
                            
                        print(f"正在采集微博{mid}的用户信息...")

                        # 采集发帖人信息
                        author_info = user_crawler.get_post_author_info(mid, uid)
                        if author_info:
                            all_users_data.append(author_info)
                            print(f"已收集发帖人: {author_info['用户昵称']}")

                        # 采集评论用户信息
                        users_data = user_crawler.get_comments_and_collect_users(
                            mid, uid, max_comments_per_post
                        )
                        all_users_data.extend(users_data)

                        print(f"微博{mid}用户信息采集完成，已收集发帖人+{len(users_data)}个评论用户")
                        
                        # 延迟，避免被封
                        time.sleep(random.uniform(2, 5))
                        
                    except Exception as e:
                        print(f"采集微博{row['mid'] if pd.notna(row['mid']) else '未知'}用户信息失败: {e}")
                        continue
        else:
            print(f'第{i}页请求失败，状态码: {response.status_code}', flush=True)
        
        # 页间延迟
        time.sleep(random.uniform(3, 6))
    
    return df_list, all_users_data


def save_to_csv(df, filename, folder="weibo_data"):
    """保存数据到CSV文件"""
    try:
        # 创建输出文件夹
        if not os.path.exists(folder):
            os.makedirs(folder)
        
        # 生成文件名（处理特殊字符）
        safe_filename = filename.replace('#', '').replace('/', '_').replace(':', '_')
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
    max_comments_per_weibo = 200 # 每条微博最多采集10个评论用户
    collect_user_info = True  # 是否采集用户信息
    
    print(f"{'='*60}")
    print(f"微博话题爬虫开始运行")
    print(f"{'='*60}")
    print(f"话题: {topic}")
    print(f"搜索类型: {search_type}")
    print(f"采集页数: {pages}")
    print(f"是否采集用户信息: {collect_user_info}")
    print(f"每条微博用户数: {max_comments_per_weibo}")
    print(f"{'='*60}\n")
    
    # 开始爬取
    start_time = time.time()
    
    # 采集微博数据和用户信息
    df_list, users_data = get_the_list(
        q=topic,
        the_type=search_type,
        p=pages,
        max_comments_per_post=max_comments_per_weibo,
        collect_user_info=collect_user_info
    )
    
    end_time = time.time()
    total_time = end_time - start_time
    
    print(f"\n{'='*60}")
    print(f"爬取完成!")
    print(f"总用时: {total_time:.1f}秒")
    
    # 合并微博数据
    final_weibo_df = pd.concat(df_list, ignore_index=True) if df_list else pd.DataFrame()
    print(f"共采集微博: {len(final_weibo_df)}条")
    
    # 处理用户信息数据
    final_users_df = pd.DataFrame(users_data) if users_data else pd.DataFrame()
    print(f"共采集用户信息: {len(final_users_df)}个")
    print(f"{'='*60}\n")
    
    # 保存数据
    if not final_weibo_df.empty:
        # 保存微博数据
        weibo_filename = f"{topic}_微博数据.csv"
        save_to_csv(final_weibo_df, weibo_filename, "weibo_data")
        
        # 显示微博数据预览
        print("\n微博数据预览:")
        print(final_weibo_df.head())
        print(f"\n微博数据列名: {list(final_weibo_df.columns)}")
    
    if not final_users_df.empty:
        # 定义用户信息表头（包含转评赞数据字段、评论信息和用户类型）
        user_columns = [
            '用户ID', '用户昵称', '关注数', '粉丝数',
            '认证信息', '个人简介', 'ip地址',
            '累计转评赞总数', '累计转评赞总数(格式化)',
            '累计评论数', '累计转发数', '累计点赞数',
            '爬取时间', '用户类型', '评论内容', '评论时间', '评论ID', '父评论ID'
        ]

        # 创建包含正确列名的用户DataFrame
        users_df = pd.DataFrame(final_users_df, columns=user_columns)

        # 保存用户信息数据
        users_filename = f"{topic}_评论数据_{str(int(time.time()))}.csv"
        save_to_csv(users_df, users_filename, "weibo_data")

        # 显示用户信息数据预览
        print("\n评论用户数据预览:")
        print(users_df.head())
        print(f"\n评论用户数据列名: {list(users_df.columns)}")
    
    print(f"\n所有数据已保存到 weibo_data 文件夹中!")
