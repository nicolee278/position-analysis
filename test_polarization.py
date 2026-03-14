#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试极化API
"""

import requests

def test_polarization_api():
    try:
        # 使用默认话题ID进行测试
        topic_id = '香港大火'
        response = requests.get(f'http://127.0.0.1:5000/api/polarization?topic_id={topic_id}')
        print('Polarization API响应状态码:', response.status_code)
        if response.status_code == 200:
            data = response.json()
            print('极化数据:')
            print(f'  时间序列: {data.get("time_series", [])}')
            print(f'  当前观点分化指数: {data.get("current_scores", {}).get("polarization", "N/A")}%')
            print(f'  当前信息茧房指数: {data.get("current_scores", {}).get("encapsulation", "N/A")}%')
            print(f'  当前交互隔阂指数: {data.get("current_scores", {}).get("separation", "N/A")}%')
            print(f'  观点分化指数时间序列: {data.get("polarization_indexes", [])}')
            print(f'  情感分布: {data.get("polarization_scores", {}).get("sentiment_distribution", {})}')
        else:
            print('Polarization API请求失败')
            print('响应内容:', response.text)
    except Exception as e:
        print(f'Polarization API请求失败: {e}')

if __name__ == "__main__":
    test_polarization_api()
