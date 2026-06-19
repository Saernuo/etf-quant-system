"""
ETF 量化交易系统 - 配置文件
"""
import os
from pathlib import Path

# ============ 路径配置 ============
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
DATABASE_DIR = BASE_DIR / "database"
LOG_DIR = BASE_DIR / "logs"

# 确保目录存在
for dir_path in [DATA_DIR, DATABASE_DIR, LOG_DIR]:
    dir_path.mkdir(exist_ok=True)

# 数据库路径
DATABASE_URL = f"sqlite:///{DATABASE_DIR / 'etf_quant.db'}"

# ============ 数据源配置 ============
# AKShare 配置（免费，无需 API Key）
AKSHARE_CONFIG = {
    "retry_times": 3,
    "retry_delay": 2,  # 秒
}

# ============ ETF 筛选参数 ============
ETF_FILTER_CONFIG = {
    # 最低规模（亿元）
    "min_scale": 10,
    # 最低日均成交额（万元）
    "min_daily_volume": 1000,
    # 支持的 ETF 类型
    "etf_types": ["宽基", "行业"],  # 可选：宽基、行业、跨境、商品、债券
    # 排除的 ETF（ST、问题基金等）
    "exclude_keywords": ["ST", "*ST", "退市"],
}

# ============ 多因子策略参数 ============
FACTOR_CONFIG = {
    # 五大维度权重
    "weights": {
        "momentum": 0.25,      # 动量因子
        "trend": 0.25,         # 趋势因子
        "volatility": 0.15,    # 波动因子
        "volume": 0.20,        # 成交量因子
        "capital_flow": 0.15,  # 资金流向因子
    },

    # 动量因子参数
    "momentum": {
        "periods": [5, 10, 20],  # 计算周期
        "weight": [0.5, 0.3, 0.2],  # 各周期权重
    },

    # 趋势因子参数
    "trend": {
        "ma_short": 5,    # 短期均线
        "ma_medium": 10,  # 中期均线
        "ma_long": 20,    # 长期均线
    },

    # 波动因子参数
    "volatility": {
        "atr_period": 14,  # ATR 周期
        "lookback": 20,    # 回看周期
    },

    # 成交量因子参数
    "volume": {
        "ma_period": 20,  # 成交量均线周期
        "amplify_threshold": 1.5,  # 放量阈值
    },

    # 资金流向因子参数
    "capital_flow": {
        "lookback": 5,  # 回看周期
    },
}

# ============ 信号引擎参数 ============
SIGNAL_CONFIG = {
    # 均线参数
    "ma_periods": {
        "fast": 5,
        "slow": 20,
    },

    # MACD 参数
    "macd": {
        "fast": 12,
        "slow": 26,
        "signal": 9,
    },

    # RSI 参数
    "rsi": {
        "period": 14,
        "overbought": 70,
        "oversold": 30,
    },

    # 成交量放大倍数
    "volume_amplify": 1.5,

    # 信号评分阈值
    "buy_threshold": 7.0,  # 买入信号最低评分
    "sell_threshold": 5.0,  # 卖出信号最低评分
}

# ============ 风控参数 ============
RISK_CONFIG = {
    # 止损参数
    "stop_loss": {
        "enabled": True,
        "threshold": 0.05,  # 5% 止损
    },

    # 移动止盈参数
    "trailing_stop": {
        "enabled": True,
        "activate_threshold": 0.05,  # 盈利 5% 激活
        "pullback_threshold": 0.02,  # 回撤 2% 触发卖出
    },

    # 仓位管理
    "position": {
        "max_holdings": 6,  # 最多持仓 6 只 ETF
        "single_min": 3000,  # 单次买入最低金额
        "single_max": 10000,  # 单次买入最高金额
        "batch_count": 2,  # 分批次数（2-3批）
        "batch_ratios": [0.5, 0.3, 0.2],  # 分批比例
    },
}

# ============ 模拟交易配置 ============
PAPER_TRADING_CONFIG = {
    "initial_capital": 100000,  # 初始资金 10 万
    "commission_rate": 0.0003,  # 佣金费率 0.03%
    "min_commission": 5.0,  # 最低佣金 5 元
    "slippage": 0.001,  # 滑点 0.1%
}

# ============ 回测配置 ============
BACKTEST_CONFIG = {
    "default_start_date": "2023-01-01",
    "default_end_date": "2026-06-17",
    "default_initial_capital": 100000,
    "default_commission_rate": 0.0003,
    # 回测引擎直接使用的参数
    "initial_capital": 100000,
    "commission_rate": 0.0003,
    "stop_loss_pct": 0.05,  # 5% 止损
    "trailing_stop_activate": 0.05,  # 盈利 5% 激活移动止盈
    "trailing_stop_threshold": 0.02,  # 从最高价回撤 2% 触发卖出
}

# ============ 新闻配置 ============
NEWS_CONFIG = {
    # 新闻源
    "sources": [
        "东方财富",
        "同花顺",
        "财联社",
    ],

    # 关键词分类
    "keywords": {
        "macro": ["央行", "降准", "降息", "GDP", "CPI", "PMI", "货币政策", "财政政策"],
        "industry": ["新能源", "半导体", "芯片", "医药", "消费", "军工", "金融"],
        "capital": ["北向资金", "主力资金", "机构", "游资", "龙虎榜"],
    },
}

# ============ 日志配置 ============
LOG_CONFIG = {
    "level": "INFO",
    "rotation": "10 MB",
    "retention": "10 days",
    "format": "{time:YYYY-MM-DD HH:mm:ss} | {level} | {module}:{function}:{line} | {message}",
}

# ============ 系统配置 ============
SYSTEM_CONFIG = {
    # 数据更新时间（收盘后）
    "update_time": "16:30",
    # 信号生成时间
    "signal_time": "17:00",
    # 时区
    "timezone": "Asia/Shanghai",
}
