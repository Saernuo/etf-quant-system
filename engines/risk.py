"""
ETF 量化交易系统 - 风控引擎
负责止损止盈、仓位管理和风险控制
"""
import pandas as pd
from datetime import datetime, date
from loguru import logger
from sqlalchemy import desc

from database.models import get_session, PaperPosition, PaperTrade
from config import RISK_CONFIG, PAPER_TRADING_CONFIG


class RiskManager:
    """风控管理器"""

    def __init__(self):
        self.config = RISK_CONFIG
        self.trading_config = PAPER_TRADING_CONFIG

    def check_stop_loss(self, position: dict, current_price: float) -> dict:
        """
        检查止损条件
        参数:
            position: 持仓信息字典
            current_price: 当前价格
        返回: dict，包含是否触发止损和原因
        """
        if not self.config["stop_loss"]["enabled"]:
            return {"triggered": False}

        buy_price = position["buy_price"]
        stop_loss_threshold = self.config["stop_loss"]["threshold"]

        # 计算盈亏比例
        profit_loss_pct = (current_price - buy_price) / buy_price

        # 检查是否触发止损
        if profit_loss_pct <= -stop_loss_threshold:
            return {
                "triggered": True,
                "reason": f"触发止损：亏损 {profit_loss_pct*100:.2f}%，超过止损线 {stop_loss_threshold*100}%",
                "profit_loss_pct": profit_loss_pct,
            }

        return {"triggered": False}

    def check_trailing_stop(self, position: dict, current_price: float) -> dict:
        """
        检查移动止盈条件
        参数:
            position: 持仓信息字典
            current_price: 当前价格
        返回: dict，包含是否触发移动止盈和原因
        """
        if not self.config["trailing_stop"]["enabled"]:
            return {"triggered": False}

        buy_price = position["buy_price"]
        highest_price = position.get("highest_price", buy_price)
        activate_threshold = self.config["trailing_stop"]["activate_threshold"]
        pullback_threshold = self.config["trailing_stop"]["pullback_threshold"]

        # 更新最高价
        if current_price > highest_price:
            highest_price = current_price

        # 计算从买入价的涨幅
        profit_from_buy = (current_price - buy_price) / buy_price

        # 检查是否激活移动止盈
        if profit_from_buy < activate_threshold:
            return {
                "triggered": False,
                "highest_price": highest_price,
                "message": f"未激活移动止盈：涨幅 {profit_from_buy*100:.2f}% < {activate_threshold*100}%",
            }

        # 计算从最高价的回撤
        pullback_from_high = (highest_price - current_price) / highest_price

        # 检查是否触发移动止盈
        if pullback_from_high >= pullback_threshold:
            return {
                "triggered": True,
                "reason": f"触发移动止盈：从最高价 {highest_price:.3f} 回撤 {pullback_from_high*100:.2f}%，超过阈值 {pullback_threshold*100}%",
                "highest_price": highest_price,
                "pullback_pct": pullback_from_high,
            }

        return {
            "triggered": False,
            "highest_price": highest_price,
            "message": f"已激活移动止盈：从最高价回撤 {pullback_from_high*100:.2f}%，阈值 {pullback_threshold*100}%",
        }

    def calculate_position_size(self, available_capital: float, price: float, score: float) -> dict:
        """
        计算建仓仓位
        参数:
            available_capital: 可用资金
            price: ETF 价格
            score: 信号得分
        返回: dict，包含建议的建仓数量和金额
        """
        position_config = self.config["position"]

        # 根据得分调整仓位
        if score >= 9:
            target_amount = min(position_config["single_max"], available_capital * 0.3)
        elif score >= 8:
            target_amount = min(position_config["single_max"], available_capital * 0.25)
        elif score >= 7:
            target_amount = min(position_config["single_max"] * 0.8, available_capital * 0.2)
        else:
            target_amount = min(position_config["single_min"], available_capital * 0.15)

        # 确保最低金额
        if target_amount < position_config["single_min"]:
            return {
                "should_buy": False,
                "reason": f"可用资金不足，需要至少 {position_config['single_min']} 元",
            }

        # 计算分批买入
        batch_count = position_config["batch_count"]
        batch_ratios = position_config["batch_ratios"][:batch_count]

        batches = []
        for i, ratio in enumerate(batch_ratios):
            batch_amount = target_amount * ratio
            batch_quantity = int(batch_amount / price / 100) * 100  # ETF 最小交易单位是 100 份

            if batch_quantity > 0:
                batches.append({
                    "batch": i + 1,
                    "quantity": batch_quantity,
                    "amount": batch_quantity * price,
                })

        total_quantity = sum(b["quantity"] for b in batches)
        total_amount = sum(b["amount"] for b in batches)

        return {
            "should_buy": True,
            "total_quantity": total_quantity,
            "total_amount": total_amount,
            "batches": batches,
            "suggestion": f"建议分 {len(batches)} 批买入，总计 {total_quantity} 份，约 {total_amount:.2f} 元",
        }

    def check_max_holdings(self, current_holdings: int) -> dict:
        """
        检查是否达到最大持仓数量
        参数:
            current_holdings: 当前持仓数量
        返回: dict，包含是否可以继续买入
        """
        max_holdings = self.config["position"]["max_holdings"]

        if current_holdings >= max_holdings:
            return {
                "can_buy": False,
                "reason": f"已达到最大持仓数量 {max_holdings} 只，建议先卖出部分持仓",
            }

        return {
            "can_buy": True,
            "remaining_slots": max_holdings - current_holdings,
        }

    def update_highest_price(self, code: str, current_price: float):
        """
        更新持仓的最高价（用于移动止盈）
        参数:
            code: ETF 代码
            current_price: 当前价格
        """
        session = get_session()

        try:
            position = session.query(PaperPosition).filter_by(
                code=code,
                status='holding'
            ).first()

            if position:
                if current_price > position.highest_price:
                    position.highest_price = current_price
                    session.commit()
                    logger.info(f"更新 ETF {code} 最高价为 {current_price:.3f}")

        except Exception as e:
            session.rollback()
            logger.error(f"更新最高价失败: {e}")
        finally:
            session.close()

    def get_risk_summary(self) -> dict:
        """
        获取风控摘要
        返回: dict，包含当前风险状况
        """
        session = get_session()

        try:
            # 获取所有持仓
            positions = session.query(PaperPosition).filter_by(status='holding').all()

            if not positions:
                return {
                    "total_holdings": 0,
                    "max_holdings": self.config["position"]["max_holdings"],
                    "remaining_slots": self.config["position"]["max_holdings"],
                    "risk_level": "低",
                }

            total_holdings = len(positions)
            max_holdings = self.config["position"]["max_holdings"]
            remaining_slots = max_holdings - total_holdings

            # 计算总盈亏
            total_profit_loss = sum(p.profit_loss for p in positions if p.profit_loss)
            total_cost = sum(p.cost_amount for p in positions)
            total_value = sum(p.current_value for p in positions if p.current_value)

            profit_loss_pct = (total_value - total_cost) / total_cost * 100 if total_cost > 0 else 0

            # 判断风险等级
            if total_holdings >= max_holdings:
                risk_level = "高"
            elif total_holdings >= max_holdings * 0.8:
                risk_level = "中高"
            elif total_holdings >= max_holdings * 0.5:
                risk_level = "中"
            else:
                risk_level = "低"

            return {
                "total_holdings": total_holdings,
                "max_holdings": max_holdings,
                "remaining_slots": remaining_slots,
                "total_cost": total_cost,
                "total_value": total_value,
                "total_profit_loss": total_profit_loss,
                "profit_loss_pct": profit_loss_pct,
                "risk_level": risk_level,
            }

        finally:
            session.close()


if __name__ == "__main__":
    # 测试代码
    from database.models import init_db

    # 初始化数据库
    init_db()

    # 创建风控管理器
    manager = RiskManager()

    # 测试止损检查
    print("=" * 50)
    print("测试止损检查")
    print("=" * 50)
    position = {
        "code": "510300",
        "buy_price": 4.0,
        "highest_price": 4.2,
    }
    result = manager.check_stop_loss(position, 3.7)
    print(f"止损检查结果: {result}")

    # 测试移动止盈检查
    print("\n" + "=" * 50)
    print("测试移动止盈检查")
    print("=" * 50)
    result = manager.check_trailing_stop(position, 4.1)
    print(f"移动止盈检查结果: {result}")

    # 测试仓位计算
    print("\n" + "=" * 50)
    print("测试仓位计算")
    print("=" * 50)
    result = manager.calculate_position_size(
        available_capital=50000,
        price=4.0,
        score=8.5
    )
    print(f"仓位计算结果: {result}")

    # 测试风控摘要
    print("\n" + "=" * 50)
    print("测试风控摘要")
    print("=" * 50)
    summary = manager.get_risk_summary()
    print(f"风控摘要: {summary}")
