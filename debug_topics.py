#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
调试话题数据
"""

import sys
sys.path.append('src')

from sqlalchemy import text
from src.backend.database import DatabaseManager

def debug_topics():
    print("调试话题数据...")

    # 连接数据库
    db = DatabaseManager()
    if not db.connect():
        print("数据库连接失败")
        return

    session = db.Session()

    try:
        # 获取所有包含话题标签的内容
        content_query = text('SELECT content FROM text_content WHERE content LIKE "%#%%#%" LIMIT 50')
        content_results = session.execute(content_query).fetchall()

        topics_dict = {}
        import re
        for (content,) in content_results:
            hashtags = re.findall(r'#([^#]+)#', content)
            for hashtag in hashtags:
                hashtag = hashtag.strip()
                if hashtag and len(hashtag) > 1 and len(hashtag) < 50:
                    topics_dict[hashtag] = topics_dict.get(hashtag, 0) + 1

        print("数据库中的话题标签:")
        for topic_name, count in sorted(topics_dict.items(), key=lambda x: x[1], reverse=True)[:20]:
            print(f"  {topic_name}: {count}次")

        # 测试具体的中文话题
        chinese_topics = ["香港大火", "中美卫星", "何晴去世"]
        for topic in chinese_topics:
            topic_filter = f"%#{topic}#%"
            count_query = text(f"SELECT COUNT(*) FROM text_content WHERE content LIKE '{topic_filter}'")
            count = session.execute(count_query).scalar()
            print(f"\n话题 '{topic}' 的内容数: {count}")

            if count > 0:
                # 显示前几条内容
                sample_query = text(f"SELECT content FROM text_content WHERE content LIKE '{topic_filter}' LIMIT 3")
                samples = session.execute(sample_query).fetchall()
                for i, (content,) in enumerate(samples):
                    print(f"  示例{i+1}: {content[:100]}...")

    except Exception as e:
        print(f"调试失败: {e}")
        import traceback
        traceback.print_exc()
    finally:
        session.close()
        db.close()

if __name__ == "__main__":
    debug_topics()
