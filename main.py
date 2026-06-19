#!/usr/bin/env python3
"""
ETF 量化交易系统 - 主入口
用法:
    python main.py update      # 更新 ETF 列表和日线数据
    python main.py signals     # 生成交易信号
    python main.py news        # 获取新闻舆情
    python main.py init        # 初始化数据库
    python main.py all         # 执行所有日常操作
"""
import sys
from datetime import datetime
from loguru import logger

from database.models import init_db
from data.manager import DataManager
from engines.signal import SignalEngine
from engines.news import NewsEngine
from engines.stock_picker import StockPicker


def cmd_init():
    """初始化数据库"""
    logger.info("初始化数据库...")
    init_db()
    logger.info("数据库初始化完成")


def cmd_update():
    """更新 ETF 列表和日线数据"""
    data_manager = DataManager()

    # 更新 ETF 列表
    logger.info("更新 ETF 列表...")
    data_manager.update_etf_list()

    # 更新日线数据
    logger.info("更新所有 ETF 日线数据...")
    data_manager.update_all_daily_data()

    logger.info("数据更新完成")


def cmd_signals():
    """生成交易信号"""
    logger.info("生成交易信号...")

    # 先筛选 ETF
    picker = StockPicker()
    top_etfs = picker.pick_top_etfs(top_n=30)

    if top_etfs.empty:
        logger.warning("没有筛选到符合条件的 ETF")
        return

    # 为筛选出的 ETF 生成信号
    signal_engine = SignalEngine()
    codes = top_etfs["code"].tolist()

    saved_count = 0
    for code in codes:
        try:
            signal = signal_engine.generate_signals(code=code)
            if signal:
                signal_engine.save_signal(signal)
                saved_count += 1
        except Exception as e:
            logger.error(f"生成信号失败 {code}: {e}")
            continue

    logger.info(f"信号生成完成，共保存 {saved_count} 个信号")


def cmd_news():
    """获取新闻舆情"""
    logger.info("获取新闻舆情...")
    news_engine = NewsEngine()
    saved_count = news_engine.fetch_and_save_news(days=7)
    logger.info(f"获取并保存了 {saved_count} 条新闻")


def cmd_all():
    """执行所有日常操作"""
    logger.info("=" * 50)
    logger.info(f"开始执行日常任务 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 50)

    cmd_init()
    cmd_update()
    cmd_signals()
    cmd_news()

    logger.info("=" * 50)
    logger.info("所有任务执行完成")
    logger.info("=" * 50)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    command = sys.argv[1]

    commands = {
        "init": cmd_init,
        "update": cmd_update,
        "signals": cmd_signals,
        "news": cmd_news,
        "all": cmd_all,
    }

    if command not in commands:
        print(f"未知命令: {command}")
        print(__doc__)
        sys.exit(1)

    commands[command]()


if __name__ == "__main__":
    main()
