"""Centralized configuration: hyperparameters, paths, and constants for the quant prediction system."""

import os
from datetime import date
from pathlib import Path

# Load .env file if present (keeps credentials out of source control)
_env_path = Path(__file__).resolve().parent / ".env"
if _env_path.exists():
    for _line in _env_path.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip())

STOCK_CODE: str = "000001"
START_DATE: str = "20150101"
END_DATE: str = date.today().strftime("%Y%m%d")

# ── Multi-stock universe (loaded from universe module) ──
def _load_universe():
    """Lazy-load stock universe from cache or AKShare."""
    try:
        from universe import build_universe
        codes, names, sectors = build_universe()
        return codes, names, sectors
    except Exception as e:
        print(f"[Config] Universe load failed: {e}, using fallback")
        return _FALLBACK_CODES, _FALLBACK_NAMES, _FALLBACK_SECTORS


_FALLBACK_CODES = [
    "000001", "600036", "601398", "600519", "000858", "600887",
    "000063", "002415", "300750", "600276", "000538", "600104",
    "002594", "601318", "601601", "000002", "600048", "600028",
    "601857", "000651",
]
_FALLBACK_NAMES = {
    "000001": "平安银行", "600036": "招商银行", "601398": "工商银行",
    "600519": "贵州茅台", "000858": "五粮液", "600887": "伊利股份",
    "000063": "中兴通讯", "002415": "海康威视", "300750": "宁德时代",
    "600276": "恒瑞医药", "000538": "云南白药", "600104": "上汽集团",
    "002594": "比亚迪", "601318": "中国平安", "601601": "中国太保",
    "000002": "万科A", "600048": "保利发展", "600028": "中国石化",
    "601857": "中国石油", "000651": "格力电器",
}
_FALLBACK_SECTORS = {
    "000001": "bank", "600036": "bank", "601398": "bank",
    "600519": "consumer", "000858": "consumer", "600887": "consumer",
    "000063": "tech", "002415": "tech", "300750": "tech",
    "600276": "pharma", "000538": "pharma", "600104": "auto",
    "002594": "auto", "601318": "insurance", "601601": "insurance",
    "000002": "realestate", "600048": "realestate", "600028": "energy",
    "601857": "energy", "000651": "appliance",
}

_universe_codes, _universe_names, _universe_sectors = _load_universe()
STOCK_UNIVERSE: list[str] = _universe_codes
SECTOR_MAP: dict[str, str] = _universe_sectors
STOCK_NAMES: dict[str, str] = _universe_names


def get_stock_name(code: str) -> str:
    """Return Chinese name for a stock code, or the code itself if unknown."""
    name = STOCK_NAMES.get(code, "")
    if name:
        return name
    # Try AKShare as fallback
    try:
        import akshare as ak
        info = ak.stock_individual_info_em(symbol=code)
        if info is not None and not info.empty:
            name_row = info[info["item"] == "股票简称"]
            if not name_row.empty:
                return str(name_row["value"].iloc[0])
    except Exception:
        pass
    return code


def get_sector_peers(code: str, max_peers: int = 5) -> list[str]:
    """Return same-sector stocks (excluding the given code), limited to max_peers."""
    sector = SECTOR_MAP.get(code, "")
    if not sector:
        return []
    peers = [s for s in STOCK_UNIVERSE if SECTOR_MAP.get(s) == sector and s != code]
    return peers[:max_peers]

TARGET_WEIGHT: int = 1  # 1=equal weight; >1 gives target stock more emphasis

FEATURE_WINDOWS: list[int] = [5, 10, 20, 60]

TEST_SIZE: float = 0.2

# ── Walk-forward validation ──
WF_TRAIN_YEARS: int = 3      # initial training window (years)
WF_TEST_MONTHS: int = 3      # each test step (months)
WF_STEP_MONTHS: int = 3      # roll forward by this much each step
INITIAL_CAPITAL: float = 100_000.0
TRANSACTION_COST: float = 0.001

# ── Prediction target ──
FORWARD_DAYS: int = 10  # predict whether close[t+10] > close[t] (10-day trend)

# ── Model hyperparameters (defaults, overridden by Optuna when tuning) ──
N_ESTIMATORS: int = 250
MAX_DEPTH: int = 10
LEARNING_RATE: float = 0.09
SUBSAMPLE: float = 0.84
COLSAMPLE_BYTREE: float = 0.66
MIN_CHILD_WEIGHT: int = 4
EARLY_STOPPING_ROUNDS: int = 30

# ── Model selection ──
# "lightgbm" | "xgboost" | "ensemble"
MODEL_TYPE: str = "lightgbm"

