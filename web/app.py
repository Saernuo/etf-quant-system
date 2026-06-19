"""
ETF 量化交易系统 - Web 界面主入口
"""
import sys
import os

# 将项目根目录添加到 Python 路径（解决 Streamlit Cloud 导入问题）
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
import pandas as pd
from datetime import datetime, date, timedelta

# 设置页面配置
st.set_page_config(
    page_title="ETF 量化交易系统",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 导入自定义模块
from database.models import init_db
from data.manager import DataManager
from engines.stock_picker import StockPicker
from engines.signal import SignalEngine
from engines.paper_trading import PaperTradingEngine
from engines.backtest import BacktestEngine
from engines.news import NewsEngine

# 初始化数据库
init_db()

# 侧边栏导航
st.sidebar.title("📈 ETF 量化交易系统")
st.sidebar.markdown("---")

# 导航菜单
page = st.sidebar.radio(
    "功能导航",
    [
        "🏠 系统概览",
        "🔍 ETF 筛选",
        "📊 信号监控",
        "💼 模拟交易",
        "📈 回测分析",
        "📰 新闻舆情",
        "⚙️ 系统设置",
    ]
)

st.sidebar.markdown("---")
st.sidebar.info("💡 提示：每日收盘后更新数据，次日开盘前查看信号")

# ============ 系统概览页面 ============
if page == "🏠 系统概览":
    st.title("🏠 系统概览")

    # 初始化引擎
    data_manager = DataManager()
    paper_engine = PaperTradingEngine()
    signal_engine = SignalEngine()

    # 显示系统状态
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("📊 ETF 总数", len(data_manager.get_all_etfs()))

    with col2:
        account = paper_engine.get_account_info()
        st.metric("💰 总资产", f"{account['total_assets']:,.2f} 元")

    with col3:
        st.metric("📈 持仓数量", account['position_count'])

    with col4:
        st.metric("🎯 可用资金", f"{account['available_capital']:,.2f} 元")

    st.markdown("---")

    # 显示最新信号
    st.subheader("📢 最新交易信号")
    signals = signal_engine.get_latest_signals(days=3)

    if not signals.empty:
        st.dataframe(
            signals[["code", "name", "date", "signal_type", "signal_score", "suggestion"]].head(10),
            use_container_width=True
        )
    else:
        st.info("暂无交易信号")

    st.markdown("---")

    # 显示账户概览
    st.subheader("💼 账户概览")

    col1, col2 = st.columns(2)

    with col1:
        st.write("**收益情况**")
        st.write(f"初始资金：{account['initial_capital']:,.2f} 元")
        st.write(f"总资产：{account['total_assets']:,.2f} 元")
        st.write(f"总收益率：{account['total_return_pct']:.2f}%")
        st.write(f"已实现盈亏：{account['realized_profit']:,.2f} 元")
        st.write(f"未实现盈亏：{account['unrealized_profit']:,.2f} 元")

    with col2:
        st.write("**资金分布**")
        st.write(f"持仓市值：{account['position_value']:,.2f} 元")
        st.write(f"可用资金：{account['available_capital']:,.2f} 元")
        st.write(f"持仓成本：{account['total_cost']:,.2f} 元")

# ============ ETF 筛选页面 ============
elif page == "🔍 ETF 筛选":
    st.title("🔍 ETF 筛选")

    # 初始化引擎
    picker = StockPicker()

    # 筛选条件
    st.sidebar.subheader("筛选条件")
    top_n = st.sidebar.slider("显示前 N 只 ETF", 10, 50, 20)
    etf_type = st.sidebar.selectbox("ETF 类型", ["全部", "宽基", "行业", "主题", "策略"])

    if etf_type == "全部":
        etf_type = None

    # 开始筛选
    if st.sidebar.button("🔍 开始筛选", type="primary"):
        with st.spinner("正在筛选，请稍候..."):
            top_etfs = picker.pick_top_etfs(top_n=top_n, etf_type=etf_type)

            if not top_etfs.empty:
                st.success(f"筛选完成！共 {len(top_etfs)} 只 ETF")

                # 显示结果
                st.dataframe(
                    top_etfs[["rank", "code", "name", "total_score", "momentum_score", "trend_score", "volatility_score", "volume_score"]],
                    use_container_width=True
                )

                # 显示详细分析
                st.markdown("---")
                st.subheader("📊 详细分析")

                selected_etf = st.selectbox(
                    "选择 ETF 查看详细分析",
                    top_etfs["code"].tolist(),
                    format_func=lambda x: f"{x} - {top_etfs[top_etfs['code']==x]['name'].iloc[0]}"
                )

                if selected_etf:
                    etf_data = top_etfs[top_etfs["code"] == selected_etf].iloc[0]

                    col1, col2, col3 = st.columns(3)

                    with col1:
                        st.metric("综合得分", f"{etf_data['total_score']:.2f}")
                        st.metric("动量因子", f"{etf_data['momentum_score']:.2f}")
                        st.metric("趋势因子", f"{etf_data['trend_score']:.2f}")

                    with col2:
                        st.metric("波动因子", f"{etf_data['volatility_score']:.2f}")
                        st.metric("成交量因子", f"{etf_data['volume_score']:.2f}")
                        if etf_data.get('capital_flow_score'):
                            st.metric("资金流向", f"{etf_data['capital_flow_score']:.2f}")

                    with col3:
                        st.write("**投资建议**")
                        if etf_data['total_score'] >= 80:
                            st.success("强烈建议关注，可分批建仓")
                        elif etf_data['total_score'] >= 70:
                            st.info("建议关注，可小仓位试探")
                        else:
                            st.warning("信号较弱，建议观望")
            else:
                st.warning("没有筛选到符合条件的 ETF")

# ============ 信号监控页面 ============
elif page == "📊 信号监控":
    st.title("📊 信号监控")

    # 初始化引擎
    signal_engine = SignalEngine()

    # 筛选条件
    col1, col2, col3 = st.columns(3)

    with col1:
        days = st.selectbox("时间范围", [3, 7, 14, 30], index=1)

    with col2:
        signal_type = st.selectbox("信号类型", ["全部", "买入", "卖出"])
        if signal_type == "买入":
            signal_type = "buy"
        elif signal_type == "卖出":
            signal_type = "sell"
        else:
            signal_type = None

    with col3:
        if st.button("🔄 生成新信号", type="primary"):
            with st.spinner("正在生成信号..."):
                # TODO: 为所有 ETF 生成信号
                st.info("信号生成功能正在开发中...")

    # 显示信号
    signals = signal_engine.get_latest_signals(days=days, signal_type=signal_type)

    if not signals.empty:
        st.dataframe(
            signals[["code", "name", "date", "signal_type", "signal_price", "signal_score", "suggestion"]],
            use_container_width=True
        )

        # 显示信号详情
        st.markdown("---")
        st.subheader("📋 信号详情")

        for _, signal in signals.head(5).iterrows():
            with st.expander(f"{signal['code']} {signal['name']} - {signal['signal_type']} 信号"):
                st.write(f"**日期**: {signal['date']}")
                st.write(f"**价格**: {signal['signal_price']:.3f} 元")
                st.write(f"**得分**: {signal['signal_score']:.2f}")
                st.write(f"**建议**: {signal['suggestion']}")
                st.write(f"**原因**: {signal['signal_reasons']}")
    else:
        st.info("暂无交易信号")

# ============ 模拟交易页面 ============
elif page == "💼 模拟交易":
    st.title("💼 模拟交易")

    # 初始化引擎
    paper_engine = PaperTradingEngine()

    # 显示账户信息
    account = paper_engine.get_account_info()

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("💰 总资产", f"{account['total_assets']:,.2f} 元")

    with col2:
        st.metric("📈 可用资金", f"{account['available_capital']:,.2f} 元")

    with col3:
        st.metric("🎯 持仓数量", account['position_count'])

    with col4:
        st.metric("📊 总收益率", f"{account['total_return_pct']:.2f}%")

    st.markdown("---")

    # 标签页
    tab1, tab2, tab3 = st.tabs(["📊 当前持仓", "📜 交易历史", "⚠️ 风控检查"])

    with tab1:
        st.subheader("当前持仓")

        positions = paper_engine.get_positions(status='holding')

        if not positions.empty:
            # 更新持仓价格
            if st.button("🔄 更新价格"):
                with st.spinner("正在更新..."):
                    paper_engine.update_positions()
                    st.rerun()

            st.dataframe(
                positions[["code", "name", "buy_date", "buy_price", "current_price", "quantity", "profit_loss", "profit_loss_pct"]],
                use_container_width=True
            )
        else:
            st.info("暂无持仓")

    with tab2:
        st.subheader("交易历史")

        days = st.selectbox("显示天数", [7, 14, 30, 60], index=2)
        trades = paper_engine.get_trade_history(days=days)

        if not trades.empty:
            st.dataframe(
                trades[["trade_date", "code", "name", "trade_type", "trade_price", "quantity", "amount", "profit_loss"]],
                use_container_width=True
            )
        else:
            st.info("暂无交易记录")

    with tab3:
        st.subheader("风控检查")

        if st.button("🔍 检查风控"):
            alerts = paper_engine.check_risk_controls()

            if alerts:
                for alert in alerts:
                    if alert["priority"] == "high":
                        st.error(f"⚠️ {alert['code']} {alert['name']}: {alert['reason']}")
                    else:
                        st.warning(f"⚠️ {alert['code']} {alert['name']}: {alert['reason']}")
            else:
                st.success("✅ 所有持仓风控正常")

# ============ 回测分析页面 ============
elif page == "📈 回测分析":
    st.title("📈 回测分析")

    # 初始化引擎
    backtest_engine = BacktestEngine()

    # 回测参数
    st.sidebar.subheader("回测参数")
    code = st.sidebar.text_input("ETF 代码", "510300")
    start_date = st.sidebar.date_input("开始日期", date.today() - timedelta(days=365))
    end_date = st.sidebar.date_input("结束日期", date.today())
    initial_capital = st.sidebar.number_input("初始资金", 100000, 10000000, 100000, step=10000)

    if st.sidebar.button("🚀 开始回测", type="primary"):
        with st.spinner("正在回测，请稍候..."):
            result = backtest_engine.run_backtest(
                code=code,
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d"),
                initial_capital=initial_capital
            )

            if result:
                st.success("回测完成！")

                # 显示回测结果
                col1, col2, col3, col4 = st.columns(4)

                with col1:
                    st.metric("总收益率", f"{result['total_return_pct']:.2f}%")
                    st.metric("年化收益率", f"{result['annual_return_pct']:.2f}%")

                with col2:
                    st.metric("最大回撤", f"{result['max_drawdown_pct']:.2f}%")
                    st.metric("夏普比率", f"{result['sharpe_ratio']:.2f}")

                with col3:
                    st.metric("交易次数", result['total_trades'])
                    st.metric("胜率", f"{result['win_rate']:.2f}%")

                with col4:
                    st.metric("盈亏比", f"{result['profit_loss_ratio']:.2f}")
                    st.metric("总佣金", f"{result['total_commission']:.2f} 元")

                # 显示资金曲线
                st.markdown("---")
                st.subheader("📈 资金曲线")

                import plotly.graph_objects as go

                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=result['daily_records']['date'],
                    y=result['daily_records']['total_assets'],
                    mode='lines',
                    name='总资产'
                ))

                fig.update_layout(
                    xaxis_title="日期",
                    yaxis_title="资产（元）",
                    hovermode='x unified'
                )

                st.plotly_chart(fig, use_container_width=True)

                # 显示交易记录
                st.markdown("---")
                st.subheader("📜 交易记录")

                trades_df = pd.DataFrame(result['trades'])
                if not trades_df.empty:
                    st.dataframe(trades_df, use_container_width=True)
            else:
                st.error("回测失败，请检查数据是否充足")

