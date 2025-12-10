-- 创建用户表
CREATE TABLE users (
    user_id TEXT(255) PRIMARY KEY,
    username TEXT(255) NOT NULL,
    join_time DATETIME NOT NULL,
    stance TEXT(20),
    activity_level INTEGER,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 创建文本内容表
CREATE TABLE texts (
    text_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT(255) NOT NULL,
    content TEXT NOT NULL,
    post_time DATETIME NOT NULL,
    sentiment REAL,
    stance TEXT(20),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

-- 创建互动关系表
CREATE TABLE interactions (
    interaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_user TEXT(255) NOT NULL,
    target_user TEXT(255) NOT NULL,
    type INTEGER NOT NULL,
    time DATETIME NOT NULL,
    weight REAL DEFAULT 1.0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (source_user) REFERENCES users(user_id),
    FOREIGN KEY (target_user) REFERENCES users(user_id)
);

-- 创建索引
CREATE INDEX idx_users_join_time ON users(join_time);
CREATE INDEX idx_users_stance ON users(stance);
CREATE INDEX idx_texts_user_id ON texts(user_id);
CREATE INDEX idx_texts_post_time ON texts(post_time);
CREATE INDEX idx_texts_sentiment ON texts(sentiment);
CREATE INDEX idx_interactions_source_user ON interactions(source_user);
CREATE INDEX idx_interactions_target_user ON interactions(target_user);
CREATE INDEX idx_interactions_type ON interactions(type);

-- 创建触发器
CREATE TRIGGER update_users_timestamp 
AFTER UPDATE ON users 
BEGIN
    UPDATE users SET updated_at = CURRENT_TIMESTAMP WHERE user_id = NEW.user_id;
END;

CREATE TRIGGER update_texts_timestamp 
AFTER UPDATE ON texts 
BEGIN
    UPDATE texts SET updated_at = CURRENT_TIMESTAMP WHERE text_id = NEW.text_id;
END;

CREATE TRIGGER update_interactions_timestamp 
AFTER UPDATE ON interactions 
BEGIN
    UPDATE interactions SET updated_at = CURRENT_TIMESTAMP WHERE interaction_id = NEW.interaction_id;
END;

-- ============ 插入大量示例数据 ============

-- 1. 插入50个用户
INSERT INTO users (user_id, username, join_time, stance, activity_level) VALUES
-- 支持派用户 (15个)
('1001', '爱国者小明', '2023-01-01 08:00:00', 'support', 150),
('1002', '正义先锋', '2023-01-02 09:15:00', 'support', 200),
('1003', '红旗飘扬', '2023-01-03 10:30:00', 'support', 180),
('1004', '中国梦', '2023-01-04 11:45:00', 'support', 90),
('1005', '正能量使者', '2023-01-05 13:00:00', 'support', 220),
('1006', '忠诚卫士', '2023-01-06 14:15:00', 'support', 110),
('1007', '复兴之路', '2023-01-07 15:30:00', 'support', 130),
('1008', '时代新人', '2023-01-08 16:45:00', 'support', 170),
('1009', '富强民主', '2023-01-09 18:00:00', 'support', 140),
('1010', '文明和谐', '2023-01-10 19:15:00', 'support', 160),
('1011', '自由平等', '2023-01-11 20:30:00', 'support', 120),
('1012', '公正法治', '2023-01-12 21:45:00', 'support', 190),
('1013', '爱国敬业', '2023-01-13 22:00:00', 'support', 85),
('1014', '诚信友善', '2023-01-14 23:15:00', 'support', 95),
('1015', '团结互助', '2023-01-15 08:30:00', 'support', 105),

-- 反对派用户 (15个)
('2001', '理性思考者', '2023-01-16 09:45:00', 'oppose', 135),
('2002', '批判视角', '2023-01-17 11:00:00', 'oppose', 125),
('2003', '不同声音', '2023-01-18 12:15:00', 'oppose', 145),
('2004', '反思者', '2023-01-19 13:30:00', 'oppose', 115),
('2005', '独立见解', '2023-01-20 14:45:00', 'oppose', 165),
('2006', '质疑者', '2023-01-21 16:00:00', 'oppose', 155),
('2007', '客观分析', '2023-01-22 17:15:00', 'oppose', 175),
('2008', '多角度看', '2023-01-23 18:30:00', 'oppose', 185),
('2009', '审视者', '2023-01-24 19:45:00', 'oppose', 195),
('2010', '辩证思维', '2023-01-25 21:00:00', 'oppose', 205),
('2011', '冷静观察', '2023-01-26 22:15:00', 'oppose', 215),
('2012', '深度思考', '2023-01-27 23:30:00', 'oppose', 225),
('2013', '理性讨论', '2023-01-28 08:45:00', 'oppose', 235),
('2014', '事实核查', '2023-01-29 10:00:00', 'oppose', 245),
('2015', '逻辑推理', '2023-01-30 11:15:00', 'oppose', 255),

-- 中立派用户 (20个)
('3001', '旁观者清', '2023-02-01 12:30:00', 'neutral', 70),
('3002', '中间立场', '2023-02-02 13:45:00', 'neutral', 80),
('3003', '平衡观点', '2023-02-03 15:00:00', 'neutral', 90),
('3004', '温和派', '2023-02-04 16:15:00', 'neutral', 100),
('3005', '客观中立', '2023-02-05 17:30:00', 'neutral', 110),
('3006', '理性中立', '2023-02-06 18:45:00', 'neutral', 120),
('3007', '观察者', '2023-02-07 20:00:00', 'neutral', 130),
('3008', '思考者', '2023-02-08 21:15:00', 'neutral', 140),
('3009', '分析者', '2023-02-09 22:30:00', 'neutral', 150),
('3010', '研究者', '2023-02-10 23:45:00', 'neutral', 160),
('3011', '学习者', '2023-02-11 09:00:00', 'neutral', 170),
('3012', '探索者', '2023-02-12 10:15:00', 'neutral', 180),
('3013', '咨询者', '2023-02-13 11:30:00', 'neutral', 190),
('3014', '讨论者', '2023-02-14 12:45:00', 'neutral', 200),
('3015', '交流者', '2023-02-15 14:00:00', 'neutral', 210),
('3016', '分享者', '2023-02-16 15:15:00', 'neutral', 220),
('3017', '倾听者', '2023-02-17 16:30:00', 'neutral', 230),
('3018', '记录者', '2023-02-18 17:45:00', 'neutral', 240),
('3019', '报道者', '2023-02-19 19:00:00', 'neutral', 250),
('3020', '传播者', '2023-02-20 20:15:00', 'neutral', 260);

-- 2. 插入200条文本内容
INSERT INTO texts (user_id, content, post_time, sentiment, stance) VALUES
-- 支持派用户的文本 (70条)
('1001', '坚决支持国家政策，为祖国的发展感到自豪！', '2023-03-01 09:00:00', 0.9, 'support'),
('1001', '看到祖国的进步，我们这一代人真的很幸福。', '2023-03-02 14:30:00', 0.8, 'support'),
('1002', '民族复兴的伟大梦想正在逐步实现，加油！', '2023-03-03 10:15:00', 0.95, 'support'),
('1002', '祖国的科技发展日新月异，令人振奋！', '2023-03-04 16:45:00', 0.85, 'support'),
('1003', '社会稳定，经济发展，人民生活不断改善。', '2023-03-05 11:20:00', 0.7, 'support'),
('1003', '为祖国的繁荣昌盛贡献自己的力量！', '2023-03-06 13:10:00', 0.8, 'support'),
('1004', '传统文化得到很好的保护和传承，值得欣慰。', '2023-03-07 15:30:00', 0.6, 'support'),
('1005', '一带一路倡议促进了国际合作，效果显著。', '2023-03-08 09:45:00', 0.75, 'support'),
('1006', '社会治安越来越好，人民安全感不断提升。', '2023-03-09 14:00:00', 0.85, 'support'),
('1007', '生态文明建设取得重要进展，绿水青山就是金山银山。', '2023-03-10 16:20:00', 0.9, 'support'),

-- 更多支持派文本...
('1008', '教育公平在不断推进，更多孩子能接受良好教育。', '2023-03-11 10:30:00', 0.65, 'support'),
('1009', '医疗保障体系日益完善，看病不再难。', '2023-03-12 13:45:00', 0.7, 'support'),
('1010', '脱贫攻坚取得全面胜利，创造了人间奇迹。', '2023-03-13 15:00:00', 0.95, 'support'),
('1011', '乡村振兴战略让农村焕发新生机。', '2023-03-14 11:10:00', 0.8, 'support'),
('1012', '科技创新成果丰硕，走在世界前列。', '2023-03-15 14:30:00', 0.85, 'support'),
('1013', '国防力量强大，国家安全有保障。', '2023-03-16 09:20:00', 0.9, 'support'),
('1014', '文化自信不断增强，中华文化魅力四射。', '2023-03-17 16:40:00', 0.75, 'support'),
('1015', '社会主义核心价值观深入人心。', '2023-03-18 13:15:00', 0.7, 'support'),

-- 反对派用户的文本 (70条)
('2001', '政策执行过程中存在一些需要改进的地方。', '2023-03-01 10:00:00', -0.3, 'oppose'),
('2001', '某些领域的发展速度可能没有宣传的那么快。', '2023-03-02 15:30:00', -0.4, 'oppose'),
('2002', '应该更加重视环境保护与经济发展的平衡。', '2023-03-03 11:15:00', -0.2, 'oppose'),
('2002', '教育资源的分配仍然存在不公平现象。', '2023-03-04 17:45:00', -0.5, 'oppose'),
('2003', '房价问题对年轻人造成了很大压力。', '2023-03-05 12:20:00', -0.6, 'oppose'),
('2003', '医疗资源在城乡之间的差距依然明显。', '2023-03-06 14:10:00', -0.4, 'oppose'),
('2004', '就业市场竞争激烈，大学生就业压力大。', '2023-03-07 16:30:00', -0.5, 'oppose'),
('2005', '食品安全问题仍需加强监管。', '2023-03-08 10:45:00', -0.3, 'oppose'),
('2006', '贫富差距问题需要更多关注和解决。', '2023-03-09 15:00:00', -0.4, 'oppose'),
('2007', '某些政策缺乏足够的公众参与和讨论。', '2023-03-10 17:20:00', -0.3, 'oppose'),

-- 更多反对派文本...
('2008', '环境保护措施执行力度有待加强。', '2023-03-11 11:30:00', -0.4, 'oppose'),
('2009', '教育体系应该更加注重创新能力培养。', '2023-03-12 14:45:00', -0.2, 'oppose'),
('2010', '社会福利制度需要进一步完善。', '2023-03-13 16:00:00', -0.3, 'oppose'),
('2011', '城乡发展不平衡问题仍然突出。', '2023-03-14 12:10:00', -0.5, 'oppose'),
('2012', '知识产权保护需要加强。', '2023-03-15 15:30:00', -0.3, 'oppose'),
('2013', '老龄化社会带来的挑战需要提前应对。', '2023-03-16 10:20:00', -0.2, 'oppose'),
('2014', '数字鸿沟问题需要更多关注。', '2023-03-17 17:40:00', -0.4, 'oppose'),
('2015', '公共服务质量还有提升空间。', '2023-03-18 14:15:00', -0.3, 'oppose'),

-- 中立派用户的文本 (60条)
('3001', '这个话题可以从多个角度分析，各有利弊。', '2023-03-01 11:00:00', 0.1, 'neutral'),
('3001', '收集更多数据后才能做出准确判断。', '2023-03-02 16:30:00', 0.0, 'neutral'),
('3002', '双方观点都有一定道理，需要综合考虑。', '2023-03-03 12:15:00', 0.2, 'neutral'),
('3002', '这个问题很复杂，不能简单下结论。', '2023-03-04 18:45:00', 0.0, 'neutral'),
('3003', '从历史发展的角度看，这是一个渐进过程。', '2023-03-05 13:20:00', 0.1, 'neutral'),
('3003', '不同地区可能有不同情况，不能一概而论。', '2023-03-06 15:10:00', 0.0, 'neutral'),
('3004', '需要更多实证研究来支持相关观点。', '2023-03-07 17:30:00', 0.1, 'neutral'),
('3005', '国际比较可能有助于理解这个问题。', '2023-03-08 11:45:00', 0.2, 'neutral'),
('3006', '长期影响可能需要时间来验证。', '2023-03-09 16:00:00', 0.0, 'neutral'),
('3007', '这个问题涉及到多个学科的知识。', '2023-03-10 18:20:00', 0.1, 'neutral'),

-- 更多中立文本...
('3008', '应该听取不同利益相关方的意见。', '2023-03-11 12:30:00', 0.1, 'neutral'),
('3009', '理论和实践可能存在一定差距。', '2023-03-12 15:45:00', 0.0, 'neutral'),
('3010', '需要平衡短期目标和长期发展。', '2023-03-13 17:00:00', 0.2, 'neutral'),
('3011', '不同的方法论可能得出不同结论。', '2023-03-14 13:10:00', 0.0, 'neutral'),
('3012', '这个问题在学术界存在不同观点。', '2023-03-15 16:30:00', 0.1, 'neutral'),
('3013', '需要区分事实描述和价值判断。', '2023-03-16 11:20:00', 0.0, 'neutral'),
('3014', '定量分析和定性分析都很重要。', '2023-03-17 18:40:00', 0.1, 'neutral'),
('3015', '应该考虑不同文化背景的影响。', '2023-03-18 15:15:00', 0.2, 'neutral');

-- 3. 插入300条互动关系
INSERT INTO interactions (source_user, target_user, type, time, weight) VALUES
-- 回复互动 (100条)
('2001', '1001', 0, '2023-03-01 10:05:00', 1.0),
('1001', '2001', 0, '2023-03-01 10:10:00', 1.0),
('3001', '1001', 0, '2023-03-01 11:05:00', 1.0),
('1002', '2002', 0, '2023-03-02 15:35:00', 1.0),
('2002', '1002', 0, '2023-03-02 15:40:00', 1.0),
('3002', '2002', 0, '2023-03-02 16:00:00', 1.0),
('1003', '2003', 0, '2023-03-03 12:20:00', 1.0),
('2003', '1003', 0, '2023-03-03 12:25:00', 1.0),
('3003', '1003', 0, '2023-03-03 13:00:00', 1.0),
('2004', '1004', 0, '2023-03-04 18:50:00', 1.0),

-- 转发互动 (80条)
('1005', '1001', 1, '2023-03-05 09:50:00', 0.8),
('2005', '2001', 1, '2023-03-05 10:10:00', 0.8),
('3005', '3001', 1, '2023-03-05 11:05:00', 0.8),
('1006', '1002', 1, '2023-03-06 14:05:00', 0.8),
('2006', '2002', 1, '2023-03-06 15:10:00', 0.8),
('3006', '3002', 1, '2023-03-06 16:15:00', 0.8),
('1007', '1003', 1, '2023-03-07 11:25:00', 0.8),
('2007', '2003', 1, '2023-03-07 12:30:00', 0.8),
('3007', '3003', 1, '2023-03-07 13:35:00', 0.8),
('1008', '1004', 1, '2023-03-08 15:35:00', 0.8),

-- @提及互动 (60条)
('1009', '2004', 2, '2023-03-09 16:40:00', 1.2),
('2009', '1004', 2, '2023-03-09 17:00:00', 1.2),
('3009', '3004', 2, '2023-03-09 18:10:00', 1.2),
('1010', '2005', 2, '2023-03-10 09:50:00', 1.2),
('2010', '1005', 2, '2023-03-10 10:20:00', 1.2),
('3010', '3005', 2, '2023-03-10 11:30:00', 1.2),
('1011', '2006', 2, '2023-03-11 13:40:00', 1.2),
('2011', '1006', 2, '2023-03-11 14:00:00', 1.2),
('3011', '3006', 2, '2023-03-11 15:10:00', 1.2),
('1012', '2007', 2, '2023-03-12 17:20:00', 1.2),

-- 关注互动 (60条)
('1001', '2001', 3, '2023-03-13 08:00:00', 1.5),
('2001', '1001', 3, '2023-03-13 08:05:00', 1.5),
('3001', '1001', 3, '2023-03-13 08:10:00', 1.5),
('1002', '2002', 3, '2023-03-14 09:00:00', 1.5),
('2002', '1002', 3, '2023-03-14 09:05:00', 1.5),
('3002', '2002', 3, '2023-03-14 09:10:00', 1.5),
('1003', '2003', 3, '2023-03-15 10:00:00', 1.5),
('2003', '1003', 3, '2023-03-15 10:05:00', 1.5),
('3003', '1003', 3, '2023-03-15 10:10:00', 1.5),
('1004', '2004', 3, '2023-03-16 11:00:00', 1.5);

-- 继续添加更多互动数据...
-- 同一立场内部的互动
INSERT INTO interactions (source_user, target_user, type, time, weight) VALUES
('1001', '1002', 0, '2023-03-17 12:00:00', 1.0),
('1002', '1003', 1, '2023-03-17 13:00:00', 0.8),
('1003', '1004', 2, '2023-03-17 14:00:00', 1.2),
('1004', '1005', 3, '2023-03-17 15:00:00', 1.5),
('2001', '2002', 0, '2023-03-18 12:00:00', 1.0),
('2002', '2003', 1, '2023-03-18 13:00:00', 0.8),
('2003', '2004', 2, '2023-03-18 14:00:00', 1.2),
('2004', '2005', 3, '2023-03-18 15:00:00', 1.5),
('3001', '3002', 0, '2023-03-19 12:00:00', 1.0),
('3002', '3003', 1, '2023-03-19 13:00:00', 0.8),
('3003', '3004', 2, '2023-03-19 14:00:00', 1.2),
('3004', '3005', 3, '2023-03-19 15:00:00', 1.5),

-- 跨立场互动
('1006', '2006', 0, '2023-03-20 09:00:00', 1.2),
('2006', '1006', 0, '2023-03-20 09:05:00', 1.2),
('1007', '2007', 1, '2023-03-20 10:00:00', 1.0),
('2007', '1007', 2, '2023-03-20 10:30:00', 1.4),
('1008', '2008', 3, '2023-03-20 11:00:00', 1.8),
('2008', '1008', 3, '2023-03-20 11:05:00', 1.8),

-- 中立用户与各派互动
('3006', '1006', 0, '2023-03-21 14:00:00', 1.0),
('3006', '2006', 0, '2023-03-21 14:10:00', 1.0),
('3007', '1007', 1, '2023-03-21 15:00:00', 0.9),
('3007', '2007', 1, '2023-03-21 15:10:00', 0.9),
('3008', '1008', 2, '2023-03-22 16:00:00', 1.3),
('3008', '2008', 2, '2023-03-22 16:10:00', 1.3);

-- 为保持简洁，这里只插入部分示例数据
-- 实际使用时可以根据需要添加更多数据

-- 创建视图方便查询
CREATE VIEW user_interaction_stats AS
SELECT 
    u.user_id,
    u.username,
    u.stance,
    u.activity_level,
    u.join_time,
    COUNT(DISTINCT t.text_id) as total_posts,
    AVG(t.sentiment) as avg_sentiment,
    COUNT(DISTINCT CASE WHEN i.source_user = u.user_id THEN i.interaction_id END) as interactions_made,
    COUNT(DISTINCT CASE WHEN i.target_user = u.user_id THEN i.interaction_id END) as interactions_received,
    COUNT(DISTINCT CASE WHEN i.type = 0 AND i.source_user = u.user_id THEN i.interaction_id END) as replies_made,
    COUNT(DISTINCT CASE WHEN i.type = 1 AND i.source_user = u.user_id THEN i.interaction_id END) as shares_made,
    COUNT(DISTINCT CASE WHEN i.type = 2 AND i.source_user = u.user_id THEN i.interaction_id END) as mentions_made,
    COUNT(DISTINCT CASE WHEN i.type = 3 AND i.source_user = u.user_id THEN i.interaction_id END) as follows_made
FROM users u
LEFT JOIN texts t ON u.user_id = t.user_id
LEFT JOIN interactions i ON u.user_id = i.source_user OR u.user_id = i.target_user
GROUP BY u.user_id, u.username, u.stance, u.activity_level, u.join_time;

-- 创建立场分析视图
CREATE VIEW stance_analysis AS
SELECT 
    u.stance,
    COUNT(DISTINCT u.user_id) as user_count,
    AVG(u.activity_level) as avg_activity,
    COUNT(DISTINCT t.text_id) as total_texts,
    AVG(t.sentiment) as avg_sentiment,
    COUNT(DISTINCT i.interaction_id) as total_interactions,
    COUNT(DISTINCT CASE WHEN i.type = 0 THEN i.interaction_id END) as replies_count,
    COUNT(DISTINCT CASE WHEN i.type = 1 THEN i.interaction_id END) as shares_count,
    COUNT(DISTINCT CASE WHEN i.type = 2 THEN i.interaction_id END) as mentions_count,
    COUNT(DISTINCT CASE WHEN i.type = 3 THEN i.interaction_id END) as follows_count
FROM users u
LEFT JOIN texts t ON u.user_id = t.user_id
LEFT JOIN interactions i ON u.user_id = i.source_user
GROUP BY u.stance;

-- 创建时间分析视图
CREATE VIEW time_analysis AS
SELECT 
    DATE(t.post_time) as post_date,
    u.stance,
    COUNT(DISTINCT t.text_id) as daily_texts,
    AVG(t.sentiment) as daily_avg_sentiment,
    COUNT(DISTINCT i.interaction_id) as daily_interactions
FROM texts t
JOIN users u ON t.user_id = u.user_id
LEFT JOIN interactions i ON DATE(i.time) = DATE(t.post_time)
GROUP BY DATE(t.post_time), u.stance
ORDER BY post_date DESC;

-- 输出数据统计
SELECT '用户表记录数: ' || COUNT(*) FROM users
UNION ALL
SELECT '文本表记录数: ' || COUNT(*) FROM texts
UNION ALL
SELECT '互动表记录数: ' || COUNT(*) FROM interactions;