#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CSV数据导入脚本
功能：将weibo_data目录下的CSV文件导入到数据库中
作者：WebA项目组
时间：2025-12-15
"""

import os
import sys
import pandas as pd
import logging
from datetime import datetime
import hashlib

# 添加项目根目录到导入路径
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '.')))

from src.backend.database import DatabaseManager

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class CSVDataImporter:
    """CSV数据导入器"""

    def __init__(self):
        """初始化导入器"""
        self.db_manager = DatabaseManager()
        self.csv_dir = "weibo_data"

    def anonymize_user_id(self, original_id):
        """将原始用户ID匿名化"""
        if not original_id or str(original_id).lower() == 'nan':
            return ""
        return hashlib.md5(str(original_id).encode('utf-8')).hexdigest()[:32]

    def clean_numeric_field(self, value, default=0):
        """清理数字字段"""
        if pd.isna(value) or str(value).lower() in ['nan', '转发', '']:
            return default
        try:
            return int(float(value))
        except (ValueError, TypeError):
            return default

    def parse_datetime_field(self, date_str):
        """解析日期时间字段"""
        if pd.isna(date_str) or not date_str:
            return None

        try:
            # 处理微博时间格式，如 "11月27日 18:29"
            if '月' in str(date_str) and '日' in str(date_str):
                # 转换为标准格式，这里简化处理，返回当前时间的相对时间
                return datetime.now()
            # 处理ISO格式时间
            elif isinstance(date_str, str) and 'T' in date_str:
                return datetime.fromisoformat(date_str.replace('Z', '+00:00'))
            else:
                return datetime.now()
        except:
            return datetime.now()

    def import_weibo_csv(self, csv_file_path, topic="香港大火"):
        """导入微博CSV数据"""
        logger.info(f"开始导入微博数据: {csv_file_path}")

        try:
            # 读取CSV文件
            df = pd.read_csv(csv_file_path, encoding='utf-8-sig')
            logger.info(f"读取到 {len(df)} 条微博记录")

            users = []
            texts = []
            interactions = []

            for idx, row in df.iterrows():
                try:
                    # 处理用户ID
                    user_id = self.anonymize_user_id(row.get('用户ID'))
                    if not user_id:
                        continue

                    # 构建用户信息
                    user = {
                        'anon_user_id': user_id,
                        'username': str(row.get('用户名', '')),
                        'gender': '',
                        'location': '',
                        'description': '',
                        'followers_count': 0,
                        'following_count': 0,
                        'posts_count': 0,
                        'crawl_time': datetime.now()
                    }
                    users.append(user)

                    # 构建文本内容
                    text = {
                        'content_id': str(row.get('微博ID', f"weibo_{idx}")),
                        'anon_user_id': user_id,
                        'content': str(row.get('微博内容', '')),
                        'tokenized_content': '',
                        'content_type': 0,  # 0表示帖子
                        'post_id': str(row.get('微博ID', f"weibo_{idx}")),
                        'likes': self.clean_numeric_field(row.get('点赞数')),
                        'publish_time': self.parse_datetime_field(row.get('发布时间')),
                        'crawl_time': datetime.now()
                    }
                    texts.append(text)

                    # 处理转发互动
                    reposts = self.clean_numeric_field(row.get('转发数'))
                    if reposts > 0:
                        interaction = {
                            'source_anon_id': user_id,
                            'target_anon_id': user_id,  # 转发自己的帖子
                            'interaction_type': 1,  # 1表示转发
                            'interaction_time': datetime.now(),
                            'post_id': str(row.get('微博ID', f"weibo_{idx}")),
                            'weight': min(reposts, 10),  # 限制权重上限
                            'crawl_time': datetime.now()
                        }
                        interactions.append(interaction)

                    # 处理评论互动
                    comments = self.clean_numeric_field(row.get('评论数'))
                    if comments > 0:
                        interaction = {
                            'source_anon_id': user_id,
                            'target_anon_id': user_id,  # 评论自己的帖子
                            'interaction_type': 0,  # 0表示评论
                            'interaction_time': datetime.now(),
                            'post_id': str(row.get('微博ID', f"weibo_{idx}")),
                            'weight': min(comments, 10),  # 限制权重上限
                            'crawl_time': datetime.now()
                        }
                        interactions.append(interaction)

                except Exception as e:
                    logger.error(f"处理第{idx}行微博数据失败: {e}")
                    continue

            # 去重
            unique_users = {user['anon_user_id']: user for user in users}.values()
            unique_texts = {text['content_id']: text for text in texts}.values()

            logger.info(f"处理完成: {len(unique_users)}个用户, {len(unique_texts)}条文本, {len(interactions)}条互动")

            return list(unique_users), list(unique_texts), interactions

        except Exception as e:
            logger.error(f"导入微博CSV失败: {e}")
            return [], [], []

    def import_comments_csv(self, csv_file_path, topic="香港大火"):
        """导入评论CSV数据"""
        logger.info(f"开始导入评论数据: {csv_file_path}")

        try:
            # 读取CSV文件
            df = pd.read_csv(csv_file_path, encoding='utf-8-sig')
            logger.info(f"读取到 {len(df)} 条评论记录")

            users = []
            texts = []
            interactions = []

            for idx, row in df.iterrows():
                try:
                    # 处理用户ID
                    user_id = self.anonymize_user_id(row.get('用户ID'))
                    if not user_id:
                        continue

                    # 获取微博ID
                    post_id = str(row.get('微博ID', ''))
                    if not post_id:
                        continue

                    # 构建用户信息
                    user = {
                        'anon_user_id': user_id,
                        'username': str(row.get('用户昵称', '')),
                        'gender': '',
                        'location': '',
                        'description': '',
                        'followers_count': 0,
                        'following_count': 0,
                        'posts_count': 0,
                        'crawl_time': datetime.now()
                    }
                    users.append(user)

                    # 构建文本内容
                    text = {
                        'content_id': f"comment_{idx}_{hash(str(row.get('评论内容', '')))}",
                        'anon_user_id': user_id,
                        'content': str(row.get('评论内容', '')),
                        'tokenized_content': '',
                        'content_type': 1,  # 1表示评论
                        'post_id': post_id,
                        'likes': self.clean_numeric_field(row.get('点赞数')),
                        'publish_time': self.parse_datetime_field(row.get('发布时间')),
                        'crawl_time': datetime.now()
                    }
                    texts.append(text)

                    # 处理评论互动
                    reply_to = str(row.get('回复人', ''))
                    target_user_id = self.anonymize_user_id(reply_to) if reply_to and reply_to != '博主' else user_id

                    interaction = {
                        'source_anon_id': user_id,
                        'target_anon_id': target_user_id,
                        'interaction_type': 0,  # 0表示评论
                        'interaction_time': datetime.now(),
                        'post_id': post_id,
                        'weight': 1.0,
                        'crawl_time': datetime.now()
                    }
                    interactions.append(interaction)

                except Exception as e:
                    logger.error(f"处理第{idx}行评论数据失败: {e}")
                    continue

            # 去重
            unique_users = {user['anon_user_id']: user for user in users}.values()
            unique_texts = {text['content_id']: text for text in texts}.values()

            logger.info(f"评论处理完成: {len(unique_users)}个用户, {len(unique_texts)}条文本, {len(interactions)}条互动")

            return list(unique_users), list(unique_texts), interactions

        except Exception as e:
            logger.error(f"导入评论CSV失败: {e}")
            return [], [], []

    def import_all_csv_files(self):
        """导入weibo_data目录下的所有CSV文件"""
        if not os.path.exists(self.csv_dir):
            logger.error(f"目录 {self.csv_dir} 不存在")
            return

        # 连接数据库
        if not self.db_manager.connect():
            logger.error("数据库连接失败")
            return

        try:
            # 创建数据库表
            self.db_manager.create_tables()

            csv_files = [f for f in os.listdir(self.csv_dir) if f.endswith('.csv')]
            logger.info(f"找到 {len(csv_files)} 个CSV文件: {csv_files}")

            all_users = []
            all_texts = []
            all_interactions = []

            for csv_file in csv_files:
                csv_path = os.path.join(self.csv_dir, csv_file)

                # 根据文件名判断是微博还是评论数据
                if '微博数据' in csv_file:
                    topic = csv_file.split('_')[0]  # 提取话题名称
                    users, texts, interactions = self.import_weibo_csv(csv_path, topic)
                elif '评论数据' in csv_file:
                    topic = csv_file.split('_')[0]  # 提取话题名称
                    users, texts, interactions = self.import_comments_csv(csv_path, topic)
                else:
                    logger.warning(f"跳过未知格式的CSV文件: {csv_file}")
                    continue

                all_users.extend(users)
                all_texts.extend(texts)
                all_interactions.extend(interactions)

            # 最终去重
            unique_users = {user['anon_user_id']: user for user in all_users}.values()
            unique_texts = {text['content_id']: text for text in all_texts}.values()

            logger.info(f"开始导入数据库: {len(unique_users)}个用户, {len(unique_texts)}条文本, {len(all_interactions)}条互动")

            # 批量导入数据
            user_count = self.db_manager.insert_user_info(list(unique_users))
            text_count = self.db_manager.insert_text_content(list(unique_texts))
            interaction_count = self.db_manager.insert_interaction_data(all_interactions)

            logger.info(f"数据库导入完成: {user_count}个用户, {text_count}条文本, {interaction_count}条互动")

            # 关闭数据库连接
            self.db_manager.close()

            return {
                'users_imported': user_count,
                'texts_imported': text_count,
                'interactions_imported': interaction_count,
                'files_processed': len([f for f in csv_files if '数据' in f])
            }

        except Exception as e:
            logger.error(f"导入过程失败: {e}")
            self.db_manager.close()
            return {'error': str(e)}

def main():
    """主函数"""
    importer = CSVDataImporter()
    result = importer.import_all_csv_files()

    print("导入结果:")
    if 'error' in result:
        print(f"错误: {result['error']}")
    else:
        print(f"成功导入 {result['users_imported']} 个用户")
        print(f"成功导入 {result['texts_imported']} 条文本内容")
        print(f"成功导入 {result['interactions_imported']} 条互动数据")
        print(f"处理了 {result['files_processed']} 个CSV文件")

if __name__ == "__main__":
    main()
