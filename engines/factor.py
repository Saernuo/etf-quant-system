"""
ETF 量化交易系统 - 因子计算模块
计算多因子选股模型的各个因子得分
"""
import pandas as pd
import numpy as np
from loguru import logger

from engines.indicators import TechnicalIndicators
from config import FACTOR_CONFIG


class FactorCalculator:
    """因子计算器"""

    def __init__(self):
        self.indicator_calculator = TechnicalIndicators()
        self.config = FACTOR_CONFIG

    def calculate_all_factors(self, df: pd.DataFrame, capital_flow_df: pd.DataFrame = None) -> dict:
        """
        计算所有因子得分
        参数:
            df: 包含日线数据的 DataFrame
            capital_flow_df: 资金流向数据（可选）
        返回: dict，包含各维度得分和综合得分
        """
        if df.empty or len(df) < 60:
            logger.warning("数据不足，无法计算因子")
            return None

        # 计算技术指标
        df = self.indicator_calculator.calculate_all_indicators(df)

        # 取最新一行数据
        latest = df.iloc[-1]

        # 计算五大维度因子
        momentum_score = self._calculate_momentum_score(df)
        trend_score = self._calculate_trend_score(df)
        volatility_score = self._calculate_volatility_score(df)
        volume_score = self._calculate_volume_score(df)
        capital_flow_score = self._calculate_capital_flow_score(capital_flow_df)

        # 计算综合得分
        weights = self.config["weights"]
        total_score = (
            momentum_score * weights["momentum"] +
            trend_score * weights["trend"] +
            volatility_score * weights["volatility"] +
            volume_score * weights["volume"] +
            (capital_flow_score * weights["capital_flow"] if capital_flow_score is not None else 0)
        )

        return {
            "momentum_score": momentum_score,
            "trend_score": trend_score,
            "volatility_score": volatility_score,
            "volume_score": volume_score,
            "capital_flow_score": capital_flow_score,
            "total_score": total_score,
            "details": {
                "momentum_5": latest.get("momentum_5", 0),
                "momentum_10": latest.get("momentum_10", 0),
                "momentum_20": latest.get("momentum_20", 0),
                "rsi": latest.get("rsi_14", 50),
                "ma5": latest.get("ma_5", 0),
                "ma10": latest.get("ma_10", 0),
                "ma20": latest.get("ma_20", 0),
                "volume_ratio": latest.get("volume_ratio", 1),
                "atr": latest.get("atr", 0),
                "volatility": latest.get("volatility", 0),
            }
        }

    def _calculate_momentum_score(self, df: pd.DataFrame) -> float:
        """
        计算动量因子得分
        包含：5日涨幅、10日涨幅、20日涨幅
        """
        if len(df) < 20:
            return 50  # 默认中等分数

        latest = df.iloc[-1]

        # 获取各周期动量
        momentum_5 = latest.get("momentum_5", 0)
        momentum_10 = latest.get("momentum_10", 0)
        momentum_20 = latest.get("momentum_20", 0)

        # 动量权重配置
        weights = self.config["momentum"]["weight"]

        # Z-Score 标准化（假设正态分布）
        # 动量范围通常在 -20% 到 +20% 之间
        score_5 = self._normalize_score(momentum_5, -20, 20)
        score_10 = self._normalize_score(momentum_10, -20, 20)
        score_20 = self._normalize_score(momentum_20, -20, 20)

        # 加权平均
        total_score = (
            score_5 * weights[0] +
            score_10 * weights[1] +
            score_20 * weights[2]
        )

        return min(max(total_score, 0), 100)

    def _calculate_trend_score(self, df: pd.DataFrame) -> float:
        """
        计算趋势因子得分
        包含：均线多头排列、MACD金叉、价格位置
        """
        if len(df) < 20:
            return 50

        latest = df.iloc[-1]
        close = latest["close"]
        ma5 = latest.get("ma_5", close)
        ma10 = latest.get("ma_10", close)
        ma20 = latest.get("ma_20", close)

        score = 50  # 基础分

        # 1. 均线多头排列（价格 > MA5 > MA10 > MA20）
        if close > ma5 > ma10 > ma20:
            score += 20  # 完美多头排列
        elif close > ma5 > ma10:
            score += 15
        elif close > ma5:
            score += 10
        elif close < ma5 < ma10 < ma20:
            score -= 20  # 空头排列
        elif close < ma5 < ma10:
            score -= 15
        elif close < ma5:
            score -= 10

        # 2. MACD 金叉/死叉
        macd_dif = latest.get("macd_dif", 0)
        macd_dea = latest.get("macd_dea", 0)

        if macd_dif > macd_dea and macd_dif > 0:
            score += 15  # MACD 金叉且在零轴上方
        elif macd_dif > macd_dea:
            score += 10  # MACD 金叉
        elif macd_dif < macd_dea and macd_dif < 0:
            score -= 15  # MACD 死叉且在零轴下方
        elif macd_dif < macd_dea:
            score -= 10  # MACD 死叉

        # 3. 价格在布林带中的位置
        boll_upper = latest.get("boll_upper", close * 1.1)
        boll_lower = latest.get("boll_lower", close * 0.9)
        boll_mid = latest.get("boll_mid", close)

        if boll_upper != boll_lower:
            position = (close - boll_lower) / (boll_upper - boll_lower)
            if 0.5 <= position <= 0.8:
                score += 10  # 中轨上方，强势区域
            elif position > 0.8:
                score += 5  # 接近上轨，可能超买
            elif 0.2 <= position < 0.5:
                score += 0  # 中轨附近
            else:
                score -= 5  # 下轨附近，弱势

        return min(max(score, 0), 100)

    def _calculate_volatility_score(self, df: pd.DataFrame) -> float:
        """
        计算波动因子得分
        低波动得分高（稳健），高波动得分低（风险大）
        """
        if len(df) < 20:
            return 50

        latest = df.iloc[-1]
        volatility = latest.get("volatility", 0)
        atr = latest.get("atr", 0)
        close = latest["close"]

        # 波动率通常在 10% - 50% 之间
        # 低波动（<20%）得分高，高波动（>40%）得分低
        vol_score = self._normalize_score(volatility, 50, 10)  # 反向：波动越低分越高

        # ATR 相对于价格的比例
        atr_ratio = (atr / close * 100) if close > 0 else 0
        atr_score = self._normalize_score(atr_ratio, 10, 1)  # ATR比例越低分越高

        # 综合得分
        total_score = vol_score * 0.6 + atr_score * 0.4

        return min(max(total_score, 0), 100)

    def _calculate_volume_score(self, df: pd.DataFrame) -> float:
        """
        计算成交量因子得分
        放量上涨得分高，缩量下跌得分低
        """
        if len(df) < 20:
            return 50

        latest = df.iloc[-1]
        volume_ratio = latest.get("volume_ratio", 1)
        change_pct = latest.get("change_pct", 0)

        score = 50  # 基础分

        # 量价配合分析
        if change_pct > 0:  # 上涨
            if volume_ratio > 1.5:
                score += 25  # 放量上涨，强势
            elif volume_ratio > 1.2:
                score += 15
            elif volume_ratio < 0.8:
                score += 5  # 缩量上涨，持续性存疑
            else:
                score += 10
        elif change_pct < 0:  # 下跌
            if volume_ratio > 1.5:
                score -= 25  # 放量下跌，恐慌
            elif volume_ratio > 1.2:
                score -= 15
            elif volume_ratio < 0.8:
                score -= 5  # 缩量下跌，抛压减轻
            else:
                score -= 10

        # 连续放量/缩量
        recent_5_days = df.tail(5)
        volume_trend = recent_5_days["volume"].pct_change().mean()

        if change_pct > 0 and volume_trend > 0:
            score += 10  # 上涨且成交量递增
        elif change_pct < 0 and volume_trend < 0:
            score += 5  # 下跌但成交量递减（抛压减轻）

        return min(max(score, 0), 100)

    def _calculate_capital_flow_score(self, capital_flow_df: pd.DataFrame) -> float:
        """
        计算资金流向因子得分
        主力净流入得分高
        """
        if capital_flow_df is None or capital_flow_df.empty:
            return None

        if len(capital_flow_df) < 5:
            return 50

        # 取最近5天的数据
        recent_5_days = capital_flow_df.tail(5)

        # 计算主力净流入总和
        main_net_inflow = recent_5_days["main_net_inflow"].sum()

        # 计算超大单和大单净流入
        super_large = recent_5_days["super_large_net"].sum()
        large = recent_5_days["large_net"].sum()

        # 资金流向得分：净流入越多分越高
        # 假设净流入范围在 -1亿 到 +1亿 之间
        if main_net_inflow > 0:
            # 净流入
            score = 50 + min(main_net_inflow / 10000000, 50)  # 每1000万加1分，最多加50
        else:
            # 净流出
            score = 50 + max(main_net_inflow / 10000000, -50)  # 每1000万减1分，最多减50

        return min(max(score, 0), 100)

    def _normalize_score(self, value: float, min_val: float, max_val: float) -> float:
        """
        将数值标准化到 0-100 分
        参数:
            value: 原始值
            min_val: 最小值（对应0分）
            max_val: 最大值（对应100分）
        返回: 0-100 的分数
        """
        if max_val == min_val:
            return 50

        normalized = (value - min_val) / (max_val - min_val)
        score = normalized * 100

        return min(max(score, 0), 100)


if __name__ == "__main__":
    # 测试代码
    import pandas as pd
    import numpy as np

    # 创建测试数据
    dates = pd.date_range("2024-01-01", periods=100)
    np.random.seed(42)
    close_prices = 10 + np.cumsum(np.random.randn(100) * 0.1)

    data = {
        "date": dates,
        "open": close_prices + np.random.randn(100) * 0.05,
        "high": close_prices + abs(np.random.randn(100) * 0.1),
        "low": close_prices - abs(np.random.randn(100) * 0.1),
        "close": close_prices,
        "volume": np.random.uniform(1000000, 2000000, 100),
        "change_pct": np.random.uniform(-5, 5, 100),
    }
    df = pd.DataFrame(data)

    # 计算因子
    calculator = FactorCalculator()
    factors = calculator.calculate_all_factors(df)

    print("因子得分:")
    for key, value in factors.items():
        if key != "details":
            print(f"  {key}: {value:.2f}")

    print("\n详细指标:")
    for key, value in factors["details"].items():
        print(f"  {key}: {value:.4f}")
