"""
ETF 量化交易系统 - 选股引擎
综合评分和排名，筛选优质 ETF
"""
import pandas as pd
from datetime import datetime, date
from loguru import logger
from sqlalchemy import desc

from database.models import get_session, ETFInfo, ETFDailyData, ETFCapitalFlow, FactorScore
from data.manager import DataManager
from engines.factor import FactorCalculator
from config import ETF_FILTER_CONFIG


class StockPicker:
    """选股引擎"""

    def __init__(self):
        self.data_manager = DataManager()
        self.factor_calculator = FactorCalculator()

    def pick_top_etfs(self, top_n: int = 20, etf_type: str = None) -> pd.DataFrame:
        """
        筛选排名前 N 的 ETF
        参数:
            top_n: 返回前 N 只 ETF
            etf_type: ETF 类型筛选（可选）
        返回: DataFrame，包含排名、代码、名称、得分等信息
        """
        logger.info(f"开始筛选排名前 {top_n} 的 ETF...")

        # 获取所有 ETF
        etfs = self.data_manager.get_all_etfs(etf_type)

        if etfs.empty:
            logger.warning("没有 ETF 数据")
            return pd.DataFrame()

        # 计算每只 ETF 的因子得分
        results = []
        for idx, row in etfs.iterrows():
            code = row["code"]
            name = row["name"]

            try:
                # 获取日线数据
                daily_data = self.data_manager.get_daily_data(code)

                if daily_data.empty or len(daily_data) < 60:
                    logger.debug(f"ETF {code} 数据不足，跳过")
                    continue

                # 获取资金流向数据
                capital_flow = self.data_manager.get_capital_flow(code, days=30)

                # 计算因子得分
                factors = self.factor_calculator.calculate_all_factors(daily_data, capital_flow)

                if factors is None:
                    continue

                results.append({
                    "code": code,
                    "name": name,
                    "etf_type": row.get("etf_type", ""),
                    "momentum_score": factors["momentum_score"],
                    "trend_score": factors["trend_score"],
                    "volatility_score": factors["volatility_score"],
                    "volume_score": factors["volume_score"],
                    "capital_flow_score": factors["capital_flow_score"],
                    "total_score": factors["total_score"],
                    "details": factors["details"],
                })

            except Exception as e:
                logger.error(f"计算 ETF {code} 因子得分失败: {e}")
                continue

        if not results:
            logger.warning("没有计算出任何 ETF 的因子得分")
            return pd.DataFrame()

        # 转换为 DataFrame 并排序
        df = pd.DataFrame(results)
        df = df.sort_values("total_score", ascending=False).reset_index(drop=True)

        # 添加排名
        df["rank"] = range(1, len(df) + 1)

        # 返回前 N 只
        top_etfs = df.head(top_n)

        logger.info(f"筛选完成，共计算出 {len(df)} 只 ETF 的得分")
        return top_etfs

    def save_factor_scores(self, scores_df: pd.DataFrame, trade_date: date = None):
        """
        保存因子得分到数据库
        参数:
            scores_df: 包含因子得分的 DataFrame
            trade_date: 交易日期（默认为今天）
        """
        if trade_date is None:
            trade_date = date.today()

        session = get_session()

        try:
            for _, row in scores_df.iterrows():
                code = row["code"]

                # 检查是否已存在
                existing = session.query(FactorScore).filter_by(
                    code=code,
                    date=trade_date
                ).first()

                if existing:
                    # 更新
                    existing.momentum_score = row["momentum_score"]
                    existing.trend_score = row["trend_score"]
                    existing.volatility_score = row["volatility_score"]
                    existing.volume_score = row["volume_score"]
                    existing.capital_flow_score = row["capital_flow_score"]
                    existing.total_score = row["total_score"]
                    existing.rank = row["rank"]
                else:
                    # 新增
                    new_score = FactorScore(
                        code=code,
                        date=trade_date,
                        momentum_score=row["momentum_score"],
                        trend_score=row["trend_score"],
                        volatility_score=row["volatility_score"],
                        volume_score=row["volume_score"],
                        capital_flow_score=row["capital_flow_score"],
                        total_score=row["total_score"],
                        rank=row["rank"]
                    )
                    session.add(new_score)

            session.commit()
            logger.info(f"保存 {len(scores_df)} 只 ETF 的因子得分成功")

        except Exception as e:
            session.rollback()
            logger.error(f"保存因子得分失败: {e}")
            raise
        finally:
            session.close()

    def get_historical_scores(self, code: str, days: int = 30) -> pd.DataFrame:
        """
        获取 ETF 历史因子得分
        参数:
            code: ETF 代码
            days: 获取最近多少天的数据
        返回: DataFrame
        """
        session = get_session()

        try:
            query = session.query(FactorScore).filter(
                FactorScore.code == code
            ).order_by(desc(FactorScore.date)).limit(days)

            data_list = list(query)

            if not data_list:
                return pd.DataFrame()

            # 按日期正序排列
            data_list.reverse()

            data = [{
                "code": d.code,
                "date": d.date,
                "momentum_score": d.momentum_score,
                "trend_score": d.trend_score,
                "volatility_score": d.volatility_score,
                "volume_score": d.volume_score,
                "capital_flow_score": d.capital_flow_score,
                "total_score": d.total_score,
                "rank": d.rank,
            } for d in data_list]

            return pd.DataFrame(data)

        finally:
            session.close()

    def get_factor_details(self, code: str) -> dict:
        """
        获取 ETF 最新的因子详情
        参数:
            code: ETF 代码
        返回: dict，包含各维度得分和详细指标
        """
        # 获取日线数据
        daily_data = self.data_manager.get_daily_data(code)

        if daily_data.empty:
            return None

        # 获取资金流向数据
        capital_flow = self.data_manager.get_capital_flow(code, days=30)

        # 计算因子得分
        factors = self.factor_calculator.calculate_all_factors(daily_data, capital_flow)

        return factors

    def filter_by_criteria(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        根据筛选条件过滤 ETF
        参数:
            df: 包含 ETF 数据的 DataFrame
        返回: 过滤后的 DataFrame
        """
        filtered = df.copy()

        # 筛选综合得分 >= 70 的 ETF
        filtered = filtered[filtered["total_score"] >= 70]

        # 筛选动量因子 >= 60 的 ETF
        filtered = filtered[filtered["momentum_score"] >= 60]

        # 筛选趋势因子 >= 60 的 ETF
        filtered = filtered[filtered["trend_score"] >= 60]

        logger.info(f"筛选后剩余 {len(filtered)} 只 ETF")
        return filtered


if __name__ == "__main__":
    # 测试代码
    from database.models import init_db

    # 初始化数据库
    init_db()

    # 创建选股引擎
    picker = StockPicker()

    # 测试筛选前 20 只 ETF
    print("=" * 50)
    print("测试筛选前 20 只 ETF")
    print("=" * 50)
    top_etfs = picker.pick_top_etfs(top_n=20)

    if not top_etfs.empty:
        print(top_etfs[["rank", "code", "name", "total_score", "momentum_score", "trend_score"]])

        # 测试保存因子得分
        print("\n" + "=" * 50)
        print("测试保存因子得分")
        print("=" * 50)
        picker.save_factor_scores(top_etfs)

        # 测试获取历史得分
        print("\n" + "=" * 50)
        print("测试获取历史得分")
        print("=" * 50)
        if len(top_etfs) > 0:
            code = top_etfs.iloc[0]["code"]
            history = picker.get_historical_scores(code, days=30)
            print(f"ETF {code} 历史得分:")
            print(history)
    else:
        print("没有筛选到 ETF")
