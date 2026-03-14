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
        # 检查所有表
        tables = ['user_info', 'interaction_data', 'text_content', 'user_stance', 'weibo_data']
        for table in tables:
            try:
                count = session.execute(text(f'SELECT COUNT(*) FROM {table}')).scalar()
                print(f"{table}表记录数: {count}")

                if count > 0 and table == 'weibo_data':
                    # 显示weibo_data表的前几条记录
                    rows = session.execute(text(f'SELECT mid, uid, content FROM {table} LIMIT 3')).fetchall()
                    print(f"{table}表前3条记录:")
                    for row in rows:
                        print(f"  MID: {row[0]}, UID: {row[1]}, Content: {row[2][:100]}...")
                    print()

                elif count > 0 and table == 'user_info':
                    # 显示user_info表的前几条记录
                    rows = session.execute(text(f'SELECT anon_user_id, username FROM {table} LIMIT 3')).fetchall()
                    print(f"{table}表前3条记录:")
                    for row in rows:
                        print(f"  UserID: {row[0]}, Username: {row[1]}")
                    print()

                elif count > 0 and table == 'text_content':
                    # 显示text_content表的前几条记录
                    rows = session.execute(text(f'SELECT content_id, content_type, content FROM {table} LIMIT 3')).fetchall()
                    print(f"{table}表前3条记录:")
                    for row in rows:
                        print(f"  ContentID: {row[0]}, Type: {row[1]}, Content: {row[2][:100]}...")
                    print()

            except Exception as e:
                print(f"查询{table}表失败: {e}")

    except Exception as e:
        print(f"数据库检查失败: {e}")
    finally:
        session.close()
        db.close()

if __name__ == "__main__":
    check_database()
