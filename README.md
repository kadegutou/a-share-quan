# A股量化预测系统

基于 LightGBM + 37 特征 + Isotonic 校准的 A 股短期趋势预测系统，支持 Web 前端交互分析、持仓管理和每日信号推送。

## 快速开始

### 环境要求

- Python 3.10+
- Node.js 18+
- MySQL（可选，默认使用 SQLite）

### 安装

```bash
cd quant_predictor
pip install -r requirements.txt
```

### 启动

```bash
# 一键启动前后端
start.bat

# 或手动启动
python -m uvicorn api:app --host 0.0.0.0 --port 8000
cd frontend && npm install && npm run dev
```

访问 `http://localhost:5173`

### 数据库配置

复制 `.env.example` 为 `.env`，填写 MySQL 连接信息。留空则自动使用 SQLite。

## 功能

- **单股分析**：输入股票代码，生成回测报告、明日预测、交易建议
- **全市场扫描**：自动扫描 ~700 只 A 股，每日推送技术面和模型预测 Top50
- **持仓分析**：输入持仓和关注列表，生成买卖建议、止损止盈价、风险评估
- **多股对比**：自定义股票列表，并排对比技术指标
- **新手模式**：一键隐藏高级参数，白话解读预测结果

## 技术栈

| 层 | 技术 |
|------|------|
| 数据 | AKShare（东方财富/新浪双源），CSV 缓存 |
| 特征 | Pandas 向量化计算，CSI 300 市场特征 |
| 模型 | LightGBM / XGBoost / Ensemble，Isotonic 概率校准，Optuna 超参优化 |
| 后端 | FastAPI，9 个 REST 端点 |
| 前端 | React + Vite |
| 存储 | MySQL / SQLite，自动建表迁移 |
| 调度 | 后台线程定时器，每日 15:30 自动运行 |

## 项目结构

```
quant_predictor/
├── config.py             # 所有超参数和常量（数据库凭据用 .env）
├── data_fetcher.py       # 数据下载 + CSV 缓存
├── features.py           # 特征工程
├── model.py              # 模型训练 + 校准 + 优化
├── backtest.py           # 回测引擎
├── evaluator.py          # 评估指标
├── plotter.py            # 六面板回测报告
├── live_signal.py        # 每日信号生成
├── trading_advice.py     # 交易建议
├── stock_scanner.py      # 全市场趋势扫描
├── scheduler.py          # 后台定时调度
├── portfolio_manager.py  # 持仓分析引擎
├── storage.py            # 存储层入口
├── storage_mysql.py      # MySQL 后端
├── api.py                # FastAPI 后端
├── start.bat             # 一键启动脚本
└── frontend/             # React 前端
```

## API 端点

| 端点 | 说明 |
|------|------|
| `/api/health` | CSI 300 大盘健康度 |
| `/api/analyze` | 单股完整分析 |
| `/api/scan` | 趋势扫描推荐 |
| `/api/dashboard` | 全市场概览 |
| `/api/top50` | 今日 Top50 |
| `/api/compare` | 多股票对比 |
| `/api/signals` | 实时预测信号 |
| `/api/portfolio-advice` | 持仓建议 |
| `/api/history` | 历史信号查询 |

## 免责声明

⚠ 本系统仅供个人研究学习，**不构成任何投资建议**。股市有风险，投资需谨慎。使用本系统产生的任何交易盈亏与作者无关。
