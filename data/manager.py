"""
ETF 量化交易系统 - 数据管理模块
负责数据的存储、更新和查询
"""
import pandas as pd
from datetime import datetime, date
from sqlalchemy import desc
from loguru import logger

from database.models import (
    get_session, ETFInfo, ETFDailyData, ETFCapitalFlow,
    FactorScore, TradingSignal, PaperPosition, PaperTrade,
    News, UpdateLog
)
from data.fetcher import DataFetcher


class DataManager:
    """数据管理器"""

    def __init__(self):
        self.fetcher = DataFetcher()

    # ============ ETF 信息管理 ============

    def update_etf_list(self):
        """
        更新 ETF 列表到数据库
        """
        logger.info("开始更新 ETF 列表...")
        session = get_session()

        try:
            # 获取 ETF 列表
            etf_df = self.fetcher.get_all_etf_list()

            updated_count = 0
            for _, row in etf_df.iterrows():
                code = row["code"]
                name = row["name"]

                # 检查是否已存在
                existing = session.query(ETFInfo).filter_by(code=code).first()

                if existing:
                    # 更新
                    existing.name = name
                    existing.updated_at = datetime.now()
                else:
                    # 新增
                    etf_type = self.fetcher._classify_etf_type(name)
                    new_etf = ETFInfo(
                        code=code,
                        name=name,
                        etf_type=etf_type,
                        is_active=True
                    )
                    session.add(new_etf)

                updated_count += 1

            session.commit()
            logger.info(f"ETF 列表更新完成，共更新 {updated_count} 只 ETF")

            # 记录更新日志
            self._log_update("etf_list", "success", f"更新 {updated_count} 只 ETF")

        except Exception as e:
            session.rollback()
            logger.error(f"更新 ETF 列表失败: {e}")
            self._log_update("etf_list", "failed", str(e))
            raise
        finally:
            session.close()

    def get_all_etfs(self, etf_type: str = None) -> pd.DataFrame:
        """
        获取所有 ETF 信息
        参数:
            etf_type: ETF 类型筛选（可选）
        返回: DataFrame
        """
        session = get_session()

        try:
            query = session.query(ETFInfo).filter(ETFInfo.is_active == True)

            if etf_type:
                query = query.filter(ETFInfo.etf_type == etf_type)

            etfs = query.all()

            if not etfs:
                return pd.DataFrame()

            data = [{
                "code": etf.code,
                "name": etf.name,
                "etf_type": etf.etf_type,
                "fund_manager": etf.fund_manager,
                "company": etf.company,
                "scale": etf.scale,
                "list_date": etf.list_date,
            } for etf in etfs]

            return pd.DataFrame(data)

        finally:
            session.close()

    # ============ 日线数据管理 ============

    def update_daily_data(self, code: str, start_date: str = None, end_date: str = None):
        """
        更新单只 ETF 的日线数据
        参数:
            code: ETF 代码
            start_date: 开始日期
            end_date: 结束日期
        """
        logger.info(f"开始更新 ETF {code} 日线数据...")
        session = get_session()

        try:
            # 获取日线数据
            df = self.fetcher.get_etf_daily_data(code, start_date, end_date)

            if df.empty:
                logger.warning(f"ETF {code} 没有获取到日线数据")
                return

            updated_count = 0
            for _, row in df.iterrows():
                trade_date = row["date"]

                # 检查是否已存在
                existing = session.query(ETFDailyData).filter_by(
                    code=code,
                    date=trade_date
                ).first()

                if existing:
                    # 更新
                    existing.open = row.get("open")
                    existing.high = row.get("high")
                    existing.low = row.get("low")
                    existing.close = row.get("close")
                    existing.volume = row.get("volume")
                    existing.change_pct = row.get("change_pct")
                else:
                    # 新增
                    new_data = ETFDailyData(
                        code=code,
                        date=trade_date,
                        open=row.get("open"),
                        high=row.get("high"),
                        low=row.get("low"),
                        close=row.get("close"),
                        volume=row.get("volume"),
                        change_pct=row.get("change_pct")
                    )
                    session.add(new_data)

                updated_count += 1

            session.commit()
            logger.info(f"ETF {code} 日线数据更新完成，共 {updated_count} 条记录")

        except Exception as e:
            session.rollback()
            logger.error(f"更新 ETF {code} 日线数据失败: {e}")
            raise
        finally:
            session.close()

    def update_all_daily_data(self, start_date: str = None, end_date: str = None):
        """
        更新所有 ETF 的日线数据
        """
        logger.info("开始更新所有 ETF 日线数据...")

        etfs = self.get_all_etfs()
        if etfs.empty:
            logger.warning("没有 ETF 数据，请先更新 ETF 列表")
            return

        total = len(etfs)
        for idx, row in etfs.iterrows():
            code = row["code"]
            logger.info(f"更新进度: {idx + 1}/{total} - {code}")

            try:
                self.update_daily_data(code, start_date, end_date)
            except Exception as e:
                logger.error(f"更新 ETF {code} 失败: {e}")
                continue

        logger.info("所有 ETF 日线数据更新完成")
        self._log_update("daily_data", "success", f"更新 {total} 只 ETF")

    def get_daily_data(self, code: str, start_date: str = None, end_date: str = None) -> pd.DataFrame:
        """
        获取 ETF 日线数据
        参数:
            code: ETF 代码
            start_date: 开始日期
            end_date: 结束日期
        返回: DataFrame
        """
        session = get_session()

        try:
            query = session.query(ETFDailyData).filter(ETFDailyData.code == code)

            if start_date:
                query = query.filter(ETFDailyData.date >= start_date)
            if end_date:
                query = query.filter(ETFDailyData.date <= end_date)

            query = query.order_by(ETFDailyData.date)
            data_list = query.all()

            if not data_list:
                return pd.DataFrame()

            data = [{
                "code": d.code,
                "date": d.date,
                "open": d.open,
                "high": d.high,
                "low": d.low,
                "close": d.close,
                "volume": d.volume,
                "change_pct": d.change_pct,
            } for d in data_list]

            return pd.DataFrame(data)

        finally:
            session.close()

    # ============ 资金流向数据管理 ============

    def update_capital_flow(self, code: str):
        """
        更新单只 ETF 的资金流向数据
        参数:
            code: ETF 代码
        """
        logger.info(f"开始更新 ETF {code} 资金流向数据...")
        session = get_session()

        try:
            # 获取资金流向数据
            df = self.fetcher.get_etf_capital_flow(code)

            if df.empty:
                logger.warning(f"ETF {code} 没有获取到资金流向数据")
                return

            updated_count = 0
            for _, row in df.iterrows():
                flow_date = row["date"]

                # 检查是否已存在
                existing = session.query(ETFCapitalFlow).filter_by(
                    code=code,
                    date=flow_date
                ).first()

                if existing:
                    # 更新
                    existing.main_net_inflow = row.get("main_net_inflow")
                    existing.super_large_net = row.get("super_large_net")
                    existing.large_net = row.get("large_net")
                    existing.medium_net = row.get("medium_net")
                    existing.small_net = row.get("small_net")
                else:
                    # 新增
                    new_flow = ETFCapitalFlow(
                        code=code,
                        date=flow_date,
                        main_net_inflow=row.get("main_net_inflow"),
                        super_large_net=row.get("super_large_net"),
                        large_net=row.get("large_net"),
                        medium_net=row.get("medium_net"),
                        small_net=row.get("small_net")
                    )
                    session.add(new_flow)

                updated_count += 1

            session.commit()
            logger.info(f"ETF {code} 资金流向数据更新完成，共 {updated_count} 条记录")

        except Exception as e:
            session.rollback()
            logger.error(f"更新 ETF {code} 资金流向数据失败: {e}")
            raise
        finally:
            session.close()

    def get_capital_flow(self, code: str, days: int = 30) -> pd.DataFrame:
        """
        获取 ETF 资金流向数据
        参数:
            code: ETF 代码
            days: 获取最近多少天的数据
        返回: DataFrame
        """
        session = get_session()

        try:
            query = session.query(ETFCapitalFlow).filter(
                ETFCapitalFlow.code == code
            ).order_by(desc(ETFCapitalFlow.date)).limit(days)

            data_list = list(query)

            if not data_list:
                return pd.DataFrame()

            # 按日期正序排列
            data_list.reverse()

            data = [{
                "code": d.code,
                "date": d.date,
                "main_net_inflow": d.main_net_inflow,
                "super_large_net": d.super_large_net,
                "large_net": d.large_net,
                "medium_net": d.medium_net,
                "small_net": d.small_net,
            } for d in data_list]

            return pd.DataFrame(data)

        finally:
            session.close()

    # ============ 工具方法 ============

    def _log_update(self, update_type: str, status: str, message: str):
        """
        记录更新日志
        """
        session = get_session()

        try:
            log = UpdateLog(
                update_type=update_type,
                status=status,
                message=message,
                start_time=datetime.now(),
                end_time=datetime.now()
            )
            session.add(log)
            session.commit()
        except Exception as e:
            logger.error(f"记录更新日志失败: {e}")
            session.rollback()
        finally:
            session.close()

    def get_latest_data_date(self, code: str) -> date:
        """
        获取某只 ETF 最新的日线数据日期
        参数:
            code: ETF 代码
        返回: 最新日期
        """
        session = get_session()

        try:
            latest = session.query(ETFDailyData).filter(
                ETFDailyData.code == code
            ).order_by(desc(ETFDailyData.date)).first()

            return latest.date if latest else None

        finally:
            session.close()


if __name__ == "__main__":
    # 测试代码
    from database.models import init_db

    # 初始化数据库
    init_db()

    # 创建数据管理器
    manager = DataManager()

    # 测试更新 ETF 列表
    print("=" * 50)
    print("测试更新 ETF 列表")
    print("=" * 50)
    manager.update_etf_list()

    # 测试获取所有 ETF
    print("\n" + "=" * 50)
    print("测试获取所有 ETF")
    print("=" * 50)
    etfs = manager.get_all_etfs()
    print(f"共有 {len(etfs)} 只 ETF")
    print(etfs.head(10))

    # 测试更新单只 ETF 日线数据
    print("\n" + "=" * 50)
    print("测试更新 ETF 日线数据（510300 沪深300ETF）")
    print("=" * 50)
    manager.update_daily_data("510300", "2024-01-01", "2026-06-17")

    # 测试获取日线数据
    print("\n" + "=" * 50)
    print("测试获取日线数据")
    print("=" * 50)
    daily_data = manager.get_daily_data("510300")
    print(f"共有 {len(daily_data)} 条日线数据")
    print(daily_data.head(10))
