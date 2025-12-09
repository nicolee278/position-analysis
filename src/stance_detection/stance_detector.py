#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
用户立场识别模块
功能：使用SnowNLP情感分析结合关键词匹配识别用户立场
作者：WebA项目组
时间：2024-05-05
"""

import sys
import os
import re
import string
import pandas as pd
import logging
from snownlp import SnowNLP
from typing import Dict, List, Tuple

# 添加项目根目录到导入路径
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))
import config.config as config
from src.backend.database import DatabaseManager
from sqlalchemy import text

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(config.LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class StanceDetector:
    """
    用户立场识别类
    使用SnowNLP情感分析结合关键词匹配实现用户立场识别
    """
    
    def __init__(self):
        """初始化立场检测器"""
        self.config = config
        self.keywords = config.STANCE_CONFIG['KEYWORDS']
        self.thresholds = config.STANCE_CONFIG['THRESHOLDS']
        self.confidence_threshold = config.STANCE_CONFIG['CONFIDENCE_THRESHOLD']
        self.db_manager = DatabaseManager()
        
    def preprocess_text(self, text: str) -> str:
        """
        文本预处理
        
        Args:
            text: 原始文本
            
        Returns:
            预处理后的文本
        """
        # 去除HTML标签
        text = re.sub(r'<[^>]+>', '', text)
        # 去除URL
        text = re.sub(r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\(\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+', '', text)
        # 去除数字
        text = re.sub(r'\d+', '', text)
        # 去除标点符号（使用Python标准库支持的方式）
        text = re.sub(r'[\s' + re.escape(string.punctuation) + ']+', ' ', text)
        # 去除多余空格
        text = ' '.join(text.split())
        # 转为小写
        text = text.lower()
        
        return text
    
    def keyword_matching(self, text: str) -> Dict[str, int]:
        """
        关键词匹配
        
        Args:
            text: 预处理后的文本
            
        Returns:
            各立场关键词匹配数量
        """
        matches = {
            'support': 0,
            'oppose': 0,
            'neutral': 0
        }
        
        for stance, keywords in self.keywords.items():
            for keyword in keywords:
                if keyword in text:
                    matches[stance] += 1
        
        return matches
    
    def snowlp_sentiment(self, text: str) -> float:
        """
        使用SnowNLP进行情感分析
        
        Args:
            text: 原始文本
            
        Returns:
            情感得分（0-1），越接近1越正面
        """
        try:
            s = SnowNLP(text)
            return s.sentiments
        except Exception as e:
            logger.error(f"SnowNLP情感分析失败: {e}")
            return 0.5
    
    def detect_stance(self, text: str) -> Tuple[str, float]:
        """
        检测单条文本的立场
        
        Args:
            text: 原始文本
            
        Returns:
            (立场标签, 置信度)
        """
        # 文本预处理
        processed_text = self.preprocess_text(text)
        
        # 关键词匹配
        keyword_matches = self.keyword_matching(processed_text)
        
        # SnowNLP情感分析
        sentiment_score = self.snowlp_sentiment(text)
        
        # 综合判断立场
        total_matches = sum(keyword_matches.values())
        
        # 如果有关键词匹配
        if total_matches > 0:
            # 计算各立场关键词比例
            support_ratio = keyword_matches['support'] / total_matches
            oppose_ratio = keyword_matches['oppose'] / total_matches
            neutral_ratio = keyword_matches['neutral'] / total_matches
            
            # 确定主要立场
            if support_ratio > self.thresholds['support']:
                stance = 'support'
                confidence = support_ratio * 0.7 + sentiment_score * 0.3
            elif oppose_ratio > self.thresholds['oppose']:
                stance = 'oppose'
                confidence = oppose_ratio * 0.7 + (1 - sentiment_score) * 0.3
            elif neutral_ratio > self.thresholds['neutral']:
                stance = 'neutral'
                confidence = neutral_ratio * 0.7 + (1 - abs(sentiment_score - 0.5) * 2) * 0.3
            else:
                # 情感得分主导
                if sentiment_score > 0.6:
                    stance = 'support'
                    confidence = sentiment_score
                elif sentiment_score < 0.4:
                    stance = 'oppose'
                    confidence = 1 - sentiment_score
                else:
                    stance = 'neutral'
                    confidence = 1 - abs(sentiment_score - 0.5) * 2
        else:
            # 只有情感得分
            if sentiment_score > 0.6:
                stance = 'support'
                confidence = sentiment_score
            elif sentiment_score < 0.4:
                stance = 'oppose'
                confidence = 1 - sentiment_score
            else:
                stance = 'neutral'
                confidence = 1 - abs(sentiment_score - 0.5) * 2
        
        # 确保置信度在0-1之间
        confidence = max(0, min(1, confidence))
        
        return stance, confidence
    
    def detect_user_stance(self, user_id: str) -> Tuple[str, float]:
        """
        检测用户的整体立场
        
        Args:
            user_id: 匿名用户ID
            
        Returns:
            (用户立场标签, 平均置信度)
        """
        try:
            # 从数据库获取用户的所有文本内容
            self.db_manager.connect()
            session = self.db_manager.Session()
            
            # 查询用户的所有文本
            texts = session.execute(
                text("SELECT content FROM text_content WHERE anon_user_id = :user_id"),
                {'user_id': user_id}
            ).fetchall()
            
            if not texts:
                return 'neutral', 0.5
            
            # 检测每条文本的立场
            stances = []
            confidences = []
            
            for (content,) in texts:
                stance, confidence = self.detect_stance(content)
                stances.append(stance)
                confidences.append(confidence)
            
            # 计算用户整体立场（多数投票）
            stance_counts = {
                'support': stances.count('support'),
                'oppose': stances.count('oppose'),
                'neutral': stances.count('neutral')
            }
            
            user_stance = max(stance_counts, key=stance_counts.get)
            
            # 计算平均置信度
            avg_confidence = sum(confidences) / len(confidences)
            
            return user_stance, avg_confidence
            
        except Exception as e:
            logger.error(f"检测用户立场失败: {e}")
            return 'neutral', 0.5
        finally:
            session.close()
            self.db_manager.close()
    
    def batch_detect_stances(self, texts: List[str]) -> List[Tuple[str, float]]:
        """
        批量检测立场
        
        Args:
            texts: 文本列表
            
        Returns:
            立场检测结果列表
        """
        results = []
        for text in texts:
            stance, confidence = self.detect_stance(text)
            results.append((stance, confidence))
        return results
    
    def save_stances_to_db(self, user_id: str, stance: str, confidence: float):
        """
        保存立场结果到数据库
        
        Args:
            user_id: 匿名用户ID
            stance: 立场标签
            confidence: 置信度
        """
        try:
            self.db_manager.connect()
            session = self.db_manager.Session()
            
            # 检查是否已存在该用户的立场记录
            existing = session.execute(
                text("SELECT id FROM user_stance WHERE anon_user_id = :user_id"),
                {'user_id': user_id}
            ).fetchone()
            
            if existing:
                # 更新已有记录
                session.execute(
                    text("UPDATE user_stance SET stance = :stance, confidence = :confidence WHERE anon_user_id = :user_id"),
                    {
                        'stance': stance,
                        'confidence': confidence,
                        'user_id': user_id
                    }
                )
            else:
                # 插入新记录
                session.execute(
                    text("INSERT INTO user_stance (anon_user_id, stance, confidence) VALUES (:user_id, :stance, :confidence)"),
                    {
                        'user_id': user_id,
                        'stance': stance,
                        'confidence': confidence
                    }
                )
            
            session.commit()
            logger.info(f"成功保存用户 {user_id} 的立场: {stance}, 置信度: {confidence}")
            
        except Exception as e:
            logger.error(f"保存立场结果到数据库失败: {e}")
            session.rollback()
        finally:
            session.close()
            self.db_manager.close()
    
    def process_all_users(self):
        """
        处理所有用户的立场
        """
        try:
            self.db_manager.connect()
            session = self.db_manager.Session()
            
            # 获取所有用户ID
            user_ids = session.execute(
                text("SELECT anon_user_id FROM user_info")
            ).fetchall()
            
            logger.info(f"开始处理 {len(user_ids)} 个用户的立场")
            
            for (user_id,) in user_ids:
                # 检测用户立场
                stance, confidence = self.detect_user_stance(user_id)
                
                # 保存到数据库
                self.save_stances_to_db(user_id, stance, confidence)
            
            logger.info(f"用户立场处理完成")
            
        except Exception as e:
            logger.error(f"处理所有用户立场失败: {e}")
        finally:
            session.close()
            self.db_manager.close()


# 测试代码
if __name__ == "__main__":
    # 初始化立场检测器
    detector = StanceDetector()
    
    # 测试单条文本
    test_texts = [
        "我非常支持这个政策，它对社会有很大的帮助！",
        "这个政策简直太糟糕了，完全不符合人民的利益。",
        "我觉得这个政策有好有坏，需要进一步观察。"
    ]
    
    print("=== 立场检测测试 ===")
    for text in test_texts:
        stance, confidence = detector.detect_stance(text)
        print(f"文本: {text}")
        print(f"立场: {stance}, 置信度: {confidence:.2f}")
        print("-")
    
    # 如果数据库中有数据，测试用户立场检测
    print("\n=== 用户立场检测测试 ===")
    try:
        detector.db_manager.connect()
        session = detector.db_manager.Session()
        
        # 获取前3个用户
        users = session.execute(
            text("SELECT anon_user_id FROM user_info LIMIT 3")
        ).fetchall()
        
        for (user_id,) in users:
            stance, confidence = detector.detect_user_stance(user_id)
            print(f"用户: {user_id}")
            print(f"立场: {stance}, 置信度: {confidence:.2f}")
            print("-")
        
    except Exception as e:
        logger.error(f"用户立场检测测试失败: {e}")
    finally:
        session.close()
        detector.db_manager.close()

    print("测试完成！")
