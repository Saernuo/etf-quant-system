"""
ETF 量化交易系统 - 数据获取模块
使用 AKShare 获取 ETF 数据
"""
import akshare as ak
import pandas as pd
from datetime import datetime, timedelta
from loguru import logger
import time

from config import AKSHARE_CONFIG, ETF_FILTER_CONFIG


class DataFetcher:
    """数据获取器"""

    def __init__(self):
        self.retry_times = AKSHARE_CONFIG["retry_times"]
        self.retry_delay = AKSHARE_CONFIG["retry_delay"]

    def _retry_wrapper(self, func, *args, **kwargs):
        """重试包装器"""
        for i in range(self.retry_times):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                logger.warning(f"第 {i+1} 次尝试失败: {e}")
                if i < self.retry_times - 1:
                    time.sleep(self.retry_delay)
                else:
                    raise

    def get_all_etf_list(self) -> pd.DataFrame:
        """
        获取所有 ETF 列表
        返回: DataFrame，包含 ETF 代码、名称、类型等信息
        """
        logger.info("开始获取 ETF 列表...")

        try:
            # 获取 ETF 列表
            df = self._retry_wrapper(ak.fund_etf_category_sina, symbol="ETF基金")

            # 标准化列名
            df = df.rename(columns={
                "代码": "code",
                "名称": "name",
                "现价": "price",
                "涨跌幅": "change_pct",
            })

            # 只保留需要的列
            df = df[["code", "name"]]

            # 过滤 ETF 类型
            df = self._filter_etf_type(df)

            logger.info(f"获取到 {len(df)} 只 ETF")
            return df

        except Exception as e:
            logger.error(f"获取 ETF 列表失败: {e}")
            raise

    def _filter_etf_type(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        过滤 ETF 类型
        根据配置排除不需要的 ETF
        """
        # 排除包含特定关键词的 ETF
        exclude_keywords = ETF_FILTER_CONFIG["exclude_keywords"]
        for keyword in exclude_keywords:
            df = df[~df["name"].str.contains(keyword, na=False, regex=False)]

        logger.info(f"过滤后剩余 {len(df)} 只 ETF")
        return df

    def get_etf_daily_data(self, code: str, start_date: str = None, end_date: str = None) -> pd.DataFrame:
        """
        获取 ETF 日线数据
        参数:
            code: ETF 代码
            start_date: 开始日期，格式 YYYY-MM-DD
            end_date: 结束日期，格式 YYYY-MM-DD
        返回: DataFrame，包含日线行情数据
        """
        if end_date is None:
            end_date = datetime.now().strftime("%Y%m%d")
        else:
            end_date = end_date.replace("-", "")

        if start_date is None:
            # 默认获取最近 1 年数据
            start_date = (datetime.now() - timedelta(days=365)).strftime("%Y%m%d")
        else:
            start_date = start_date.replace("-", "")

        logger.info(f"获取 ETF {code} 日线数据: {start_date} - {end_date}")

        try:
            # 获取日线数据
            df = self._retry_wrapper(
                ak.fund_etf_hist_sina,
                symbol=code
            )

            # 标准化列名
            df = df.rename(columns={
                "date": "date",
                "open": "open",
                "high": "high",
                "low": "low",
                "close": "close",
                "volume": "volume",
            })

            # 转换日期格式
            df["date"] = pd.to_datetime(df["date"]).dt.date

            # 过滤日期范围
            df = df[(df["date"] >= pd.to_datetime(start_date).date()) &
                    (df["date"] <= pd.to_datetime(end_date).date())]

            # 计算涨跌幅
            df["change_pct"] = df["close"].pct_change() * 100

            # 添加 ETF 代码
            df["code"] = code

            # 排序
            df = df.sort_values("date").reset_index(drop=True)

            logger.info(f"获取到 {len(df)} 条日线数据")
            return df

        except Exception as e:
            logger.error(f"获取 ETF {code} 日线数据失败: {e}")
            raise

    def get_etf_realtime_data(self, code: str) -> dict:
        """
        获取 ETF 实时数据
        参数:
            code: ETF 代码
        返回: dict，包含实时行情
        """
        logger.info(f"获取 ETF {code} 实时数据...")

        try:
            # 获取实时数据
            df = self._retry_wrapper(ak.fund_etf_spot_em)

            # 查找指定 ETF
            etf_data = df[df["代码"] == code]

            if etf_data.empty:
                logger.warning(f"未找到 ETF {code} 的实时数据")
                return None

            etf_data = etf_data.iloc[0]

            result = {
                "code": code,
                "name": etf_data.get("名称", ""),
                "price": float(etf_data.get("最新价", 0)),
                "change_pct": float(etf_data.get("涨跌幅", 0)),
                "volume": float(etf_data.get("成交量", 0)),
                "amount": float(etf_data.get("成交额", 0)),
                "update_time": datetime.now(),
            }

            return result

        except Exception as e:
            logger.error(f"获取 ETF {code} 实时数据失败: {e}")
            return None

    def get_etf_capital_flow(self, code: str) -> pd.DataFrame:
        """
        获取 ETF 资金流向数据
        参数:
            code: ETF 代码
        返回: DataFrame，包含资金流向数据
        """
        logger.info(f"获取 ETF {code} 资金流向数据...")

        try:
            # 获取资金流向数据
            df = self._retry_wrapper(
                ak.stock_individual_fund_flow,
                stock=code,
                market="sh"  # 上海证券交易所
            )

            # 标准化列名
            df = df.rename(columns={
                "日期": "date",
                "主力净流入-净额": "main_net_inflow",
                "超大单净流入-净额": "super_large_net",
                "大单净流入-净额": "large_net",
                "中单净流入-净额": "medium_net",
                "小单净流入-净额": "small_net",
            })

            # 转换日期格式
            df["date"] = pd.to_datetime(df["date"]).dt.date

            # 添加 ETF 代码
            df["code"] = code

            # 只保留需要的列
            columns = ["code", "date", "main_net_inflow", "super_large_net",
                      "large_net", "medium_net", "small_net"]
            df = df[[col for col in columns if col in df.columns]]

            logger.info(f"获取到 {len(df)} 条资金流向数据")
            return df

        except Exception as e:
            logger.error(f"获取 ETF {code} 资金流向数据失败: {e}")
            # 资金流向数据获取失败不影响主流程，返回空 DataFrame
            return pd.DataFrame()

    def get_etf_info(self, code: str) -> dict:
        """
        获取 ETF 详细信息
        参数:
            code: ETF 代码
        返回: dict，包含 ETF 详细信息
        """
        logger.info(f"获取 ETF {code} 详细信息...")

        try:
            # 获取 ETF 基本信息
            df = self._retry_wrapper(ak.fund_etf_category_sina, symbol="ETF基金")

            # 查找指定 ETF
            etf_info = df[df["代码"] == code]

            if etf_info.empty:
                logger.warning(f"未找到 ETF {code} 的信息")
                return None

            etf_info = etf_info.iloc[0]

            result = {
                "code": code,
                "name": etf_info.get("名称", ""),
                "price": float(etf_info.get("现价", 0)),
                "etf_type": self._classify_etf_type(etf_info.get("名称", "")),
            }

            return result

        except Exception as e:
            logger.error(f"获取 ETF {code} 详细信息失败: {e}")
            return None

    def _classify_etf_type(self, name: str) -> str:
        """
        根据名称判断 ETF 类型
        """
        name = name.lower()

        # 宽基 ETF
        if any(keyword in name for keyword in ["沪深300", "中证500", "上证50", "创业板", "科创板", "中证1000"]):
            return "宽基"

        # 行业 ETF
        if any(keyword in name for keyword in ["医药", "消费", "科技", "新能源", "半导体", "芯片", "军工", "金融", "证券", "银行"]):
            return "行业"

        # 跨境 ETF
        if any(keyword in name for keyword in ["纳斯达克", "标普", "日经", "德国", "恒生"]):
            return "跨境"

        # 商品 ETF
        if any(keyword in name for keyword in ["黄金", "白银", "原油", "豆粕", "有色金属"]):
            return "商品"

        # 债券 ETF
        if any(keyword in name for keyword in ["国债", "信用债", "可转债", "利率债"]):
            return "债券"

        return "其他"

    def get_financial_news(self) -> pd.DataFrame:
        """
        获取财经新闻
        返回: DataFrame，包含新闻数据（title, content, pub_time, source）
        """
        logger.info("获取财经新闻...")

        # 尝试多个新闻源
        news_sources = [
            ("stock_news_em", self._fetch_stock_news_em),
            ("news_cctv", self._fetch_news_cctv),
        ]

        for source_name, fetch_func in news_sources:
            try:
                df = self._retry_wrapper(fetch_func)
                if not df.empty:
                    logger.info(f"从 {source_name} 获取到 {len(df)} 条财经新闻")
                    return df
            except Exception as e:
                logger.warning(f"从 {source_name} 获取新闻失败: {e}")
                continue

        logger.error("所有新闻源均失败")
        return pd.DataFrame()

    def _fetch_stock_news_em(self) -> pd.DataFrame:
        """从东方财富获取股票新闻"""
        df = ak.stock_news_em()

        # 标准化列名
        df = df.rename(columns={
            "新闻标题": "title",
            "新闻内容": "content",
            "发布时间": "pub_time",
            "文章来源": "source",
        })

        # 转换时间格式
        df["pub_time"] = pd.to_datetime(df["pub_time"])

        # 只保留需要的列
        columns = ["title", "content", "pub_time", "source"]
        df = df[[col for col in columns if col in df.columns]]

        # 填充缺失值
        df["content"] = df["content"].fillna("")
        df["source"] = df["source"].fillna("东方财富")

        # 只保留最近 7 天的新闻
        cutoff_date = datetime.now() - timedelta(days=7)
        df = df[df["pub_time"] >= cutoff_date]

        return df

    def _fetch_news_cctv(self) -> pd.DataFrame:
        """从央视新闻获取新闻（备用源）"""
        # 获取最近 3 天的央视新闻
        news_list = []
        for days_ago in range(3):
            try:
                news_date = (datetime.now() - timedelta(days=days_ago)).strftime("%Y%m%d")
                df = ak.news_cctv(date=news_date)

                if not df.empty:
                    for _, row in df.iterrows():
                        news_list.append({
                            "title": row.get("title", ""),
                            "content": row.get("content", ""),
                            "pub_time": pd.to_datetime(row.get("date", news_date)),
                            "source": "央视新闻",
                        })
            except Exception as e:
                logger.warning(f"获取 {days_ago} 天前新闻失败: {e}")
                continue

        if news_list:
            return pd.DataFrame(news_list)
        return pd.DataFrame()

    def get_northbound_capital_flow(self) -> pd.DataFrame:
        """
        获取北向资金流向数据
        返回: DataFrame，包含北向资金流向
        """
        logger.info("获取北向资金流向数据...")

        try:
            # 获取北向资金数据
            df = self._retry_wrapper(ak.stock_hsgt_north_net_flow_in_em)

            # 标准化列名
            df = df.rename(columns={
                "日期": "date",
                "当日净流入": "net_inflow",
            })

            # 转换日期格式
            df["date"] = pd.to_datetime(df["date"]).dt.date

            # 只保留最近的数据
            df = df.sort_values("date", ascending=False).head(30)

            logger.info(f"获取到 {len(df)} 条北向资金数据")
            return df

        except Exception as e:
            logger.error(f"获取北向资金流向数据失败: {e}")
            return pd.DataFrame()


if __name__ == "__main__":
    # 测试代码
    fetcher = DataFetcher()

    # 测试获取 ETF 列表
    print("=" * 50)
    print("测试获取 ETF 列表")
    print("=" * 50)
    etf_list = fetcher.get_all_etf_list()
    print(etf_list.head(10))

    # 测试获取单只 ETF 日线数据
    print("\n" + "=" * 50)
    print("测试获取 ETF 日线数据（510300 沪深300ETF）")
    print("=" * 50)
    daily_data = fetcher.get_etf_daily_data("510300", "2024-01-01", "2026-06-17")
    print(daily_data.head(10))

    # 测试获取 ETF 实时数据
    print("\n" + "=" * 50)
    print("测试获取 ETF 实时数据")
    print("=" * 50)
    realtime_data = fetcher.get_etf_realtime_data("510300")
    print(realtime_data)
