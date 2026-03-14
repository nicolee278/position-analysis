#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据库管理模块
功能：使用SQLAlchemy ORM创建和管理SQLite数据库，实现4张核心表的创建和数据操作
"""

import os
import sys
import logging
import pandas as pd
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Float, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime

# 添加项目根目录到导入路径
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))
import config.config as config

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    # encoding='utf-8',
    handlers=[
        logging.FileHandler(config.LOG_FILE, encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# 创建Base类
Base = declarative_base()

# 定义数据模型
class UserInfo(Base):
    """用户基础信息表"""
    __tablename__ = 'user_info'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    anon_user_id = Column(String(32), unique=True, nullable=False, index=True)
    username = Column(String(255))
    gender = Column(String(10))
    age = Column(Integer)
    location = Column(String(100))
    description = Column(Text)
    followers_count = Column(Integer, default=0)
    following_count = Column(Integer, default=0)
    posts_count = Column(Integer, default=0)
    crawl_time = Column(DateTime, default=datetime.now)
    
    # 关系定义
    interactions_as_source = relationship('InteractionData', foreign_keys='InteractionData.source_anon_id', back_populates='source_user')
    interactions_as_target = relationship('InteractionData', foreign_keys='InteractionData.target_anon_id', back_populates='target_user')
    text_contents = relationship('TextContent', back_populates='user')
    user_stance = relationship('UserStance', back_populates='user', uselist=False)
    
    def __repr__(self):
        return f"<UserInfo(anon_user_id='{self.anon_user_id}', username='{self.username}')>"

class InteractionData(Base):
    """互动行为表"""
    __tablename__ = 'interaction_data'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    source_anon_id = Column(String(32), ForeignKey('user_info.anon_user_id'), nullable=False, index=True)
    target_anon_id = Column(String(32), ForeignKey('user_info.anon_user_id'), nullable=False, index=True)
    interaction_type = Column(Integer, nullable=False, index=True)  # 0=回复/1=转发/2=@提及/3=关注
    interaction_time = Column(DateTime)
    post_id = Column(String(100), index=True)
    weight = Column(Float, default=1.0)
    crawl_time = Column(DateTime, default=datetime.now)
    
    # 关系定义
    source_user = relationship('UserInfo', foreign_keys=[source_anon_id], back_populates='interactions_as_source')
    target_user = relationship('UserInfo', foreign_keys=[target_anon_id], back_populates='interactions_as_target')
    
    def __repr__(self):
        return f"<InteractionData(source_anon_id='{self.source_anon_id}', target_anon_id='{self.target_anon_id}', type={self.interaction_type})>"

class TextContent(Base):
    """文本内容表（帖子/评论）"""
    __tablename__ = 'text_content'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    content_id = Column(String(100), unique=True, nullable=False, index=True)  # post_id或comment_id
    anon_user_id = Column(String(32), ForeignKey('user_info.anon_user_id'), nullable=False, index=True)
    content = Column(Text, nullable=False)
    tokenized_content = Column(Text)
    content_type = Column(Integer, nullable=False, index=True)  # 0=帖子/1=评论
    post_id = Column(String(100), index=True)  # 如果是评论，关联的帖子ID
    likes = Column(Integer, default=0)
    publish_time = Column(DateTime)
    crawl_time = Column(DateTime, default=datetime.now)
    
    # 关系定义
    user = relationship('UserInfo', back_populates='text_contents')
    
    def __repr__(self):
        return f"<TextContent(content_id='{self.content_id}', type={self.content_type})>"

class UserStance(Base):
    """用户立场表"""
    __tablename__ = 'user_stance'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    anon_user_id = Column(String(32), ForeignKey('user_info.anon_user_id'), unique=True, nullable=False, index=True)
    stance = Column(String(20), nullable=False, index=True)  # support/oppose/neutral
    confidence = Column(Float, nullable=False)  # 立场置信度
    detection_method = Column(String(50))  # 立场检测方法
    detection_time = Column(DateTime, default=datetime.now)
    
    # 关系定义
    user = relationship('UserInfo', back_populates='user_stance')
    
    def __repr__(self):
        return f"<UserStance(anon_user_id='{self.anon_user_id}', stance='{self.stance}', confidence={self.confidence})>"

class DatabaseManager:
    """数据库管理类"""
    
    def __init__(self):
        """初始化数据库连接"""
        self.db_path = config.DB_PATH
        self.engine = None
        self.Session = None
        
        # 创建数据库目录
        db_dir = os.path.dirname(self.db_path)
        os.makedirs(db_dir, exist_ok=True)
    
    def connect(self):
        """连接数据库"""
        try:
            # 创建数据库引擎
            self.engine = create_engine(f'sqlite:///{self.db_path}', echo=False)
            
            # 创建会话类
            self.Session = sessionmaker(bind=self.engine)
            
            logger.info(f"成功连接数据库: {self.db_path}")
            return True
            
        except Exception as e:
            logger.error(f"数据库连接失败: {str(e)}")
            return False
    
    def create_tables(self):
        """创建数据库表"""
        try:
            Base.metadata.create_all(self.engine)
            logger.info("成功创建所有数据库表")
            return True
        except Exception as e:
            logger.error(f"创建数据库表失败: {str(e)}")
            return False
    
    def insert_user_info(self, user_data):
        """批量插入用户信息

        Args:
            user_data: 用户数据列表

        Returns:
            int: 插入成功的记录数
        """
        if not user_data:
            return 0

        from sqlalchemy.exc import IntegrityError

        session = self.Session()
        inserted_count = 0

        try:
            # 先尝试批量插入
            session.bulk_insert_mappings(UserInfo, user_data)
            session.commit()
            inserted_count = len(user_data)
            logger.info(f"成功插入{inserted_count}条用户信息")

        except IntegrityError as e:
            logger.warning(f"批量插入用户信息遇到重复键，尝试单条插入: {str(e)}")
            session.rollback()

            # 单条插入，跳过重复键
            for user in user_data:
                try:
                    session.bulk_insert_mappings(UserInfo, [user])
                    session.commit()
                    inserted_count += 1
                except IntegrityError:
                    # 跳过重复记录
                    session.rollback()
                    logger.debug(f"跳过重复用户信息记录: {user.get('anon_user_id')}")
                except Exception as single_e:
                    # 跳过其他错误
                    session.rollback()
                    logger.debug(f"跳过用户信息记录: {user.get('anon_user_id')}, 错误: {str(single_e)}")
        except Exception as e:
            logger.error(f"批量插入用户信息失败: {str(e)}")
            session.rollback()
        finally:
            session.close()

        logger.info(f"共成功插入{inserted_count}条用户信息")
        return inserted_count
    
    def insert_interaction_data(self, interaction_data):
        """批量插入互动数据
        
        Args:
            interaction_data: 互动数据列表
            
        Returns:
            int: 插入成功的记录数
        """
        if not interaction_data:
            return 0
        
        session = self.Session()
        inserted_count = 0
        
        try:
            # 使用批量插入
            session.bulk_insert_mappings(InteractionData, interaction_data)
            session.commit()
            inserted_count = len(interaction_data)
            logger.info(f"成功插入{inserted_count}条互动数据")
            
        except Exception as e:
            logger.error(f"插入互动数据失败: {str(e)}")
            session.rollback()
        finally:
            session.close()
        
        return inserted_count
    
    def insert_text_content(self, text_data):
        """批量插入文本内容
        
        Args:
            text_data: 文本数据列表
            
        Returns:
            int: 插入成功的记录数
        """
        if not text_data:
            return 0
        
        session = self.Session()
        inserted_count = 0
        
        try:
            # 数据完整性校验
            valid_texts = []
            for text in text_data:
                # 调试信息
                logger.debug(f"校验文本数据: content_id={text.get('content_id')}, content长度={len(text.get('content', ''))}, content_type={text.get('content_type')}")

                # 检查content_id和content是否为空
                if not text.get('content_id'):
                    logger.error(f"文本数据缺少content_id: {text}")
                    continue
                if not text.get('content'):
                    logger.error(f"文本数据content_id={text.get('content_id')}缺少content")
                    continue
                if text.get('content_type') not in [0, 1]:
                    logger.error(f"文本数据content_id={text.get('content_id')}content_type无效: {text.get('content_type')}")
                    continue
                valid_texts.append(text)

            logger.info(f"校验完成，有效文本数据: {len(valid_texts)}/{len(text_data)}")
            
            # 使用批量插入，处理重复键
            from sqlalchemy.exc import IntegrityError
            try:
                session.bulk_insert_mappings(TextContent, valid_texts)
                session.commit()
                inserted_count = len(valid_texts)
                logger.info(f"成功插入{inserted_count}条文本内容")
            except IntegrityError as e:
                session.rollback()
                # 单条插入，跳过重复键
                for text in valid_texts:
                    try:
                        session.bulk_insert_mappings(TextContent, [text])
                        session.commit()
                        inserted_count += 1
                        logger.info(f"单条插入成功: {text.get('content_id')}")
                    except IntegrityError:
                        # 跳过重复记录
                        session.rollback()
                        logger.info(f"跳过重复记录: {text.get('content_id')}")
                    except Exception as single_e:
                        session.rollback()
                        logger.error(f"单条插入失败: {text.get('content_id')}, 错误: {str(single_e)}")
            except Exception as e:
                logger.error(f"插入文本内容失败: {str(e)}")
                session.rollback()
        finally:
            session.close()
        
        return inserted_count
    
    def insert_user_stance(self, stance_data):
        """批量插入用户立场
        
        Args:
            stance_data: 立场数据列表
            
        Returns:
            int: 插入成功的记录数
        """
        if not stance_data:
            return 0
        
        session = self.Session()
        inserted_count = 0
        
        try:
            # 使用批量插入
            session.bulk_insert_mappings(UserStance, stance_data)
            session.commit()
            inserted_count = len(stance_data)
            logger.info(f"成功插入{inserted_count}条用户立场数据")
            
        except Exception as e:
            logger.error(f"插入用户立场数据失败: {str(e)}")
            session.rollback()
        finally:
            session.close()
        
        return inserted_count
    
    def import_from_csv(self, file_path, table_name):
        """从CSV文件导入数据到指定表
        
        Args:
            file_path: CSV文件路径
            table_name: 目标表名
            
        Returns:
            int: 导入成功的记录数
        """
        try:
            # 读取CSV文件
            df = pd.read_csv(file_path, encoding='utf-8')
            
            # 根据表名转换数据格式
            if table_name == 'user_info':
                # 转换日期格式
                if 'crawl_time' in df.columns:
                    df['crawl_time'] = pd.to_datetime(df['crawl_time'], errors='coerce')
                
                # 选择需要的列
                columns = ['anon_user_id', 'username', 'gender', 'location', 'description', 
                           'followers_count', 'following_count', 'posts_count', 'crawl_time']
                
            elif table_name == 'interaction_data':
                # 转换日期格式
                if 'interaction_time' in df.columns:
                    df['interaction_time'] = pd.to_datetime(df['interaction_time'], errors='coerce')
                if 'crawl_time' in df.columns:
                    df['crawl_time'] = pd.to_datetime(df['crawl_time'], errors='coerce')
                
                # 选择需要的列
                columns = ['source_anon_id', 'target_anon_id', 'interaction_type', 
                           'interaction_time', 'post_id', 'weight', 'crawl_time']
                
            elif table_name == 'text_content':
                # 转换日期格式
                if 'publish_time' in df.columns:
                    df['publish_time'] = pd.to_datetime(df['publish_time'], errors='coerce')
                if 'crawl_time' in df.columns:
                    df['crawl_time'] = pd.to_datetime(df['crawl_time'], errors='coerce')
                
                # 选择需要的列
                columns = ['content_id', 'anon_user_id', 'content', 'tokenized_content', 
                           'content_type', 'post_id', 'likes', 'publish_time', 'crawl_time']
                
            elif table_name == 'user_stance':
                # 转换日期格式
                if 'detection_time' in df.columns:
                    df['detection_time'] = pd.to_datetime(df['detection_time'], errors='coerce')
                
                # 选择需要的列
                columns = ['anon_user_id', 'stance', 'confidence', 'detection_method', 'detection_time']
                
            else:
                logger.error(f"不支持的表名: {table_name}")
                return 0
            
            # 过滤有效列
            df = df[[col for col in columns if col in df.columns]]
            
            # 导入数据
            df.to_sql(table_name, self.engine, if_exists='append', index=False, chunksize=1000)
            
            logger.info(f"成功从{file_path}导入{len(df)}条记录到{table_name}表")
            return len(df)
            
        except Exception as e:
            logger.error(f"从CSV导入数据失败: {str(e)}")
            return 0
    
    def get_table_stats(self):
        """获取各表的记录数统计
        
        Returns:
            dict: 各表记录数统计
        """
        from sqlalchemy import text
        session = self.Session()
        stats = {}
        
        try:
            # 使用SQL直接查询记录数，避免访问不存在的字段
            stats['user_info'] = session.execute(text("SELECT COUNT(*) FROM user_info")).scalar()
            stats['interaction_data'] = session.execute(text("SELECT COUNT(*) FROM interaction_data")).scalar()
            stats['text_content'] = session.execute(text("SELECT COUNT(*) FROM text_content")).scalar()
            stats['user_stance'] = session.execute(text("SELECT COUNT(*) FROM user_stance")).scalar()
            
            logger.info(f"数据库统计信息: {stats}")
            
        except Exception as e:
            logger.error(f"获取数据库统计失败: {str(e)}")
        finally:
            session.close()
        
        return stats
    
    def close(self):
        """关闭数据库连接"""
        if self.engine:
            self.engine.dispose()
            logger.info("数据库连接已关闭")

if __name__ == "__main__":
    # 测试数据库连接和表创建
    db_manager = DatabaseManager()
    
    if db_manager.connect():
        # 创建表
        db_manager.create_tables()
        
        # 获取统计信息
        stats = db_manager.get_table_stats()
        print(f"数据库初始化完成，各表记录数: {stats}")
        
        db_manager.close()
    else:
        print("数据库连接失败")
