"""
ETF 量化交易系统 - 技术指标计算模块
计算各种技术分析指标
"""
import pandas as pd
import numpy as np
from loguru import logger


class TechnicalIndicators:
    """技术指标计算器"""

    @staticmethod
    def calculate_ma(df: pd.DataFrame, periods: list = [5, 10, 20]) -> pd.DataFrame:
        """
        计算移动平均线
        参数:
            df: 包含 close 列的 DataFrame
            periods: 均线周期列表
        返回: 添加了均线列的 DataFrame
        """
        for period in periods:
            df[f"ma_{period}"] = df["close"].rolling(window=period).mean()
        return df

    @staticmethod
    def calculate_ema(df: pd.DataFrame, periods: list = [12, 26]) -> pd.DataFrame:
        """
        计算指数移动平均线
        参数:
            df: 包含 close 列的 DataFrame
            periods: EMA 周期列表
        返回: 添加了 EMA 列的 DataFrame
        """
        for period in periods:
            df[f"ema_{period}"] = df["close"].ewm(span=period, adjust=False).mean()
        return df

    @staticmethod
    def calculate_macd(df: pd.DataFrame, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
        """
        计算 MACD 指标
        参数:
            df: 包含 close 列的 DataFrame
            fast: 快线周期
            slow: 慢线周期
            signal: 信号线周期
        返回: 添加了 MACD 相关列的 DataFrame
        """
        # 计算 EMA
        ema_fast = df["close"].ewm(span=fast, adjust=False).mean()
        ema_slow = df["close"].ewm(span=slow, adjust=False).mean()

        # DIF = EMA_fast - EMA_slow
        df["macd_dif"] = ema_fast - ema_slow

        # DEA = DIF 的 EMA
        df["macd_dea"] = df["macd_dif"].ewm(span=signal, adjust=False).mean()

        # MACD 柱 = 2 * (DIF - DEA)
        df["macd_hist"] = 2 * (df["macd_dif"] - df["macd_dea"])

        return df

    @staticmethod
    def calculate_rsi(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
        """
        计算 RSI 指标
        参数:
            df: 包含 close 列的 DataFrame
            period: RSI 周期
        返回: 添加了 RSI 列的 DataFrame
        """
        delta = df["close"].diff()

        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()

        rs = gain / loss
        df[f"rsi_{period}"] = 100 - (100 / (1 + rs))

        return df

    @staticmethod
    def calculate_bollinger(df: pd.DataFrame, period: int = 20, std_dev: int = 2) -> pd.DataFrame:
        """
        计算布林带
        参数:
            df: 包含 close 列的 DataFrame
            period: 移动平均周期
            std_dev: 标准差倍数
        返回: 添加了布林带列的 DataFrame
        """
        df["boll_mid"] = df["close"].rolling(window=period).mean()
        rolling_std = df["close"].rolling(window=period).std()
        df["boll_upper"] = df["boll_mid"] + (rolling_std * std_dev)
        df["boll_lower"] = df["boll_mid"] - (rolling_std * std_dev)

        return df

    @staticmethod
    def calculate_atr(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
        """
        计算 ATR（平均真实波幅）
        参数:
            df: 包含 high, low, close 列的 DataFrame
            period: ATR 周期
        返回: 添加了 ATR 列的 DataFrame
        """
        high_low = df["high"] - df["low"]
        high_close = np.abs(df["high"] - df["close"].shift())
        low_close = np.abs(df["low"] - df["close"].shift())

        ranges = pd.concat([high_low, high_close, low_close], axis=1)
        true_range = np.max(ranges, axis=1)

        df["atr"] = true_range.rolling(window=period).mean()

        return df

    @staticmethod
    def calculate_volume_ratio(df: pd.DataFrame, period: int = 20) -> pd.DataFrame:
        """
        计算量比
        参数:
            df: 包含 volume 列的 DataFrame
            period: 成交量均线周期
        返回: 添加了量比列的 DataFrame
        """
        df["volume_ma"] = df["volume"].rolling(window=period).mean()
        df["volume_ratio"] = df["volume"] / df["volume_ma"]

        return df

    @staticmethod
    def calculate_momentum(df: pd.DataFrame, periods: list = [5, 10, 20]) -> pd.DataFrame:
        """
        计算动量指标
        参数:
            df: 包含 close 列的 DataFrame
            periods: 动量周期列表
        返回: 添加了动量列的 DataFrame
        """
        for period in periods:
            df[f"momentum_{period}"] = (df["close"] / df["close"].shift(period) - 1) * 100

        return df

    @staticmethod
    def calculate_volatility(df: pd.DataFrame, period: int = 20) -> pd.DataFrame:
        """
        计算波动率
        参数:
            df: 包含 close 列的 DataFrame
            period: 波动率计算周期
        返回: 添加了波动率列的 DataFrame
        """
        df["volatility"] = df["close"].pct_change().rolling(window=period).std() * np.sqrt(252) * 100

        return df

    @staticmethod
    def calculate_all_indicators(df: pd.DataFrame) -> pd.DataFrame:
        """
        计算所有技术指标
        参数:
            df: 包含 OHLCV 数据的 DataFrame
        返回: 添加了所有技术指标的 DataFrame
        """
        # 移动平均线
        df = TechnicalIndicators.calculate_ma(df, [5, 10, 20, 60])

        # EMA
        df = TechnicalIndicators.calculate_ema(df, [12, 26])

        # MACD
        df = TechnicalIndicators.calculate_macd(df)

        # RSI
        df = TechnicalIndicators.calculate_rsi(df, 14)

        # 布林带
        df = TechnicalIndicators.calculate_bollinger(df)

        # ATR
        df = TechnicalIndicators.calculate_atr(df)

        # 量比
        df = TechnicalIndicators.calculate_volume_ratio(df)

        # 动量
        df = TechnicalIndicators.calculate_momentum(df, [5, 10, 20])

        # 波动率
        df = TechnicalIndicators.calculate_volatility(df)

        return df


if __name__ == "__main__":
    # 测试代码
    import pandas as pd
    import numpy as np

    # 创建测试数据
    dates = pd.date_range("2024-01-01", periods=100)
    data = {
        "date": dates,
        "open": np.random.uniform(10, 12, 100),
        "high": np.random.uniform(11, 13, 100),
        "low": np.random.uniform(9, 11, 100),
        "close": np.random.uniform(10, 12, 100),
        "volume": np.random.uniform(1000000, 2000000, 100),
    }
    df = pd.DataFrame(data)

    # 计算技术指标
    calculator = TechnicalIndicators()
    df = calculator.calculate_all_indicators(df)

    print("技术指标计算结果:")
    print(df.tail(10))
