#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试API
"""

import requests

def test_network_data():
    url = "http://127.0.0.1:5000/api/network_data"
    params = {
        "topic_id": "香港大火",
        "limit": 10
    }

    try:
        response = requests.get(url, params=params)
        data = response.json()

        print("API响应:")
        print(f"节点数: {len(data.get('nodes', []))}")
        print(f"边数: {len(data.get('edges', []))}")

        if 'metrics' in data:
            metrics = data['metrics']
            print(f"聚集系数: {metrics.get('clustering_coefficient', 0)}")
            print(f"模块化系数: {metrics.get('modularity', 0)}")
            print(f"平均路径长度: {metrics.get('average_path_length', 0)}")

        if data.get('nodes'):
            print("\n前3个节点:")
            for node in data['nodes'][:3]:
                print(f"  ID: {node['id']}, 立场: {node['stance']}")

        if data.get('edges'):
            print("\n前3条边:")
            for edge in data['edges'][:3]:
                print(f"  {edge['from']} -> {edge['to']}")

    except Exception as e:
        print(f"测试失败: {e}")

if __name__ == "__main__":
    test_network_data()
