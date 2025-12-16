#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试API
"""

import requests

def test_topics_api():
    try:
        response = requests.get('http://127.0.0.1:5000/api/topics/database')
        print('API响应状态码:', response.status_code)
        if response.status_code == 200:
            data = response.json()
            print('返回的话题数量:', len(data))
            for topic in data[:3]:  # 只显示前3个
                print(f'话题: {topic["name"]}, 出现次数: {topic["count"]}')
        else:
            print('API请求失败')
            print('响应内容:', response.text)
    except Exception as e:
        print(f'请求失败: {e}')

def test_stats_api():
    try:
        response = requests.get('http://127.0.0.1:5000/api/stats')
        print('Stats API响应状态码:', response.status_code)
        if response.status_code == 200:
            data = response.json()
            print('统计数据:')
            print(f'总用户数: {data.get("total_users", "N/A")}')
            print(f'总交互数: {data.get("total_interactions", "N/A")}')
            print(f'观点差异度: {data.get("opinion_difference", "N/A")}%')
            print(f'立场分布: {data.get("stance_distribution", {})}')
        else:
            print('Stats API请求失败')
            print('响应内容:', response.text)
    except Exception as e:
        print(f'Stats API请求失败: {e}')

if __name__ == "__main__":
    test_topics_api()
    print("\n" + "="*50 + "\n")
    test_stats_api()
