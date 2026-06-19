"""
ETF 量化交易系统 - 回测引擎
负责策略历史回测和绩效分析
"""
import pandas as pd
import numpy as np
from datetime import datetime, date, timedelta
from loguru import logger
from sqlalchemy import desc

from database.models import get_session, ETFDailyData
from data.manager import DataManager
from engines.signal import SignalEngine
from engines.risk import RiskManager
from config import BACKTEST_CONFIG, PAPER_TRADING_CONFIG


class BacktestEngine:
    """回测引擎"""

    def __init__(self):
        self.data_manager = DataManager()
        self.signal_engine = SignalEngine()
        self.risk_manager = RiskManager()
        self.config = BACKTEST_CONFIG
        self.trading_config = PAPER_TRADING_CONFIG

    def run_backtest(self, code: str, start_date: str, end_date: str, initial_capital: float = None) -> dict:
        """
        运行回测
        参数:
            code: ETF 代码
            start_date: 开始日期（YYYY-MM-DD）
            end_date: 结束日期（YYYY-MM-DD）
            initial_capital: 初始资金（默认使用配置）
        返回: dict，包含回测结果
        """
        if initial_capital is None:
            initial_capital = self.config["initial_capital"]

        logger.info(f"开始回测: {code}，从 {start_date} 到 {end_date}")

        # 获取历史数据
        daily_data = self.data_manager.get_daily_data(code, start_date, end_date)

        if daily_data.empty or len(daily_data) < 60:
            logger.warning(f"数据不足，无法回测 {code}")
            return None

        # 初始化回测状态
        backtest_state = {
            "capital": initial_capital,
            "position": None,
            "trades": [],
            "daily_records": [],
            "total_commission": 0,
        }

        # 逐日回测
        for i in range(60, len(daily_data)):
            current_date = daily_data.iloc[i]["date"]
            current_data = daily_data.iloc[i]
            current_price = current_data["close"]

            # 获取历史数据用于信号计算
            historical_data = daily_data.iloc[:i+1].copy()

            # 更新持仓价格
            if backtest_state["position"]:
                position = backtest_state["position"]
                position["current_price"] = current_price
                position["current_value"] = current_price * position["quantity"]

                # 更新最高价
                if current_price > position["highest_price"]:
                    position["highest_price"] = current_price

                # 检查风控条件
                should_sell, sell_reason = self._check_exit_condition(position, current_price)

                if should_sell:
                    # 卖出
                    sell_result = self._execute_sell(backtest_state, current_price, current_date, sell_reason)
                    backtest_state["trades"].append(sell_result)

            # 生成交易信号
            if not backtest_state["position"]:
                signal = self._generate_signal(historical_data, current_date)

                if signal and signal["signal_type"] == "buy":
                    # 买入
                    buy_result = self._execute_buy(backtest_state, current_price, current_date, signal)
                    if buy_result:
                        backtest_state["trades"].append(buy_result)

            # 记录每日状态
            total_assets = backtest_state["capital"]
            if backtest_state["position"]:
                total_assets += backtest_state["position"]["current_value"]

            backtest_state["daily_records"].append({
                "date": current_date,
                "capital": backtest_state["capital"],
                "position_value": backtest_state["position"]["current_value"] if backtest_state["position"] else 0,
                "total_assets": total_assets,
                "has_position": backtest_state["position"] is not None,
            })

        # 计算回测结果
        result = self._calculate_backtest_result(backtest_state, initial_capital)

        logger.info(f"回测完成: {code}，总收益率 {result['total_return_pct']:.2f}%")

        return result

    def _generate_signal(self, historical_data: pd.DataFrame, current_date: date) -> dict:
        """
        生成交易信号（简化版，用于回测）
        """
        if len(historical_data) < 60:
            return None

        # 计算技术指标
        from engines.indicators import TechnicalIndicators
        indicators = TechnicalIndicators()
        df = indicators.calculate_all_indicators(historical_data)

        latest = df.iloc[-1]
        prev = df.iloc[-2]

        # 简单的买入信号判断
        score = 0

        # MACD 金叉
        if latest.get("macd_dif", 0) > latest.get("macd_dea", 0):
            if prev.get("macd_dif", 0) <= prev.get("macd_dea", 0):
                score += 3

        # RSI 从超卖区反弹
        rsi = latest.get("rsi_14", 50)
        prev_rsi = prev.get("rsi_14", 50)
        if prev_rsi < 30 and rsi >= 30:
            score += 3

        # 均线多头排列
        close = latest["close"]
        ma5 = latest.get("ma_5", close)
        ma10 = latest.get("ma_10", close)
        ma20 = latest.get("ma_20", close)

        if close > ma5 > ma10 > ma20:
            score += 2

        # 动量
        momentum_5 = latest.get("momentum_5", 0)
        if momentum_5 > 2:
            score += 2

        # 成交量放大
        volume_ratio = latest.get("volume_ratio", 1)
        if volume_ratio > 1.5:
            score += 2

        if score >= 6:
            return {
                "signal_type": "buy",
                "score": score,
                "date": current_date,
            }

        return None

    def _execute_buy(self, state: dict, price: float, trade_date: date, signal: dict) -> dict:
        """
        执行买入操作
        """
        # 计算买入金额（根据信号强度）
        if signal["score"] >= 9:
            buy_amount = min(state["capital"] * 0.3, self.trading_config.get("single_position_max", 10000))
        elif signal["score"] >= 7:
            buy_amount = min(state["capital"] * 0.25, self.trading_config.get("single_position_max", 10000))
        else:
            buy_amount = min(state["capital"] * 0.2, self.trading_config.get("single_position_max", 10000))

        # 确保至少 3000 元
        if buy_amount < 3000:
            return None

        # 计算买入数量（100 的整数倍）
        quantity = int(buy_amount / price / 100) * 100
        if quantity == 0:
            return None

        # 计算佣金
        amount = price * quantity
        commission = max(amount * self.trading_config["commission_rate"], self.trading_config["min_commission"])

        # 更新资金
        state["capital"] -= (amount + commission)
        state["total_commission"] += commission

        # 创建持仓
        state["position"] = {
            "buy_price": price,
            "quantity": quantity,
            "cost_amount": amount,
            "current_price": price,
            "current_value": amount,
            "highest_price": price,
            "buy_date": trade_date,
        }

        return {
            "trade_type": "buy",
            "date": trade_date,
            "price": price,
            "quantity": quantity,
            "amount": amount,
            "commission": commission,
            "signal_score": signal["score"],
        }

    def _execute_sell(self, state: dict, price: float, trade_date: date, reason: str) -> dict:
        """
        执行卖出操作
        """
        position = state["position"]

        # 计算卖出金额
        amount = price * position["quantity"]
        commission = max(amount * self.trading_config["commission_rate"], self.trading_config["min_commission"])
        net_amount = amount - commission

        # 计算盈亏
        profit_loss = net_amount - position["cost_amount"]
        profit_loss_pct = (price - position["buy_price"]) / position["buy_price"] * 100

        # 更新资金
        state["capital"] += net_amount
        state["total_commission"] += commission

        # 清除持仓
        state["position"] = None

        return {
            "trade_type": "sell",
            "date": trade_date,
            "price": price,
            "quantity": position["quantity"],
            "amount": amount,
            "commission": commission,
            "profit_loss": profit_loss,
            "profit_loss_pct": profit_loss_pct,
            "reason": reason,
            "buy_price": position["buy_price"],
            "buy_date": position["buy_date"],
        }

    def _check_exit_condition(self, position: dict, current_price: float) -> tuple:
        """
        检查退出条件
        返回: (是否卖出, 卖出原因)
        """
        buy_price = position["buy_price"]
        highest_price = position["highest_price"]

        # 计算盈亏比例
        profit_loss_pct = (current_price - buy_price) / buy_price

        # 止损
        if profit_loss_pct <= -self.config["stop_loss_pct"]:
            return True, f"止损：亏损 {profit_loss_pct*100:.2f}%"

        # 移动止盈
        profit_from_buy = (current_price - buy_price) / buy_price
        if profit_from_buy >= self.config["trailing_stop_activate"]:
            pullback_from_high = (highest_price - current_price) / highest_price
            if pullback_from_high >= self.config["trailing_stop_threshold"]:
                return True, f"移动止盈：从最高价回撤 {pullback_from_high*100:.2f}%"

        return False, ""

    def _calculate_backtest_result(self, state: dict, initial_capital: float) -> dict:
        """
        计算回测结果
        """
        if not state["daily_records"]:
            return None

        # 转换为 DataFrame
        daily_df = pd.DataFrame(state["daily_records"])

        # 计算收益率序列
        daily_df["daily_return"] = daily_df["total_assets"].pct_change()

        # 最终资产
        final_assets = daily_df.iloc[-1]["total_assets"]
        total_return = final_assets - initial_capital
        total_return_pct = total_return / initial_capital * 100

        # 交易统计
        trades = state["trades"]
        sell_trades = [t for t in trades if t["trade_type"] == "sell"]

        if sell_trades:
            win_trades = [t for t in sell_trades if t["profit_loss"] > 0]
            lose_trades = [t for t in sell_trades if t["profit_loss"] <= 0]

            win_rate = len(win_trades) / len(sell_trades) * 100
            avg_profit = sum(t["profit_loss"] for t in win_trades) / len(win_trades) if win_trades else 0
            avg_loss = sum(t["profit_loss"] for t in lose_trades) / len(lose_trades) if lose_trades else 0
        else:
            win_rate = 0
            avg_profit = 0
            avg_loss = 0

        # 计算最大回撤
        daily_df["cummax"] = daily_df["total_assets"].cummax()
        daily_df["drawdown"] = (daily_df["total_assets"] - daily_df["cummax"]) / daily_df["cummax"] * 100
        max_drawdown = daily_df["drawdown"].min()

        # 计算年化收益率
        days = (daily_df.iloc[-1]["date"] - daily_df.iloc[0]["date"]).days
        annual_return = ((final_assets / initial_capital) ** (365 / days) - 1) * 100 if days > 0 else 0

        # 计算夏普比率（假设无风险利率 3%）
        risk_free_rate = 0.03
        daily_rf = (1 + risk_free_rate) ** (1/365) - 1
        excess_returns = daily_df["daily_return"].dropna() - daily_rf
        sharpe_ratio = (excess_returns.mean() / excess_returns.std() * np.sqrt(252)) if len(excess_returns) > 0 and excess_returns.std() > 0 else 0

        return {
            "initial_capital": initial_capital,
            "final_assets": final_assets,
            "total_return": total_return,
            "total_return_pct": total_return_pct,
            "annual_return_pct": annual_return,
            "max_drawdown_pct": max_drawdown,
            "sharpe_ratio": sharpe_ratio,
            "total_trades": len(sell_trades),
            "win_rate": win_rate,
            "avg_profit": avg_profit,
            "avg_loss": avg_loss,
            "profit_loss_ratio": abs(avg_profit / avg_loss) if avg_loss != 0 else 0,
            "total_commission": state["total_commission"],
            "daily_records": daily_df,
            "trades": trades,
        }

    def run_portfolio_backtest(self, codes: list, start_date: str, end_date: str, initial_capital: float = None) -> dict:
        """
        运行组合回测（多只 ETF）
        参数:
            codes: ETF 代码列表
            start_date: 开始日期
            end_date: 结束日期
            initial_capital: 初始资金
        返回: dict，包含组合回测结果
        """
        if initial_capital is None:
            initial_capital = self.config["initial_capital"]

        logger.info(f"开始组合回测: {len(codes)} 只 ETF")

        # 对每只 ETF 进行回测
        results = {}
        for code in codes:
            try:
                result = self.run_backtest(code, start_date, end_date, initial_capital / len(codes))
                if result:
                    results[code] = result
            except Exception as e:
                logger.error(f"回测 {code} 失败: {e}")
                continue

        if not results:
            return None

        # 合并每日记录
        all_daily_records = []
        for code, result in results.items():
            daily_df = result["daily_records"]
            for _, row in daily_df.iterrows():
                all_daily_records.append({
                    "date": row["date"],
                    "code": code,
                    "total_assets": row["total_assets"],
                })

        # 按日期汇总
        portfolio_df = pd.DataFrame(all_daily_records)
        portfolio_daily = portfolio_df.groupby("date")["total_assets"].sum().reset_index()
        portfolio_daily.columns = ["date", "total_assets"]

        # 计算组合指标
        final_assets = portfolio_daily.iloc[-1]["total_assets"]
        total_return = final_assets - initial_capital
        total_return_pct = total_return / initial_capital * 100

        # 计算最大回撤
        portfolio_daily["cummax"] = portfolio_daily["total_assets"].cummax()
        portfolio_daily["drawdown"] = (portfolio_daily["total_assets"] - portfolio_daily["cummax"]) / portfolio_daily["cummax"] * 100
        max_drawdown = portfolio_daily["drawdown"].min()

        # 汇总交易统计
        total_trades = sum(r["total_trades"] for r in results.values())
        avg_win_rate = sum(r["win_rate"] for r in results.values()) / len(results)

        return {
            "initial_capital": initial_capital,
            "final_assets": final_assets,
            "total_return": total_return,
            "total_return_pct": total_return_pct,
            "max_drawdown_pct": max_drawdown,
            "total_trades": total_trades,
            "avg_win_rate": avg_win_rate,
            "etf_count": len(results),
            "daily_records": portfolio_daily,
            "etf_results": results,
        }


if __name__ == "__main__":
    # 测试代码
    from database.models import init_db

    # 初始化数据库
    init_db()

    # 创建回测引擎
    engine = BacktestEngine()

    # 测试单只 ETF 回测
    print("=" * 50)
    print("测试单只 ETF 回测（510300 沪深300ETF）")
    print("=" * 50)

    result = engine.run_backtest(
        code="510300",
        start_date="2024-01-01",
        end_date="2024-12-31",
        initial_capital=100000
    )

    if result:
        print(f"初始资金: {result['initial_capital']:.2f} 元")
        print(f"最终资产: {result['final_assets']:.2f} 元")
        print(f"总收益率: {result['total_return_pct']:.2f}%")
        print(f"年化收益率: {result['annual_return_pct']:.2f}%")
        print(f"最大回撤: {result['max_drawdown_pct']:.2f}%")
        print(f"夏普比率: {result['sharpe_ratio']:.2f}")
        print(f"交易次数: {result['total_trades']}")
        print(f"胜率: {result['win_rate']:.2f}%")
        print(f"盈亏比: {result['profit_loss_ratio']:.2f}")
        print(f"总佣金: {result['total_commission']:.2f} 元")
    else:
        print("回测失败")
