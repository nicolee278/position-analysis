#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查数据库状态的脚本
"""

import sqlite3
import os
import sys

# 添加项目根目录到导入路径
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

# 导入配置
import config.config as config

def check_database():
    """检查数据库状态"""
    print(f"数据库路径: {config.DB_PATH}")
    
    # 检查数据库文件是否存在
    if not os.path.exists(config.DB_PATH):
        print("错误: 数据库文件不存在")
        return False
    
    print("数据库文件存在")
    
    try:
        # 连接数据库
        conn = sqlite3.connect(config.DB_PATH)
        cursor = conn.cursor()
        
        # 检查数据库中的表
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        
        print(f"数据库中的表: {tables}")
        
        # 检查各表的记录数
        for table in tables:
            table_name = table[0]
            cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
            count = cursor.fetchone()[0]
            print(f"表 {table_name} 中的记录数: {count}")
        
        # 关闭连接
        conn.close()
        print("数据库检查完成")
        return True
    
    except Exception as e:
        print(f"数据库检查出错: {str(e)}")
        return False

if __name__ == "__main__":
    check_database()
