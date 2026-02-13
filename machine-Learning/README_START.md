# 安居客房价预测 - 启动说明

## 项目结构

```
machine-Learning/
├── api_server.py              # FastAPI 后端服务器
├── data_cleaning.py           # 数据清洗脚本
├── house_price_predictor.py   # 机器学习训练脚本
├── requirements.txt            # Python 依赖
├── frontend/                  # Vue3 前端
│   ├── src/
│   │   ├── views/         # 页面组件
│   │   ├── api/           # API封装
│   │   ├── router/         # 路由配置
│   │   ├── App.vue         # 根组件
│   │   └── main.ts         # 入口文件
│   └── package.json
└── results/                   # 训练结果输出
```

## 启动步骤

### 1. 启动后端服务器

```bash
cd machine-Learning

# 安装 Python 依赖（首次运行）
py -m pip install fastapi uvicorn

# 启动服务器
py api_server.py
```

服务器将在 http://localhost:8000 启动

### 2. 启动前端开发服务器

```bash
cd machine-Learning/frontend

# 首次运行需要安装依赖
npm install

# 启动开发服务器
npm run dev
```

前端将在 http://localhost:5173 启动

### 3. 访问应用

在浏览器中打开: http://localhost:5173

---

## 功能使用流程

### 流程1：数据清洗

1. 打开首页，点击「数据清洗」卡片
2. 点击「开始清洗」按钮
3. 等待清洗完成
4. 查看输出日志和结果

### 流程2：模型训练

1. 打开首页，点击「模型训练」卡片
2. 确保已先完成数据清洗
3. 点击「开始训练」按钮
4. 等待训练完成（1-3分钟）
5. 查看模型对比结果
6. 点击「查看详细结果」进入结果页面

### 流程3：房价预测

1. 打开首页，点击「房价预测」卡片
2. 填写房屋信息：
   - 建筑面积（㎡）
   - 房屋朝向
   - 室数
   - 建造年份
3. 点击「预测价格」按钮
4. 查看预测结果（单价和总价）

### 流程4：查看结果

1. 打开首页，点击「结果展示」卡片
2. 查看模型评估对比表
3. 查看可视化图表
4. 可重新训练或刷新结果

---

## API 文档

后端启动后，访问 http://localhost:8000/docs 查看自动生成的API文档

---

## 技术栈

- **前端**: Vue3 + TypeScript + Vite + Element Plus + SCSS
- **后端**: Python + FastAPI
- **机器学习**: scikit-learn + pandas + matplotlib
