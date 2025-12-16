#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查数据库内容
"""

import sys
sys.path.append('.')

from src.backend.database import DatabaseManager
from sqlalchemy import text

def main():
    db = DatabaseManager()
    db.connect()
    session = db.Session()

    # 检查text_content表中是否有包含话题标签的内容
    result = session.execute(text('SELECT content FROM text_content WHERE content LIKE "%#%%#%" LIMIT 5')).fetchall()
    print('包含话题标签的内容:')
    for row in result:
        content = row[0]
        print(content[:200] + '...' if len(content) > 200 else content)
        print('---')

    # 检查总共有多少条记录
    total = session.execute(text('SELECT COUNT(*) FROM text_content')).scalar()
    print(f'\n总共 {total} 条文本记录')

    # 检查是否有立场数据
    stance_count = session.execute(text('SELECT COUNT(*) FROM user_stance')).scalar()
    print(f'立场数据: {stance_count} 条')

    session.close()
    db.close()

if __name__ == "__main__":
    main()