# ── LightGBM specific ──
LGB_N_ESTIMATORS: int = 250
LGB_MAX_DEPTH: int = 10
LGB_LEARNING_RATE: float = 0.09
LGB_SUBSAMPLE: float = 0.84
LGB_COLSAMPLE_BYTREE: float = 0.66
LGB_MIN_CHILD_SAMPLES: int = 20
LGB_REG_ALPHA: float = 0.0
LGB_REG_LAMBDA: float = 0.0

# ── Optuna ──
OPTUNA_TRIALS: int = 100
OPTUNA_N_CV_SPLITS: int = 3  # time-series CV folds

# ── Position & risk management ──
POSITION_MODE: str = "scaled"
AUTO_REGIME: bool = True  # auto-detect market state & adapt position sizing
REGIME_LOOKBACK: int = 120  # lookback days for regime detection
POSITION_BASE: float = 0.50
POSITION_SCALE: float = 5.0
PROB_THRESHOLD: float = 0.55
MAX_POSITION: float = 1.0
MIN_POSITION: float = 0.05
VOL_ADJUST: bool = True
VOL_LOOKBACK: int = 60
MAX_DRAWDOWN_LIMIT: float = 0.20
DRAWDOWN_REDUCE: float = 0.5

# ── Stop-loss / Take-profit ──
STOP_LOSS_ENABLED: bool = True
STOP_LOSS_PCT: float = 0.05       # exit when loss exceeds 5% from entry price (fixed mode)
TAKE_PROFIT_ENABLED: bool = True
TAKE_PROFIT_PCT: float = 0.10     # exit when gain exceeds 10% from entry price (fixed mode)

# ── Dynamic parameter adaptation ──
DYNAMIC_SL_TP: bool = True        # use ATR-based SL/TP instead of fixed %
ATR_PERIOD: int = 14              # ATR lookback (trading days)
ATR_MULTIPLIER: float = 2.5       # SL distance = ATR × multiplier
RISK_REWARD_RATIO: float = 2.0    # TP distance = SL distance × risk_reward

DYNAMIC_THRESHOLD: bool = True    # adjust PROB_THRESHOLD based on market regime
THRESHOLD_BULL: float = 0.52      # lower threshold in bull → more entries
THRESHOLD_BEAR: float = 0.58      # higher threshold in bear → fewer entries
THRESHOLD_CHOPPY: float = 0.55    # default in choppy/sideways

# ── Signal quality tracking ──
SIGNAL_QUALITY_ENABLED: bool = True   # track recent accuracy, auto-adjust position
SIGNAL_QUALITY_WINDOW: int = 20       # lookback for rolling accuracy
SIGNAL_QUALITY_FLOOR: float = 0.40    # accuracy below this → reduce position
SIGNAL_QUALITY_REDUCE: float = 0.5    # multiply position by this when accuracy low
SIGNAL_QUALITY_CONSEC: int = 8        # consecutive errors to fully pause trading

# ── Extreme market detection ──
EXTREME_DETECT_ENABLED: bool = True    # auto-detect extreme conditions, force cash
EXTREME_VOL_SPIKE: float = 3.0         # vol > median * this → extreme
EXTREME_CONSEC_DOWN: int = 5            # N consecutive down days → panic
EXTREME_MA_DEVIATION: float = 0.18     # price deviates > 18% from MA60 → crash/rally
EXTREME_GAP_PCT: float = 0.05          # single-day gap > 5% → shock
EXTREME_COOLDOWN: int = 3              # stay out for N days after trigger clears

# ── Hard risk limits (absolute boundaries) ──
MAX_DAILY_POSITION: float = 0.50       # never exceed 50% position on any single day
MAX_TOTAL_EXPOSURE: float = 1.0        # never exceed 100% total exposure
CONSEC_LOSS_STOP: int = 5              # N consecutive losing days → force cash 1 day
WEEKLY_DD_LIMIT: float = 0.10          # 10% drawdown in a week → reduce position to 25%

# ── Live trading / Signal notification ──
LIVE_NOTIFY_ENABLED: bool = True       # enable desktop toast notification
LIVE_LOG_FILE: str = "results/signal_log.csv"  # signal history log
LIVE_WATCH_LIST: list[str] = ["000001"]  # stocks to monitor daily

RISK_FREE_RATE: float = 0.03
TRADING_DAYS: int = 252

MODEL_PATH: str = "model.json"
CACHE_DIR: str = "cache"
MAX_CACHE_DAYS: int = 756  # sliding window: keep last ~3 years of trading days
RESULTS_DIR: str = "results"
REPORT_PATH: str = "results/backtest_report.png"

# ── Database ──
DB_BACKEND: str = "mysql"  # "sqlite" | "mysql"
SIGNAL_RETENTION_DAYS: int = 90  # auto-delete signals older than this
MYSQL_HOST: str = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT: int = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER: str = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD: str = os.getenv("MYSQL_PASSWORD", "")
MYSQL_DATABASE: str = os.getenv("MYSQL_DATABASE", "quant_pred")

RANDOM_STATE: int = 42