# ============ 新闻舆情页面 ============
elif page == "📰 新闻舆情":
    st.title("📰 新闻舆情")

    # 初始化引擎
    news_engine = NewsEngine()

    # 侧边栏操作
    if st.sidebar.button("🔄 更新新闻", type="primary"):
        with st.spinner("正在获取最新新闻..."):
            saved_count = news_engine.fetch_and_save_news(days=7)
            st.success(f"成功获取 {saved_count} 条新闻")

    # 显示市场情绪
    st.subheader("🎯 市场情绪")
    sentiment = news_engine.get_market_sentiment(days=3)

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("整体情绪", sentiment['sentiment'])

    with col2:
        st.metric("情绪分数", f"{sentiment['score']:.2f}")

    with col3:
        st.metric("利好新闻", sentiment['positive_count'])

    with col4:
        st.metric("利空新闻", sentiment['negative_count'])

    st.markdown("---")

    # 显示新闻列表
    st.subheader("📰 最新新闻")

    col1, col2 = st.columns(2)

    with col1:
        days = st.selectbox("时间范围", [3, 7, 14], index=1)

    with col2:
        category = st.selectbox("新闻类别", ["全部", "宏观", "行业", "资金", "市场"])
        if category == "全部":
            category = None

    news = news_engine.get_latest_news(days=days, category=category)

    if not news.empty:
        for _, item in news.iterrows():
            with st.expander(f"{item['title']} - {item['pub_time']}"):
                st.write(f"**类别**: {item['category']}")
                st.write(f"**影响**: {item['impact_type']} (分数: {item['impact_score']})")
                st.write(f"**相关行业**: {item['related_sectors']}")
                st.write(f"**摘要**: {item['summary']}")
    else:
        st.info('暂无新闻数据，请先点击"更新新闻"按钮')

