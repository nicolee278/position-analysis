# WebA - 微博回声室效应与舆论极化分析系统

## 项目简介

WebA 是一个基于 Python 开发的微博数据采集、分析与可视化系统，主要用于研究社交媒体中的回声室效应和舆论极化现象。该系统能够采集微博话题数据，分析用户互动网络，识别用户立场，并通过直观的可视化界面展示分析结果。

## 功能特性

### 1. 数据采集模块

- 支持指定话题的微博数据采集
- 自动采集用户基础信息、互动行为和文本内容
- 支持多页采集和自动重试机制
- 数据自动保存为 JSON 格式

### 2. 数据处理模块

- 用户 ID 匿名化处理
- 文本内容清洗与预处理
- 数据批量导入数据库
- 支持 JSON 数据导入功能

### 3. 立场检测模块

- 基于 SnowNLP 情感分析的立场识别
- 关键词匹配增强立场检测精度
- 支持单文本和批量立场检测
- 置信度评分与立场分布统计

### 4. 网络分析模块

- 用户互动网络构建
- 网络结构特征分析
- 模块度与同质性分析
- 跨群传播率计算

### 5. 实时话题分析模块

- 话题热度动态追踪
- 舆论倾向实时监测
- 互动网络演化分析
- 异常传播模式检测

### 6. 可视化界面

- 响应式设计，支持多设备访问
- 数据概览统计卡片
- 立场分布与互动类型图表
- 用户列表与网络可视化
- 话题对比分析功能

## 技术栈

### 后端

- Python 3.10+
- Flask 2.0+
- SQLAlchemy 2.0+
- SQLite 3
- Pandas
- SnowNLP
- NetworkX

### 前端

- HTML5, CSS3, JavaScript (ES6+)
- Bootstrap 5
- Chart.js
- D3.js

### 数据采集

- Requests
- BeautifulSoup4
- FakeUserAgent

## 快速启动

### Windows 用户快速启动

1. **直接运行启动脚本**

   - 双击运行项目根目录下的 `start.bat` 文件
   - 等待依赖安装和服务启动完成
   - 打开浏览器访问 `http://127.0.0.1:5000`

2. **手动快速启动**

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 初始化数据库
python src/backend/database.py

# 3. 启动应用
python src/frontend/app.py
```

### Linux/macOS 用户快速启动

1. **手动快速启动**

```bash
# 1. 安装依赖
pip3 install -r requirements.txt

# 2. 初始化数据库
python3 src/backend/database.py

# 3. 启动应用
python3 src/frontend/app.py
```

### 注意事项

- 首次启动会自动安装所需依赖（如果未安装）
- 数据库初始化会创建必要的数据表
- 默认端口为 5000，可在 `config/config.py` 中修改

## 安装与部署

### 环境要求

- Python 3.10 或更高版本
- Windows/Linux/macOS

### 安装步骤

1. **克隆项目**

```bash
git clone <项目仓库地址>
cd WebA
```

2. **创建虚拟环境（可选但推荐）**

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Linux/macOS
python3 -m venv venv
source venv/bin/activate
```

3. **安装依赖**

```bash
pip install -r requirements.txt
```

4. **配置系统**

- 编辑 `config/config.py` 文件，根据需要调整配置参数
- 确保数据存储目录存在：`data/raw/`, `data/processed/`, `logs/`

5. **初始化数据库**

```bash
python src/backend/database.py
```

6. **启动应用**

```bash
python src/frontend/app.py
```

7. **访问系统**
   - 打开浏览器，访问 `http://127.0.0.1:5000`

## 使用说明

### 数据采集

1. **通过前端界面采集**

   - 进入系统概览页面
   - 在"话题输入"框中输入要采集的话题（如：`#微博回声室效应#`）
   - 点击"开始采集"按钮
   - 系统将自动采集话题数据并导入数据库

2. **通过命令行采集**

```bash
python src/data_collection/weibo_crawler.py
```

### 数据导入

1. **CSV 文件自动导入**

   - 将 CSV 文件放入 `weibo_data/` 目录
   - 系统会自动检测并导入到数据库
   - 支持微博数据和评论数据 CSV 文件
   - 查看 `csv_watcher.log` 了解导入进度

2. **JSON 数据导入**

   - 进入系统概览页面
   - 点击"导入 JSON 数据"按钮
   - 选择要导入的 JSON 文件
   - 系统将自动解析并导入数据

3. **启动自动监控服务**

```bash
# Windows
start_watcher.bat

# Linux/macOS
python csv_watcher.py
```

### 数据分析

1. **数据概览**

   - 查看总用户数、总互动数、总文本数等基础统计
   - 查看立场分布和互动类型分布图表

2. **网络分析**

   - 进入网络可视化页面
   - 选择话题和时间范围
   - 查看用户互动网络结构
   - 分析模块度、同质性等网络特征

3. **极化指标**
   - 进入极化指标页面
   - 查看回声室效应和舆论极化程度
   - 分析跨群传播和信息流动情况

