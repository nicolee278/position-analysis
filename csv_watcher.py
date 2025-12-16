#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CSV文件自动监控导入脚本
功能：监控weibo_data目录，当有新的CSV文件出现时自动导入到数据库
作者：WebA项目组
时间：2025-12-15
"""

import os
import sys
import time
import logging
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# 添加项目根目录到导入路径
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '.')))

from import_csv_data import CSVDataImporter

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('csv_watcher.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class CSVFileHandler(FileSystemEventHandler):
    """CSV文件事件处理器"""

    def __init__(self, csv_dir="weibo_data"):
        self.csv_dir = csv_dir
        self.processed_files = set()  # 已处理的文件集合
        self.importer = CSVDataImporter()

        # 加载已存在的文件，避免重复处理
        self._load_existing_files()

    def _load_existing_files(self):
        """加载已存在的CSV文件"""
        if os.path.exists(self.csv_dir):
            for file_path in Path(self.csv_dir).glob("*.csv"):
                self.processed_files.add(str(file_path))
                logger.info(f"已存在的文件: {file_path}")

    def on_created(self, event):
        """文件创建事件"""
        if event.is_directory:
            return

        file_path = event.src_path

        # 只处理CSV文件
        if not file_path.endswith('.csv'):
            return

        # 检查是否已经处理过
        if file_path in self.processed_files:
            logger.info(f"文件已处理过，跳过: {file_path}")
            return

        logger.info(f"检测到新CSV文件: {file_path}")

        # 等待文件写入完成（避免文件正在写入时就开始处理）
        time.sleep(2)  # 等待2秒

        # 再次检查文件是否存在且不为空
        if not os.path.exists(file_path) or os.path.getsize(file_path) == 0:
            logger.warning(f"文件不存在或为空: {file_path}")
            return

        # 处理文件
        self._process_csv_file(file_path)

    def on_modified(self, event):
        """文件修改事件"""
        if event.is_directory:
            return

        file_path = event.src_path

        # 只处理CSV文件
        if not file_path.endswith('.csv'):
            return

        # 如果文件之前已经处理过，可能是文件被修改了
        # 这里可以选择重新处理或者忽略
        logger.info(f"检测到CSV文件修改: {file_path}")
        # 可以选择重新处理：self._process_csv_file(file_path)

    def _process_csv_file(self, file_path):
        """处理单个CSV文件"""
        try:
            logger.info(f"开始处理CSV文件: {file_path}")

            # 确定文件类型
            filename = os.path.basename(file_path)
            topic = filename.split('_')[0]  # 提取话题名称

            # 创建临时导入器实例
            temp_importer = CSVDataImporter()

            # 根据文件名判断是微博还是评论数据
            if '微博数据' in filename:
                users, texts, interactions = temp_importer.import_weibo_csv(file_path, topic)
            elif '评论数据' in filename:
                users, texts, interactions = temp_importer.import_comments_csv(file_path, topic)
            else:
                logger.warning(f"未知格式的CSV文件: {filename}")
                return

            # 如果有数据，导入到数据库
            if users or texts or interactions:
                # 连接数据库
                if not temp_importer.db_manager.connect():
                    logger.error("数据库连接失败")
                    return

                try:
                    # 去重
                    unique_users = {user['anon_user_id']: user for user in users}.values()
                    unique_texts = {text['content_id']: text for text in texts}.values()

                    logger.info(f"导入数据库: {len(unique_users)}个用户, {len(unique_texts)}条文本, {len(interactions)}条互动")

                    # 批量导入数据
                    user_count = temp_importer.db_manager.insert_user_info(list(unique_users))
                    text_count = temp_importer.db_manager.insert_text_content(list(unique_texts))
                    interaction_count = temp_importer.db_manager.insert_interaction_data(interactions)

                    logger.info(f"文件 {filename} 导入完成: {user_count}个用户, {text_count}条文本, {interaction_count}条互动")

                    # 标记为已处理
                    self.processed_files.add(file_path)

                finally:
                    temp_importer.db_manager.close()
            else:
                logger.warning(f"文件 {filename} 没有有效数据")

        except Exception as e:
            logger.error(f"处理CSV文件失败: {file_path}, 错误: {str(e)}")

def main():
    """主函数"""
    csv_dir = "weibo_data"

    # 确保目录存在
    if not os.path.exists(csv_dir):
        os.makedirs(csv_dir)
        logger.info(f"创建目录: {csv_dir}")

    # 创建事件处理器
    event_handler = CSVFileHandler(csv_dir)

    # 创建观察者
    observer = Observer()
    observer.schedule(event_handler, csv_dir, recursive=False)

    # 启动监控
    observer.start()
    logger.info(f"开始监控目录: {csv_dir}")
    logger.info("按 Ctrl+C 停止监控")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("停止监控...")
        observer.stop()

    observer.join()
    logger.info("监控已停止")

if __name__ == "__main__":
    main()
