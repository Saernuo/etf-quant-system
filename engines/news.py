"""
ETF 量化交易系统 - 新闻引擎
负责获取新闻并分析对 ETF 的影响
"""
import pandas as pd
from datetime import datetime, date, timedelta
from loguru import logger
from sqlalchemy import desc

from database.models import get_session, News, ETFInfo
from data.fetcher import DataFetcher
from config import NEWS_CONFIG


class NewsEngine:
    """新闻引擎"""

    def __init__(self):
        self.fetcher = DataFetcher()
        self.config = NEWS_CONFIG

    def fetch_and_save_news(self, days: int = 7) -> int:
        """
        获取新闻并保存到数据库
        参数:
            days: 获取最近多少天的新闻
        返回: 保存的新闻数量
        """
        logger.info(f"开始获取最近 {days} 天的新闻...")

        try:
            # 获取财经新闻
            news_df = self.fetcher.get_financial_news()

            if news_df.empty:
                logger.warning("没有获取到新闻数据")
                return 0

            session = get_session()
            saved_count = 0

            try:
                for _, row in news_df.iterrows():
                    # 检查是否已存在
                    existing = session.query(News).filter_by(
                        title=row["title"],
                        pub_time=row["pub_time"]
                    ).first()

                    if existing:
                        continue

                    # 分析新闻影响
                    impact_analysis = self._analyze_news_impact(row["title"], row.get("content", ""))

                    # 创建新闻记录
                    new_news = News(
                        title=row["title"],
                        content=row.get("content", ""),
                        pub_time=row["pub_time"],
                        source=row.get("source", ""),
                        category=impact_analysis["category"],
                        impact_type=impact_analysis["impact_type"],
                        impact_score=impact_analysis["impact_score"],
                        related_sectors=str(impact_analysis["related_sectors"]),
                        summary=impact_analysis["summary"]
                    )
                    session.add(new_news)
                    saved_count += 1

                session.commit()
                logger.info(f"保存 {saved_count} 条新闻成功")

            except Exception as e:
                session.rollback()
                logger.error(f"保存新闻失败: {e}")
                raise
            finally:
                session.close()

            return saved_count

        except Exception as e:
            logger.error(f"获取新闻失败: {e}")
            return 0

    def _analyze_news_impact(self, title: str, content: str) -> dict:
        """
        分析新闻对 ETF 的影响
        参数:
            title: 新闻标题
            content: 新闻内容
        返回: dict，包含影响分析结果
        """
        text = title + " " + content

        # 判断新闻类别
        category = self._classify_news_category(text)

        # 判断影响类型（利好/利空/中性）
        impact_type, impact_score = self._assess_impact(text)

        # 提取相关行业
        related_sectors = self._extract_related_sectors(text)

        # 生成摘要
        summary = self._generate_summary(title, category, impact_type)

        return {
            "category": category,
            "impact_type": impact_type,
            "impact_score": impact_score,
            "related_sectors": related_sectors,
            "summary": summary,
        }

    def _classify_news_category(self, text: str) -> str:
        """
        分类新闻类别
        """
        # 宏观经济
        macro_keywords = ["央行", "货币政策", "GDP", "通胀", "利率", "准备金", "宏观经济", "经济数据"]
        if any(kw in text for kw in macro_keywords):
            return "宏观"

        # 行业政策
        policy_keywords = ["政策", "监管", "法规", "规划", "产业", "行业", "发改委", "证监会"]
        if any(kw in text for kw in policy_keywords):
            return "行业"

        # 资金流向
        capital_keywords = ["北向资金", "外资", "主力", "资金流", "净流入", "净流出"]
        if any(kw in text for kw in capital_keywords):
            return "资金"

        # 市场动态
        market_keywords = ["A股", "大盘", "指数", "涨跌", "成交", "市场"]
        if any(kw in text for kw in market_keywords):
            return "市场"

        return "其他"

    def _assess_impact(self, text: str) -> tuple:
        """
        评估新闻影响
        返回: (影响类型, 影响分数)
        """
        # 利好关键词
        positive_keywords = [
            "利好", "上涨", "增长", "突破", "创新高", "回暖", "复苏",
            "支持", "鼓励", "政策利好", "资金流入", "买入", "推荐"
        ]

        # 利空关键词
        negative_keywords = [
            "利空", "下跌", "下滑", "暴跌", "创新低", "风险", "警告",
            "监管", "限制", "政策收紧", "资金流出", "卖出", "减持"
        ]

        positive_count = sum(1 for kw in positive_keywords if kw in text)
        negative_count = sum(1 for kw in negative_keywords if kw in text)

        if positive_count > negative_count:
            impact_type = "利好"
            impact_score = min(positive_count * 2, 10)
        elif negative_count > positive_count:
            impact_type = "利空"
            impact_score = -min(negative_count * 2, 10)
        else:
            impact_type = "中性"
            impact_score = 0

        return impact_type, impact_score

    def _extract_related_sectors(self, text: str) -> list:
        """
        提取相关新闻行业
        """
        # 行业关键词映射
        sector_keywords = {
            "科技": ["科技", "芯片", "半导体", "人工智能", "AI", "5G", "通信", "软件"],
            "医药": ["医药", "医疗", "生物", "制药", "疫苗", "医疗器械"],
            "消费": ["消费", "食品", "饮料", "家电", "零售", "电商"],
            "金融": ["银行", "证券", "保险", "金融", "券商"],
            "新能源": ["新能源", "光伏", "风电", "锂电", "储能", "碳中和"],
            "军工": ["军工", "国防", "航天", "航空", "兵器"],
            "地产": ["地产", "房地产", "楼市", "房价"],
            "周期": ["钢铁", "煤炭", "有色", "化工", "建材"],
        }

        related_sectors = []
        for sector, keywords in sector_keywords.items():
            if any(kw in text for kw in keywords):
                related_sectors.append(sector)

        return related_sectors

    def _generate_summary(self, title: str, category: str, impact_type: str) -> str:
        """
        生成新闻摘要
        """
        if impact_type == "利好":
            impact_desc = "可能对相关板块产生积极影响"
        elif impact_type == "利空":
            impact_desc = "可能对相关板块产生消极影响"
        else:
            impact_desc = "影响较为中性"

        return f"[{category}] {title}，{impact_desc}"

    def get_latest_news(self, days: int = 7, category: str = None, impact_type: str = None) -> pd.DataFrame:
        """
        获取最新新闻
        参数:
            days: 获取最近多少天的新闻
            category: 新闻类别筛选
            impact_type: 影响类型筛选（利好/利空/中性）
        返回: DataFrame
        """
        session = get_session()

        try:
            # 计算日期范围
            start_date = datetime.now() - timedelta(days=days)

            query = session.query(News).filter(
                News.pub_time >= start_date
            )

            if category:
                query = query.filter(News.category == category)

            if impact_type:
                query = query.filter(News.impact_type == impact_type)

            query = query.order_by(desc(News.pub_time))
            news_list = query.all()

            if not news_list:
                return pd.DataFrame()

            data = [{
                "id": n.id,
                "title": n.title,
                "pub_time": n.pub_time,
                "source": n.source,
                "category": n.category,
                "impact_type": n.impact_type,
                "impact_score": n.impact_score,
                "related_sectors": n.related_sectors,
                "summary": n.summary,
            } for n in news_list]

            return pd.DataFrame(data)

        finally:
            session.close()

    def get_news_impact_on_etf(self, code: str, days: int = 7) -> pd.DataFrame:
        """
        获取对特定 ETF 有影响的新闻
        参数:
            code: ETF 代码
            days: 获取最近多少天的新闻
        返回: DataFrame
        """
        session = get_session()

        try:
            # 获取 ETF 信息
            etf_info = session.query(ETFInfo).filter_by(code=code).first()
            if not etf_info:
                return pd.DataFrame()

            # 获取最近新闻
            start_date = datetime.now() - timedelta(days=days)
            news_list = session.query(News).filter(
                News.pub_time >= start_date
            ).all()

            if not news_list:
                return pd.DataFrame()

            # 筛选相关新闻
            related_news = []
            etf_name = etf_info.name
            etf_type = etf_info.etf_type

            for news in news_list:
                # 检查标题或内容是否包含 ETF 名称或类型
                if etf_name in news.title or etf_name in news.content:
                    related_news.append(news)
                    continue

                # 检查相关行业
                if news.related_sectors and etf_type in news.related_sectors:
                    related_news.append(news)
                    continue

            if not related_news:
                return pd.DataFrame()

            data = [{
                "id": n.id,
                "title": n.title,
                "pub_time": n.pub_time,
                "category": n.category,
                "impact_type": n.impact_type,
                "impact_score": n.impact_score,
                "summary": n.summary,
            } for n in related_news]

            return pd.DataFrame(data)

        finally:
            session.close()

    def get_market_sentiment(self, days: int = 3) -> dict:
        """
        获取市场情绪指标
        参数:
            days: 统计最近多少天的新闻
        返回: dict，包含市场情绪分析
        """
        news_df = self.get_latest_news(days=days)

        if news_df.empty:
            return {
                "sentiment": "中性",
                "score": 0,
                "positive_count": 0,
                "negative_count": 0,
                "neutral_count": 0,
            }

        # 统计利好利空数量
        positive_count = len(news_df[news_df["impact_type"] == "利好"])
        negative_count = len(news_df[news_df["impact_type"] == "利空"])
        neutral_count = len(news_df[news_df["impact_type"] == "中性"])

        # 计算情绪分数
        total_score = news_df["impact_score"].sum()
        avg_score = total_score / len(news_df)

        # 判断整体情绪
        if avg_score > 2:
            sentiment = "乐观"
        elif avg_score > 0:
            sentiment = "偏乐观"
        elif avg_score < -2:
            sentiment = "悲观"
        elif avg_score < 0:
            sentiment = "偏悲观"
        else:
            sentiment = "中性"

        return {
            "sentiment": sentiment,
            "score": avg_score,
            "positive_count": positive_count,
            "negative_count": negative_count,
            "neutral_count": neutral_count,
            "total_news": len(news_df),
        }


if __name__ == "__main__":
    # 测试代码
    from database.models import init_db

    # 初始化数据库
    init_db()

    # 创建新闻引擎
    engine = NewsEngine()

    # 测试获取新闻
    print("=" * 50)
    print("测试获取并保存新闻")
    print("=" * 50)
    saved_count = engine.fetch_and_save_news(days=7)
    print(f"保存了 {saved_count} 条新闻")

    # 测试获取最新新闻
    print("\n" + "=" * 50)
    print("测试获取最新新闻")
    print("=" * 50)
    news = engine.get_latest_news(days=7)
    if not news.empty:
        print(news[["title", "pub_time", "category", "impact_type"]].head(10))

    # 测试市场情绪
    print("\n" + "=" * 50)
    print("测试市场情绪分析")
    print("=" * 50)
    sentiment = engine.get_market_sentiment(days=3)
    for key, value in sentiment.items():
        print(f"{key}: {value}")