## 项目结构

```
WebA/
├── config/                    # 配置文件目录
│   ├── config.py              # 主配置文件
│   ├── chinese_stopwords.txt  # 中文停用词表
│   └── user_agents.txt        # User-Agent列表
├── data/                      # 数据存储目录
│   ├── raw/                   # 原始数据
│   ├── processed/             # 预处理后的数据
│   ├── data_dictionary.md     # 数据字典
│   └── weibo_analysis.db      # SQLite数据库文件
├── logs/                      # 日志文件目录
├── reports/                   # 分析报告目录
├── src/                       # 源代码目录
│   ├── backend/               # 后端模块
│   │   ├── database.py        # 数据库管理
│   │   └── create_tables.sql  # 数据库表结构
│   ├── data_collection/       # 数据采集模块
│   │   └── weibo_crawler.py   # 微博爬虫
│   ├── data_preprocessing/    # 数据预处理模块
│   │   └── preprocessor.py    # 文本预处理
│   ├── data_processing/       # 数据处理模块
│   │   └── data_importer.py   # 数据导入器
│   ├── frontend/              # 前端模块
│   │   ├── app.py             # Flask应用
│   │   ├── templates/         # HTML模板
│   │   └── static/            # 静态资源
│   ├── network_analysis/      # 网络分析模块
│   │   └── network_analyzer.py# 网络分析器
│   ├── real_time_analysis/    # 实时分析模块
│   │   └── topic_analyzer.py  # 话题分析器
│   └── stance_detection/      # 立场检测模块
│       └── stance_detector.py # 立场检测器
├── requirements.txt           # 依赖列表
├── README.md                  # 项目说明文档
└── 项目报告.md                 # 项目报告
```

## 核心模块说明

### 1. 数据库管理 (database.py)

- 提供数据库连接与会话管理
- 实现 4 个核心数据表：用户信息、互动数据、文本内容、用户立场
- 提供数据插入、查询、统计等基本操作
- 支持事务处理和异常处理

### 2. 微博爬虫 (weibo_crawler.py)

- 模拟浏览器行为采集微博数据
- 支持话题搜索和用户信息采集
- 实现请求延迟和随机 User-Agent
- 自动处理页面分页和数据解析

### 3. 数据导入器 (data_importer.py)

- 实现 JSON 数据到数据库的转换
- 支持用户 ID 匿名化
- 提供批量导入功能
- 数据完整性检查与错误处理

### 4. 立场检测器 (stance_detector.py)

- 基于 SnowNLP 的情感分析
- 关键词匹配增强识别精度
- 支持用户整体立场分析
- 置信度评分与结果存储

### 5. 网络分析器 (network_analyzer.py)

- 构建用户互动网络
- 计算网络结构指标
- 检测社区结构
- 分析同质性和跨群传播

### 6. Flask 应用 (app.py)

- 提供 RESTful API 接口
- 渲染前端页面
- 整合所有分析模块
- 处理用户请求和响应

## 开发指南

### 代码规范

- 遵循 PEP 8 代码风格
- 函数和类使用文档字符串
- 重要逻辑添加注释说明
- 使用有意义的变量和函数命名

### 模块扩展

1. **添加新的数据源**

   - 在`data_collection/`目录下创建新的爬虫类
   - 实现数据采集和解析逻辑
   - 确保输出格式与现有模块兼容

2. **扩展立场检测算法**

   - 修改`stance_detection/stance_detector.py`
   - 添加新的立场检测方法
   - 更新立场检测接口

3. **添加新的可视化图表**
   - 在`frontend/templates/`中添加新的模板文件
   - 在`frontend/static/js/`中添加图表渲染逻辑
   - 在`app.py`中添加对应的路由

### 测试

- 确保所有核心功能都有单元测试
- 定期运行集成测试
- 测试数据与生产数据分离

## 贡献规范

1. **分支管理**

   - 使用`main`分支作为稳定版本
   - 使用`dev`分支作为开发版本
   - 功能开发创建新的特性分支

2. **提交规范**

   - 提交信息使用中文
   - 格式：`[模块名称] 简短描述`
   - 例如：`[爬虫] 修复话题采集分页问题`

3. **代码审查**
   - 新功能提交前进行代码审查
   - 确保代码质量和性能
   - 遵循项目代码规范

## 许可证

本项目采用 MIT 许可证，详见 LICENSE 文件。

## 联系方式

- 项目负责人：[负责人姓名]
- 技术支持：[技术支持邮箱]
- 项目地址：[项目仓库地址]

## 更新日志

### v1.0.0 (2024-05-05)

- 项目初始化
- 完成核心功能开发
- 发布第一个稳定版本

### v1.1.0 (2024-06-15)

- 优化微博爬虫性能
- 改进立场检测算法
- 添加实时话题分析功能

### v1.2.0 (2024-07-20)

- 完善前端可视化界面
- 添加网络分析模块
- 优化数据库查询性能

---

**WebA 项目组**

_最后更新：2024-07-20_
