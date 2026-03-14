#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查数据库内容
"""

import sys
sys.path.append('src')

from sqlalchemy import text
from src.backend.database import DatabaseManager

def check_database():
    print("检查数据库内容...")

    # 连接数据库
    db = DatabaseManager()
    if not db.connect():
        print("数据库连接失败")
        return

    session = db.Session()

    try:
        # 检查特定记录
        content_id = "5092218234995690"
        rows = session.execute(text(f'SELECT content_id, content, tokenized_content FROM text_content WHERE content_id = "{content_id}"')).fetchall()
        if rows:
            print(f'找到记录 {content_id}:')
            print(f'原始内容: {rows[0][1][:200]}...')
            print(f'分词内容: {rows[0][2][:200]}...' if rows[0][2] else '分词内容: None')
        else:
            print(f'未找到记录 {content_id}')

        # 检查最新的记录
        rows = session.execute(text('SELECT content_id, content, tokenized_content FROM text_content ORDER BY crawl_time DESC LIMIT 1')).fetchall()
        if rows:
            print(f'\n最新记录:')
            print(f'Content ID: {rows[0][0]}')
            print(f'原始内容: {rows[0][1][:200]}...')
            print(f'分词内容: {rows[0][2][:200]}...' if rows[0][2] else '分词内容: None')

    except Exception as e:
        print(f"数据库检查失败: {e}")
    finally:
        session.close()
        db.close()

if __name__ == "__main__":
    check_database()
