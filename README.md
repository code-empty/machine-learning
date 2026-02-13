# machine-learning 项目总览

这是一个包含 **安居客数据爬取 + 数据清洗 + 模型训练 + Web 可视化预测** 的完整项目。

## 目录结构

```text
machine-learning/
├── crawler/                  # 爬虫模块
│   └── anjuke_scraper.py
├── machine-Learning/         # 主应用（后端 + 前端 + 训练脚本）
│   ├── api_server.py         # FastAPI 后端
│   ├── data_cleaning.py      # 数据清洗脚本
│   ├── house_price_predictor.py  # 模型训练脚本
│   ├── requirements.txt      # Python 依赖
│   ├── frontend/             # Vue3 前端
│   ├── trained_models/       # 训练产物
│   └── results/              # 图表和评估结果
└── xuni/                     # Python 虚拟环境（本地）
```

## 快速开始

### 1) 安装后端依赖

```bash
cd machine-Learning
py -m pip install -r requirements.txt
```

### 2) 启动后端

```bash
cd machine-Learning
py api_server.py
```

后端地址：http://localhost:8000  
API 文档：http://localhost:8000/docs

### 3) 启动前端

```bash
cd machine-Learning/frontend
npm install
npm run dev
```

前端地址：http://localhost:5173

## 使用流程

1. （可选）先运行爬虫采集数据：`crawler/anjuke_scraper.py`
2. 在前端执行“数据清洗”
3. 执行“模型训练”
4. 在“房价预测”页面进行预测

## 说明

- `machine-Learning/README.md`：子项目详细启动说明
- 根目录本 README 主要用于总览和快速导航
