"""
ETF 量化交易系统 - 信号引擎
根据技术指标和因子得分生成买卖信号
"""
import pandas as pd
import numpy as np
from datetime import datetime, date
from loguru import logger
from sqlalchemy import desc

from database.models import get_session, TradingSignal, ETFInfo
from data.manager import DataManager
from engines.indicators import TechnicalIndicators
from engines.factor import FactorCalculator
from config import SIGNAL_CONFIG


class SignalEngine:
    """信号引擎"""

    def __init__(self):
        self.data_manager = DataManager()
        self.indicator_calculator = TechnicalIndicators()
        self.factor_calculator = FactorCalculator()
        self.config = SIGNAL_CONFIG

    def generate_signals(self, code: str, trade_date: date = None) -> dict:
        """
        为单只 ETF 生成交易信号
        参数:
            code: ETF 代码
            trade_date: 交易日期（默认为今天）
        返回: dict，包含信号类型、价格、原因等
        """
        if trade_date is None:
            trade_date = date.today()

        # 获取日线数据
        daily_data = self.data_manager.get_daily_data(code)

        if daily_data.empty or len(daily_data) < 60:
            return None

        # 计算技术指标
        df = self.indicator_calculator.calculate_all_indicators(daily_data)

        # 获取最新数据
        latest = df.iloc[-1]
        prev = df.iloc[-2]

        # 计算因子得分
        capital_flow = self.data_manager.get_capital_flow(code, days=30)
        factors = self.factor_calculator.calculate_all_factors(daily_data, capital_flow)

        if factors is None:
            return None

        # 生成信号
        signal_type = None
        signal_score = 0
        signal_reasons = []

        # ============ 买入信号判断 ============
        buy_score = self._calculate_buy_score(df, factors)

        if buy_score >= self.config["buy_threshold"]:
            signal_type = "buy"
            signal_score = buy_score
            signal_reasons = self._generate_buy_reasons(df, factors)

        # ============ 卖出信号判断 ============
        sell_score = self._calculate_sell_score(df, factors)

        if sell_score >= self.config["sell_threshold"]:
            signal_type = "sell"
            signal_score = sell_score
            signal_reasons = self._generate_sell_reasons(df, factors)

        if signal_type is None:
            return None

        # 获取 ETF 信息
        session = get_session()
        try:
            etf_info = session.query(ETFInfo).filter_by(code=code).first()
            etf_name = etf_info.name if etf_info else ""
        finally:
            session.close()

        # 生成操作建议
        suggestion = self._generate_suggestion(signal_type, signal_score, signal_reasons)

        return {
            "code": code,
            "name": etf_name,
            "date": trade_date,
            "signal_type": signal_type,
            "signal_price": latest["close"],
            "signal_score": signal_score,
            "signal_reasons": signal_reasons,
            "suggestion": suggestion,
            "factor_details": factors["details"],
        }

    def _calculate_buy_score(self, df: pd.DataFrame, factors: dict) -> float:
        """
        计算买入信号得分
        """
        score = 0
        latest = df.iloc[-1]
        prev = df.iloc[-2]

        # 1. 趋势因子得分（权重 30%）
        # 因子得分是 0-100，除以 10 转换为 0-10 尺度
        trend_score = factors["trend_score"]
        score += (trend_score / 10) * 0.3

        # 2. 动量因子得分（权重 25%）
        momentum_score = factors["momentum_score"]
        score += (momentum_score / 10) * 0.25

        # 3. 成交量因子得分（权重 20%）
        volume_score = factors["volume_score"]
        score += (volume_score / 10) * 0.2

        # 4. 资金流向因子得分（权重 15%）
        capital_flow_score = factors["capital_flow_score"]
        if capital_flow_score is not None:
            score += (capital_flow_score / 10) * 0.15

        # 5. 波动因子得分（权重 10%）
        volatility_score = factors["volatility_score"]
        score += (volatility_score / 10) * 0.1

        # 6. 技术指标加分（满分 10 分，技术加分最多贡献 3 分）
        # MACD 金叉
        if latest.get("macd_dif", 0) > latest.get("macd_dea", 0):
            if prev.get("macd_dif", 0) <= prev.get("macd_dea", 0):
                score += 1  # 刚发生金叉

        # RSI 从超卖区反弹
        rsi = latest.get("rsi_14", 50)
        prev_rsi = prev.get("rsi_14", 50)
        if prev_rsi < 30 and rsi >= 30:
            score += 1

        # 均线多头排列
        close = latest["close"]
        ma5 = latest.get("ma_5", close)
        ma10 = latest.get("ma_10", close)
        ma20 = latest.get("ma_20", close)

        if close > ma5 > ma10 > ma20:
            score += 1

        return min(score, 10)

    def _calculate_sell_score(self, df: pd.DataFrame, factors: dict) -> float:
        """
        计算卖出信号得分
        卖出信号应该基于：因子得分低（弱势）+ 技术指标看空
        """
        score = 0
        latest = df.iloc[-1]
        prev = df.iloc[-2]

        # 1. 趋势因子得分（低分=弱势，权重 30%）
        # 趋势得分越低，卖出信号越强
        trend_score = factors["trend_score"]
        if trend_score < 30:
            score += 10 * 0.3  # 非常弱
        elif trend_score < 50:
            score += 7 * 0.3   # 较弱
        elif trend_score < 70:
            score += 3 * 0.3   # 中性偏弱

        # 2. 动量因子得分（低分=弱势，权重 25%）
        momentum_score = factors["momentum_score"]
        if momentum_score < 30:
            score += 10 * 0.25
        elif momentum_score < 50:
            score += 7 * 0.25
        elif momentum_score < 70:
            score += 3 * 0.25

        # 3. 成交量因子得分（低分=缩量，权重 20%）
        volume_score = factors["volume_score"]
        if volume_score < 30:
            score += 10 * 0.2
        elif volume_score < 50:
            score += 7 * 0.2
        elif volume_score < 70:
            score += 3 * 0.2

        # 4. 资金流向因子得分（低分=资金流出，权重 15%）
        capital_flow_score = factors["capital_flow_score"]
        if capital_flow_score is not None:
            if capital_flow_score < 30:
                score += 10 * 0.15
            elif capital_flow_score < 50:
                score += 7 * 0.15
            elif capital_flow_score < 70:
                score += 3 * 0.15

        # 5. 波动因子得分（高分=高波动风险，权重 10%）
        # 波动率高是风险信号
        volatility_score = factors["volatility_score"]
        if volatility_score > 70:
            score += 10 * 0.1  # 高波动
        elif volatility_score > 50:
            score += 5 * 0.1

        # 6. 技术指标看空信号
        # MACD 死叉
        if latest.get("macd_dif", 0) < latest.get("macd_dea", 0):
            if prev.get("macd_dif", 0) >= prev.get("macd_dea", 0):
                score += 3  # 刚发生死叉

        # RSI 进入超买区（可能回调）
        rsi = latest.get("rsi_14", 50)
        if rsi > 80:
            score += 2  # 严重超买
        elif rsi > 70:
            score += 1  # 超买

        # 均线空头排列
        close = latest["close"]
        ma5 = latest.get("ma_5", close)
        ma10 = latest.get("ma_10", close)
        ma20 = latest.get("ma_20", close)

        if close < ma5 < ma10 < ma20:
            score += 2  # 空头排列

        return min(score, 10)

    def _generate_buy_reasons(self, df: pd.DataFrame, factors: dict) -> list:
        """
        生成买入原因列表
        """
        reasons = []
        latest = df.iloc[-1]

        # 趋势分析
        if factors["trend_score"] >= 70:
            reasons.append("趋势强势，均线多头排列")
        elif factors["trend_score"] >= 60:
            reasons.append("趋势向好")

        # 动量分析
        if factors["momentum_score"] >= 70:
            reasons.append("动量强劲，短期涨幅明显")
        elif factors["momentum_score"] >= 60:
            reasons.append("动量向好")

        # 成交量分析
        if factors["volume_score"] >= 70:
            reasons.append("成交量放大，资金流入")
        elif factors["volume_score"] >= 60:
            reasons.append("量价配合良好")

        # 资金流向分析
        if factors["capital_flow_score"] is not None:
            if factors["capital_flow_score"] >= 70:
                reasons.append("主力资金持续流入")
            elif factors["capital_flow_score"] >= 60:
                reasons.append("资金流向积极")

        # 技术指标
        if latest.get("macd_dif", 0) > latest.get("macd_dea", 0):
            reasons.append("MACD 金叉")

        rsi = latest.get("rsi_14", 50)
        if rsi < 30:
            reasons.append("RSI 超卖，可能反弹")
        elif rsi < 40:
            reasons.append("RSI 处于低位")

        return reasons

    def _generate_sell_reasons(self, df: pd.DataFrame, factors: dict) -> list:
        """
        生成卖出原因列表
        """
        reasons = []
        latest = df.iloc[-1]

        # 趋势分析
        if factors["trend_score"] < 30:
            reasons.append("趋势走弱，均线空头排列")
        elif factors["trend_score"] < 40:
            reasons.append("趋势转弱")

        # 动量分析
        if factors["momentum_score"] < 30:
            reasons.append("动量衰减，短期跌幅明显")
        elif factors["momentum_score"] < 40:
            reasons.append("动量转弱")

        # 成交量分析
        if factors["volume_score"] < 30:
            reasons.append("放量下跌，抛压沉重")
        elif factors["volume_score"] < 40:
            reasons.append("量价背离")

        # 资金流向分析
        if factors["capital_flow_score"] is not None:
            if factors["capital_flow_score"] < 30:
                reasons.append("主力资金持续流出")
            elif factors["capital_flow_score"] < 40:
                reasons.append("资金流向消极")

        # 技术指标
        if latest.get("macd_dif", 0) < latest.get("macd_dea", 0):
            reasons.append("MACD 死叉")

        rsi = latest.get("rsi_14", 50)
        if rsi > 70:
            reasons.append("RSI 超买，可能回调")
        elif rsi > 60:
            reasons.append("RSI 处于高位")

        return reasons

    def _generate_suggestion(self, signal_type: str, score: float, reasons: list) -> str:
        """
        生成操作建议
        """
        if signal_type == "buy":
            if score >= 9:
                return "强烈建议买入，可分批建仓"
            elif score >= 8:
                return "建议买入，可分批建仓"
            elif score >= 7:
                return "可以考虑买入，建议小仓位试探"
            else:
                return "信号较弱，建议观望"
        elif signal_type == "sell":
            if score >= 9:
                return "强烈建议卖出，及时止损"
            elif score >= 8:
                return "建议卖出，控制风险"
            elif score >= 7:
                return "可以考虑减仓，降低风险"
            else:
                return "信号较弱，可以继续持有观察"

        return "无明显信号，建议观望"

    def save_signal(self, signal: dict):
        """
        保存交易信号到数据库
        参数:
            signal: 信号字典
        """
        session = get_session()

        try:
            new_signal = TradingSignal(
                code=signal["code"],
                name=signal["name"],
                date=signal["date"],
                signal_type=signal["signal_type"],
                signal_price=signal["signal_price"],
                signal_score=signal["signal_score"],
                signal_reason=str(signal["signal_reasons"]),
                suggestion=signal["suggestion"]
            )
            session.add(new_signal)
            session.commit()
            logger.info(f"保存交易信号成功: {signal['code']} {signal['signal_type']}")

        except Exception as e:
            session.rollback()
            logger.error(f"保存交易信号失败: {e}")
            raise
        finally:
            session.close()

    def get_latest_signals(self, days: int = 7, signal_type: str = None) -> pd.DataFrame:
        """
        获取最近的交易信号
        参数:
            days: 获取最近多少天的信号
            signal_type: 信号类型筛选（buy/sell）
        返回: DataFrame
        """
        session = get_session()

        try:
            query = session.query(TradingSignal).order_by(desc(TradingSignal.date))

            if signal_type:
                query = query.filter(TradingSignal.signal_type == signal_type)

            signals = query.limit(days * 10).all()  # 多取一些，后面过滤

            if not signals:
                return pd.DataFrame()

            data = [{
                "code": s.code,
                "name": s.name,
                "date": s.date,
                "signal_type": s.signal_type,
                "signal_price": s.signal_price,
                "signal_score": s.signal_score,
                "signal_reasons": s.signal_reason,
                "suggestion": s.suggestion,
                "is_read": s.is_read,
            } for s in signals]

            return pd.DataFrame(data)

        finally:
            session.close()


if __name__ == "__main__":
    # 测试代码
    from database.models import init_db

    # 初始化数据库
    init_db()

    # 创建信号引擎
    engine = SignalEngine()

    # 测试生成信号
    print("=" * 50)
    print("测试生成交易信号（510300 沪深300ETF）")
    print("=" * 50)
    signal = engine.generate_signals("510300")

    if signal:
        print(f"信号类型: {signal['signal_type']}")
        print(f"信号价格: {signal['signal_price']:.3f}")
        print(f"信号得分: {signal['signal_score']:.2f}")
        print(f"信号原因: {signal['signal_reasons']}")
        print(f"操作建议: {signal['suggestion']}")

        # 测试保存信号
        print("\n" + "=" * 50)
        print("测试保存交易信号")
        print("=" * 50)
        engine.save_signal(signal)

        # 测试获取最近信号
        print("\n" + "=" * 50)
        print("测试获取最近交易信号")
        print("=" * 50)
        signals = engine.get_latest_signals(days=7)
        print(signals)
    else:
        print("没有生成交易信号")
