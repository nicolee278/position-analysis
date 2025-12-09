-- 微博回声室效应分析数据库表结构SQL脚本
-- 版本：v1.0
-- 创建时间：2024-05-05
-- 适用于SQLite数据库

-- 创建用户基础信息表
CREATE TABLE IF NOT EXISTS user_info (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    anon_user_id TEXT UNIQUE NOT NULL,
    username TEXT,
    gender TEXT,
    location TEXT,
    description TEXT,
    followers_count INTEGER DEFAULT 0,
    following_count INTEGER DEFAULT 0,
    posts_count INTEGER DEFAULT 0,
    crawl_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    
    -- 索引
    INDEX idx_user_anon_id (anon_user_id),
    INDEX idx_user_followers (followers_count),
    INDEX idx_user_crawl_time (crawl_time)
);

-- 创建互动行为表
CREATE TABLE IF NOT EXISTS interaction_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_anon_id TEXT NOT NULL,
    target_anon_id TEXT NOT NULL,
    interaction_type INTEGER NOT NULL,
    interaction_time DATETIME,
    post_id TEXT,
    weight REAL DEFAULT 1.0,
    crawl_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    
    -- 外键约束
    FOREIGN KEY (source_anon_id) REFERENCES user_info(anon_user_id),
    FOREIGN KEY (target_anon_id) REFERENCES user_info(anon_user_id),
    
    -- 索引
    INDEX idx_interaction_source (source_anon_id),
    INDEX idx_interaction_target (target_anon_id),
    INDEX idx_interaction_type (interaction_type),
    INDEX idx_interaction_post (post_id)
);

-- 创建文本内容表
CREATE TABLE IF NOT EXISTS text_content (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content_id TEXT UNIQUE NOT NULL,
    anon_user_id TEXT NOT NULL,
    content TEXT NOT NULL,
    tokenized_content TEXT,
    content_type INTEGER NOT NULL,
    post_id TEXT,
    likes INTEGER DEFAULT 0,
    publish_time DATETIME,
    crawl_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    
    -- 外键约束
    FOREIGN KEY (anon_user_id) REFERENCES user_info(anon_user_id),
    
    -- 索引
    INDEX idx_text_content_id (content_id),
    INDEX idx_text_user (anon_user_id),
    INDEX idx_text_type (content_type),
    INDEX idx_text_post (post_id)
);

-- 创建用户立场表
CREATE TABLE IF NOT EXISTS user_stance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    anon_user_id TEXT UNIQUE NOT NULL,
    stance TEXT NOT NULL,
    confidence REAL NOT NULL,
    detection_method TEXT,
    detection_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    
    -- 外键约束
    FOREIGN KEY (anon_user_id) REFERENCES user_info(anon_user_id),
    
    -- 索引
    INDEX idx_stance_user (anon_user_id),
    INDEX idx_stance_value (stance),
    INDEX idx_stance_confidence (confidence)
);

-- 插入示例数据（可选）
-- INSERT INTO user_info (anon_user_id, username, followers_count, following_count, posts_count) VALUES 
-- ('e10adc3949ba59abbe56e057f20f883e', '用户A', 100, 50, 200),
-- ('c81e728d9d4c2f636f067f89cc14862c', '用户B', 200, 100, 300);

-- INSERT INTO interaction_data (source_anon_id, target_anon_id, interaction_type, weight) VALUES 
-- ('e10adc3949ba59abbe56e057f20f883e', 'c81e728d9d4c2f636f067f89cc14862c', 0, 1.0),
-- ('c81e728d9d4c2f636f067f89cc14862c', 'e10adc3949ba59abbe56e057f20f883e', 1, 2.0);

-- 统计各表记录数
SELECT 'user_info' AS table_name, COUNT(*) AS record_count FROM user_info UNION
SELECT 'interaction_data' AS table_name, COUNT(*) AS record_count FROM interaction_data UNION
SELECT 'text_content' AS table_name, COUNT(*) AS record_count FROM text_content UNION
SELECT 'user_stance' AS table_name, COUNT(*) AS record_count FROM user_stance;
