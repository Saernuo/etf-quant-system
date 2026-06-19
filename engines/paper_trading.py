"""
ETF 量化交易系统 - 模拟交易引擎
负责模拟买卖操作和持仓管理
"""
import pandas as pd
from datetime import datetime, date
from loguru import logger
from sqlalchemy import desc

from database.models import get_session, PaperPosition, PaperTrade
from data.manager import DataManager
from engines.risk import RiskManager
from config import PAPER_TRADING_CONFIG


class PaperTradingEngine:
    """模拟交易引擎"""

    def __init__(self):
        self.data_manager = DataManager()
        self.risk_manager = RiskManager()
        self.config = PAPER_TRADING_CONFIG

    def get_account_info(self) -> dict:
        """
        获取账户信息
        返回: dict，包含总资产、可用资金、持仓市值等
        """
        session = get_session()

        try:
            # 获取所有持仓
            positions = session.query(PaperPosition).filter_by(status='holding').all()

            # 计算持仓市值
            total_position_value = sum(p.current_value for p in positions if p.current_value)
            total_cost = sum(p.cost_amount for p in positions)

            # 获取所有交易记录，计算总盈亏
            trades = session.query(PaperTrade).all()
            realized_profit = sum(t.profit_loss for t in trades if t.profit_loss)

            # 计算总资产
            initial_capital = self.config["initial_capital"]
            total_assets = initial_capital + realized_profit + (total_position_value - total_cost)

            # 计算可用资金
            available_capital = initial_capital + realized_profit - total_cost

            return {
                "initial_capital": initial_capital,
                "total_assets": total_assets,
                "available_capital": available_capital,
                "position_value": total_position_value,
                "total_cost": total_cost,
                "realized_profit": realized_profit,
                "unrealized_profit": total_position_value - total_cost,
                "total_return_pct": (total_assets - initial_capital) / initial_capital * 100,
                "position_count": len(positions),
            }

        finally:
            session.close()

    def buy_etf(self, code: str, name: str, price: float, quantity: int, trade_date: date = None, signal_id: int = None) -> dict:
        """
        买入 ETF
        参数:
            code: ETF 代码
            name: ETF 名称
            price: 买入价格
            quantity: 买入数量
            trade_date: 交易日期（默认为今天）
            signal_id: 关联的信号 ID
        返回: dict，包含交易结果
        """
        if trade_date is None:
            trade_date = date.today()

        session = get_session()

        try:
            # 检查可用资金
            account = self.get_account_info()
            amount = price * quantity
            commission = max(amount * self.config["commission_rate"], self.config["min_commission"])
            total_cost = amount + commission

            if total_cost > account["available_capital"]:
                return {
                    "success": False,
                    "reason": f"可用资金不足：需要 {total_cost:.2f} 元，可用 {account['available_capital']:.2f} 元",
                }

            # 创建持仓记录
            new_position = PaperPosition(
                code=code,
                name=name,
                buy_date=trade_date,
                buy_price=price,
                quantity=quantity,
                cost_amount=amount,
                current_price=price,
                current_value=amount,
                highest_price=price,
                status='holding'
            )
            session.add(new_position)

            # 创建交易记录
            new_trade = PaperTrade(
                code=code,
                name=name,
                trade_date=trade_date,
                trade_type='buy',
                trade_price=price,
                quantity=quantity,
                amount=amount,
                commission=commission,
                signal_id=signal_id,
                note=f"买入 {quantity} 份，单价 {price:.3f} 元"
            )
            session.add(new_trade)

            session.commit()

            logger.info(f"买入成功: {code} {name} {quantity}份 @ {price:.3f}")

            return {
                "success": True,
                "message": f"买入成功：{name} {quantity}份，成交价 {price:.3f} 元，佣金 {commission:.2f} 元",
                "trade_id": new_trade.id,
                "position_id": new_position.id,
            }

        except Exception as e:
            session.rollback()
            logger.error(f"买入失败: {e}")
            return {
                "success": False,
                "reason": f"买入失败: {e}",
            }
        finally:
            session.close()

    def sell_etf(self, code: str, price: float, quantity: int = None, trade_date: date = None, reason: str = None) -> dict:
        """
        卖出 ETF
        参数:
            code: ETF 代码
            price: 卖出价格
            quantity: 卖出数量（默认为全部持仓）
            trade_date: 交易日期（默认为今天）
            reason: 卖出原因
        返回: dict，包含交易结果
        """
        if trade_date is None:
            trade_date = date.today()

        session = get_session()

        try:
            # 获取持仓
            position = session.query(PaperPosition).filter_by(
                code=code,
                status='holding'
            ).first()

            if not position:
                return {
                    "success": False,
                    "reason": f"没有 {code} 的持仓",
                }

            # 确定卖出数量
            if quantity is None:
                quantity = position.quantity
            elif quantity > position.quantity:
                return {
                    "success": False,
                    "reason": f"卖出数量 {quantity} 超过持仓数量 {position.quantity}",
                }

            # 计算交易金额和佣金
            amount = price * quantity
            commission = max(amount * self.config["commission_rate"], self.config["min_commission"])
            net_amount = amount - commission

            # 计算盈亏
            cost_per_unit = position.cost_amount / position.quantity
            profit_loss = (price - cost_per_unit) * quantity - commission
            profit_loss_pct = (price - cost_per_unit) / cost_per_unit * 100

            # 更新持仓
            if quantity == position.quantity:
                # 全部卖出
                position.status = 'sold'
                position.sell_date = trade_date
                position.sell_price = price
                position.current_price = price
                position.current_value = amount
                position.profit_loss = profit_loss
                position.profit_loss_pct = profit_loss_pct
            else:
                # 部分卖出
                position.quantity -= quantity
                position.cost_amount -= cost_per_unit * quantity
                position.current_price = price
                position.current_value = position.quantity * price
                position.profit_loss = position.current_value - position.cost_amount
                position.profit_loss_pct = (position.current_price - cost_per_unit) / cost_per_unit * 100

            # 创建交易记录
            new_trade = PaperTrade(
                code=code,
                name=position.name,
                trade_date=trade_date,
                trade_type='sell',
                trade_price=price,
                quantity=quantity,
                amount=amount,
                commission=commission,
                profit_loss=profit_loss,
                note=reason or f"卖出 {quantity} 份，单价 {price:.3f} 元"
            )
            session.add(new_trade)

            session.commit()

            logger.info(f"卖出成功: {code} {position.name} {quantity}份 @ {price:.3f}，盈亏 {profit_loss:.2f} 元")

            return {
                "success": True,
                "message": f"卖出成功：{position.name} {quantity}份，成交价 {price:.3f} 元，盈亏 {profit_loss:.2f} 元（{profit_loss_pct:.2f}%）",
                "trade_id": new_trade.id,
                "profit_loss": profit_loss,
                "profit_loss_pct": profit_loss_pct,
            }

        except Exception as e:
            session.rollback()
            logger.error(f"卖出失败: {e}")
            return {
                "success": False,
                "reason": f"卖出失败: {e}",
            }
        finally:
            session.close()

    def update_positions(self):
        """
        更新所有持仓的当前价格和盈亏
        """
        session = get_session()

        try:
            # 获取所有持仓
            positions = session.query(PaperPosition).filter_by(status='holding').all()

            if not positions:
                logger.info("没有持仓需要更新")
                return

            updated_count = 0
            for position in positions:
                try:
                    # 获取最新价格
                    realtime_data = self.data_manager.fetcher.get_etf_realtime_data(position.code)

                    if realtime_data and realtime_data.get("price"):
                        current_price = realtime_data["price"]

                        # 更新持仓
                        position.current_price = current_price
                        position.current_value = current_price * position.quantity

                        # 计算盈亏
                        cost_per_unit = position.cost_amount / position.quantity
                        position.profit_loss = (current_price - cost_per_unit) * position.quantity
                        position.profit_loss_pct = (current_price - cost_per_unit) / cost_per_unit * 100

                        # 更新最高价
                        if current_price > position.highest_price:
                            position.highest_price = current_price

                        updated_count += 1

                except Exception as e:
                    logger.error(f"更新持仓 {position.code} 失败: {e}")
                    continue

            session.commit()
            logger.info(f"更新 {updated_count} 个持仓成功")

        except Exception as e:
            session.rollback()
            logger.error(f"更新持仓失败: {e}")
        finally:
            session.close()

    def get_positions(self, status: str = 'holding') -> pd.DataFrame:
        """
        获取持仓列表
        参数:
            status: 持仓状态（holding/sold/all）
        返回: DataFrame
        """
        session = get_session()

        try:
            query = session.query(PaperPosition)

            if status != 'all':
                query = query.filter(PaperPosition.status == status)

            query = query.order_by(desc(PaperPosition.buy_date))
            positions = query.all()

            if not positions:
                return pd.DataFrame()

            data = [{
                "code": p.code,
                "name": p.name,
                "buy_date": p.buy_date,
                "buy_price": p.buy_price,
                "quantity": p.quantity,
                "cost_amount": p.cost_amount,
                "current_price": p.current_price,
                "current_value": p.current_value,
                "profit_loss": p.profit_loss,
                "profit_loss_pct": p.profit_loss_pct,
                "highest_price": p.highest_price,
                "status": p.status,
                "sell_date": p.sell_date,
                "sell_price": p.sell_price,
            } for p in positions]

            return pd.DataFrame(data)

        finally:
            session.close()

    def get_trade_history(self, days: int = 30) -> pd.DataFrame:
        """
        获取交易历史
        参数:
            days: 获取最近多少天的交易记录
        返回: DataFrame
        """
        session = get_session()

        try:
            trades = session.query(PaperTrade).order_by(
                desc(PaperTrade.trade_date)
            ).limit(days * 5).all()

            if not trades:
                return pd.DataFrame()

            data = [{
                "code": t.code,
                "name": t.name,
                "trade_date": t.trade_date,
                "trade_type": t.trade_type,
                "trade_price": t.trade_price,
                "quantity": t.quantity,
                "amount": t.amount,
                "commission": t.commission,
                "profit_loss": t.profit_loss,
                "note": t.note,
            } for t in trades]

            return pd.DataFrame(data)

        finally:
            session.close()

    def check_risk_controls(self) -> list:
        """
        检查所有持仓的风控条件
        返回: list，包含需要卖出的持仓和建议
        """
        positions = self.get_positions(status='holding')

        if positions.empty:
            return []

        risk_alerts = []

        for _, position in positions.iterrows():
            code = position["code"]
            current_price = position["current_price"]

            # 检查止损
            stop_loss_result = self.risk_manager.check_stop_loss(position, current_price)
            if stop_loss_result["triggered"]:
                risk_alerts.append({
                    "code": code,
                    "name": position["name"],
                    "action": "sell",
                    "reason": stop_loss_result["reason"],
                    "priority": "high",
                })
                continue

            # 检查移动止盈
            trailing_stop_result = self.risk_manager.check_trailing_stop(position, current_price)
            if trailing_stop_result["triggered"]:
                risk_alerts.append({
                    "code": code,
                    "name": position["name"],
                    "action": "sell",
                    "reason": trailing_stop_result["reason"],
                    "priority": "medium",
                })

        return risk_alerts


if __name__ == "__main__":
    # 测试代码
    from database.models import init_db

    # 初始化数据库
    init_db()

    # 创建模拟交易引擎
    engine = PaperTradingEngine()

    # 测试获取账户信息
    print("=" * 50)
    print("测试获取账户信息")
    print("=" * 50)
    account = engine.get_account_info()
    for key, value in account.items():
        print(f"{key}: {value}")

    # 测试买入
    print("\n" + "=" * 50)
    print("测试买入 ETF")
    print("=" * 50)
    result = engine.buy_etf(
        code="510300",
        name="沪深300ETF",
        price=4.0,
        quantity=1000
    )
    print(result)

    # 测试获取持仓
    print("\n" + "=" * 50)
    print("测试获取持仓")
    print("=" * 50)
    positions = engine.get_positions()
    print(positions)

    # 测试卖出
    print("\n" + "=" * 50)
    print("测试卖出 ETF")
    print("=" * 50)
    result = engine.sell_etf(
        code="510300",
        price=4.1,
        quantity=500,
        reason="测试卖出"
    )
    print(result)

    # 测试获取交易历史
    print("\n" + "=" * 50)
    print("测试获取交易历史")
    print("=" * 50)
    history = engine.get_trade_history(days=30)
    print(history)