# ============ 系统设置页面 ============
elif page == "⚙️ 系统设置":
    st.title("⚙️ 系统设置")

    st.info("⚠️ 系统设置功能正在开发中...")

    st.markdown("---")

    st.subheader("📊 系统状态")

    # 显示数据库状态
    from database.models import get_session, ETFInfo, ETFDailyData, TradingSignal

    session = get_session()

    col1, col2, col3 = st.columns(3)

    with col1:
        etf_count = session.query(ETFInfo).count()
        st.metric("ETF 数量", etf_count)

    with col2:
        data_count = session.query(ETFDailyData).count()
        st.metric("日线数据条数", f"{data_count:,}")

    with col3:
        signal_count = session.query(TradingSignal).count()
        st.metric("交易信号数量", signal_count)

    session.close()

    st.markdown("---")

    st.subheader("🔧 数据更新")

    if st.button("🔄 更新 ETF 列表"):
        with st.spinner("正在更新..."):
            data_manager = DataManager()
            data_manager.update_etf_list()
            st.success("ETF 列表更新完成！")

    if st.button("🔄 更新所有日线数据"):
        with st.spinner("正在更新，这可能需要几分钟..."):
            data_manager = DataManager()
            data_manager.update_all_daily_data()
            st.success("日线数据更新完成！")
