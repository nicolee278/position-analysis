# -*- coding: utf-8 -*-
"""
项目配置文件
存储项目的各种配置参数
"""

import os
from datetime import datetime

# 项目根目录
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 数据存储路径
DATA_DIR = os.path.join(PROJECT_ROOT, 'data')
RAW_DATA_DIR = os.path.join(DATA_DIR, 'raw')
PROCESSED_DATA_DIR = os.path.join(DATA_DIR, 'processed')

# 日志配置
LOG_DIR = os.path.join(PROJECT_ROOT, 'logs')
LOG_FILE = os.path.join(LOG_DIR, 'crawler.log')
LOG_LEVEL = 'INFO'  # DEBUG, INFO, WARNING, ERROR, CRITICAL

# 数据库配置
DB_PATH = os.path.join(PROJECT_ROOT, 'data', 'weibo_analysis.db')
DB_URI = f'sqlite:///{DB_PATH}'

# 微博数据采集配置
WEIBO_CONFIG = {
    'BASE_URL': 'https://weibo.com',
    'SEARCH_URL': 'https://s.weibo.com/weibo',
    'USER_AGENT_FILE': os.path.join(PROJECT_ROOT, 'config', 'user_agents.txt'),
    'MAX_RETRIES': 3,
    'TIMEOUT': 10,
    'SLEEP_TIME': 2,  # 请求间隔时间（秒）
    'BATCH_SIZE': 100,  # 批量处理大小
    'MAX_POSTS': 1000,  # 最大采集帖子数
    'MAX_COMMENTS': 5000,  # 最大采集评论数
}

# 数据预处理配置
PREPROCESS_CONFIG = {
    'MIN_INTERACTIONS': 3,  # 最小互动次数（低于此值视为无效用户）
    'MAX_FOLLOWERS': 1000000,  # 最大粉丝数（过滤可能的机器人/大V）
    'STOPWORDS_FILE': os.path.join(PROJECT_ROOT, 'config', 'chinese_stopwords.txt'),
    'TEXT_MIN_LENGTH': 5,  # 文本最小长度
}

# 立场检测配置
STANCE_CONFIG = {
    'KEYWORDS': {
        'support': ['支持', '赞成', '同意', '认可', '肯定', '点赞', '好评'],
        'oppose': ['反对', '抵制', '拒绝', '否定', '批评', '差评', '抗议'],
        'neutral': ['中立', '客观', '理性', '中立态度', '不表态', '不确定']
    },
    'THRESHOLDS': {
        'support': 0.55,
        'neutral': 0.45,
        'oppose': 0.45
    },
    'CONFIDENCE_THRESHOLD': 0.6  # 立场置信度阈值
}

# 网络分析配置
NETWORK_CONFIG = {
    'MODULARITY_THRESHOLD': 0.3,  # 模块度阈值（>0.3视为存在显著同质聚集）
    'ASSORTATIVITY_THRESHOLD': 0.3,  # 同质性系数阈值（>0.3视为存在同质互动倾向）
    'CROSS_GROUP_PROPAGATION_THRESHOLD': 0.1  # 跨群传播率阈值（<10%视为信息流封闭）
}

# Flask配置
FLASK_CONFIG = {
    'SECRET_KEY': 'your-secret-key-here',
    'DEBUG': True,
    'HOST': '127.0.0.1',
    'PORT': 5000,
    'TEMPLATES_AUTO_RELOAD': True
}

# 可视化配置
VISUALIZATION_CONFIG = {
    'NETWORK_WIDTH': '100%',
    'NETWORK_HEIGHT': '600px',
    'NODE_SIZE': 20,
    'EDGE_WIDTH': 1,
    'COLORS': {
        'support': '#FF4757',  # 红色
        'oppose': '#3742FA',   # 蓝色
        'neutral': '#747D8C'   # 灰色
    }
}

# 当前时间
CURRENT_TIME = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
