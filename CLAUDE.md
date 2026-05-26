# CLAUDE.md

本文件为 Claude Code（claude.ai/code）在此仓库中工作提供指引。

**语言偏好：请始终使用中文与用户对话。**

## 运行方式

命令行（回测）：

```bash
cd quant_predictor && python main.py [股票代码] [--optimize] [--universe] [--walkforward] [--portfolio] [--select-features]
```

每日信号（实盘预测）：

```bash
cd quant_predictor && python live_signal.py [股票代码...] [--no-notify]
```

Web 前后端分离（新版，推荐）：

```bash
cd quant_predictor && start.bat
```
或手动：
```bash
# 后端
cd quant_predictor && uvicorn api:app --host 0.0.0.0 --port 8000 --reload
# 前端
cd quant_predictor/frontend && npm run dev
```

Web 图形界面（Streamlit 旧版）：

```bash
cd quant_predictor && streamlit run app.py
```

不传股票代码则默认使用 `config.py` 中的 `STOCK_CODE`（平安银行 000001）。

示例：
- `python main.py 600519 --walkforward`  对贵州茅台做滚动窗口验证
- `python live_signal.py 000001 600519`  对平安银行和贵州茅台生成明日预测信号
- `python live_signal.py`  对 `LIVE_WATCH_LIST` 中所有股票生成信号
- `python stock_scanner.py`  全市场趋势扫描
- `python stock_scanner.py 000001 600519 --full`  指定股票全模式扫描

输出文件：
- `results/backtest_report.png`（六面板回测报告）
- `results/signals.db`（SQLite 信号日志）
- `results/daily_advice_YYYYMMDD.txt`（每日交易建议日志）
- `cache/{code}.csv`（数据缓存）

## 架构

`main.py` 编排的线性流水线：

```
config.py          → 所有超参数、路径、常量（唯一配置来源）
data_fetcher.py    → AKShare 数据下载 + CSV 缓存兜底（东方财富/新浪双源）
features.py        → 37 个特征（含 KDJ/WR/布林带/ATR/CCI/MFI + 交互特征）+ CSI 300 市场特征
model.py           → LightGBM/XGBoost/Ensemble 训练（早停）+ Isotonic 概率校准 + Optuna 超参优化
backtest.py        → 多模式仓位管理 + 波动率调整 + 回撤熔断 + 止损止盈 + 信号质量跟踪 + 极端检测
evaluator.py       → 总收益/年化/最大回撤/夏普/Sortino/Calmar/胜率/盈亏比/持仓分析
plotter.py         → 六面板 matplotlib 报告（资金曲线、回撤、特征重要性、概率分布、信号质量、极端事件）
trading_advice.py  → 详细交易建议（仓位比例+止损止盈价+持股天数+决策依据+退出条件）
portfolio.py       → 多股票组合配置（等风险贡献 + 单股仓位上限）
stock_scanner.py   → 股票趋势扫描推荐（并行加载 + 大盘健康度过滤）
live_signal.py     → 每日信号生成（拉数据→特征→预测→建议→SQLite日志→桌面通知）
scheduler.py       → Python 后台调度器（每日 15:30 自动运行）
storage.py         → SQLite 信号存储（替代 CSV，支持历史查询和统计）
api.py             → FastAPI REST 后端（9 个端点）
frontend/          → React + Vite 前端
run_daily.bat      → Windows 定时任务脚本（旧版）
start.bat          → 一键启动前后端
app.py             → Streamlit Web 交互界面（旧版）
```

## API 端点（FastAPI，port 8000）

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/version` | GET | 系统版本信息 |
| `/api/status` | GET | 依赖/缓存/数据库自检 |
| `/api/health` | GET | CSI 300 大盘健康度 |
| `/api/analyze` | POST | 完整分析流水线（含交易建议） |
| `/api/scan?n=6` | GET | 股票趋势扫描推荐 |
| `/api/compare?codes=` | GET | 多股票指标对比 |
| `/api/signals?codes=` | GET | 实时预测信号（含交易建议） |
| `/api/dashboard` | GET | 全市场概览 |
| `/api/history?days=30` | GET | 历史信号查询 |

## 核心约束（不可违反）

1. **零未来函数**：`backtest.py` 通过 `prob.shift(1)` 确保第 t 天的仓位仅取决于第 t-1 天的预测。新增特征也必须仅使用当前及历史数据（`shift`、`rolling`、`pct_change` 是安全的；`shift(-1)` 则不是）。
2. **时间序列拆分**：`main.py` 按时间顺序切分（`split_idx`），禁止使用 `train_test_split`。金融数据存在时间依赖性，随机打乱是错误的。
3. **交易成本**：每次仓位变动扣除 0.1%，在 `config.py` 中配置为 `TRANSACTION_COST`。
4. **所有配置集中在 `config.py`**：其他模块不允许出现魔法数字。

## 常见调整

- 换股票：修改 `config.py` → `STOCK_CODE`（例如 `"600519"` 为贵州茅台）
- 改日期范围：修改 `config.py` → `START_DATE` / `END_DATE`
- 调模型参数：修改 `config.py` → `N_ESTIMATORS`、`MAX_DEPTH`、`LEARNING_RATE`
- 改仓位阈值：修改 `config.py` → `PROB_THRESHOLD`（默认 0.55）
- 改止损止盈：修改 `config.py` → `STOP_LOSS_PCT`（5%）/ `TAKE_PROFIT_PCT`（10%）/ `DYNAMIC_SL_TP`
- 改监控列表：修改 `config.py` → `LIVE_WATCH_LIST`
- 新增特征：在 `features.py:generate_features()` 的字典中添加新列，会自动纳入 X
- 清缓存：删除 `cache/*.csv` 强制重新从 AKShare 下载
- 前后端启动：双击 `quant_predictor/start.bat`

## 项目待办

详见 [ROADMAP.md](ROADMAP.md)
