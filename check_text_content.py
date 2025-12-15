#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
查询text_content表的结构和内容，分析是否包含话题相关信息
"""

import os
import sqlite3
import sys

# 添加项目根目录到Python路径
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

# 导入配置
import config.config as config

def check_text_content_table():
    """检查text_content表的结构和内容"""
    print(f"数据库路径: {config.DB_PATH}")
    
    if not os.path.exists(config.DB_PATH):
        print("错误: 数据库文件不存在")
        return
    
    print("\n=== text_content表结构 ===")
    try:
        conn = sqlite3.connect(config.DB_PATH)
        cursor = conn.cursor()
        
        # 查询表结构
        cursor.execute("PRAGMA table_info(text_content)")
        columns = cursor.fetchall()
        for column in columns:
            print(f"字段名: {column[1]}, 类型: {column[2]}, 是否主键: {column[5]}")
        
        print("\n=== text_content表前10条数据 ===")
        # 查询前10条数据
        cursor.execute("SELECT * FROM text_content LIMIT 10")
        rows = cursor.fetchall()
        
        # 获取列名
        cursor.execute("PRAGMA table_info(text_content)")
        column_names = [col[1] for col in cursor.fetchall()]
        
        # 打印数据
        for row in rows:
            print("\n--- 记录 ---")
            for i, value in enumerate(row):
                # 只显示部分字段，避免输出过长
                if column_names[i] in ['content', 'topic', 'keywords', 'text_type', 'created_at']:
                    print(f"{column_names[i]}: {value}")
        
        # 统计不同text_type的记录数
        print("\n=== text_type统计 ===")
        cursor.execute("SELECT text_type, COUNT(*) FROM text_content GROUP BY text_type")
        text_types = cursor.fetchall()
        for text_type, count in text_types:
            print(f"{text_type}: {count}条记录")
        
        # 查询是否有包含话题相关的记录
        print("\n=== 话题相关数据查询 ===")
        # 检查是否有topic字段
        cursor.execute("PRAGMA table_info(text_content)")
        has_topic_column = any(col[1] == 'topic' for col in cursor.fetchall())
        
        if has_topic_column:
            cursor.execute("SELECT DISTINCT topic FROM text_content WHERE topic IS NOT NULL AND topic != '' LIMIT 10")
            topics = cursor.fetchall()
            if topics:
                print(f"发现{len(topics)}个不同的话题:")
                for topic in topics:
                    print(f"- {topic[0]}")
            else:
                print("topic字段存在，但没有非空值")
        else:
            print("text_content表中没有topic字段")
            
            # 检查content字段中是否包含话题（如#话题#格式）
            cursor.execute("SELECT content FROM text_content WHERE content LIKE '%#%#%' LIMIT 10")
            topic_contents = cursor.fetchall()
            if topic_contents:
                print(f"在content字段中发现{len(topic_contents)}条可能包含话题的记录:")
                for content in topic_contents:
                    # 提取话题
                    import re
                    topics_in_content = re.findall(r'#([^#]+)#', content[0])
                    if topics_in_content:
                        print(f"  内容: {content[0][:50]}...")
                        print(f"  话题: {', '.join(topics_in_content)}")
        
        conn.close()
        print("\n=== 查询完成 ===")
    except Exception as e:
        print(f"查询出错: {str(e)}")

if __name__ == "__main__":
    check_text_content_table()
