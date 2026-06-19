"""
ETF 量化交易系统 - 数据库模型
"""
from sqlalchemy import create_engine, Column, Integer, String, Float, Date, DateTime, Boolean, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime

from config import DATABASE_URL

# 创建基类
Base = declarative_base()

# ============ ETF 基本信息表 ============
class ETFInfo(Base):
    """ETF 基本信息"""
    __tablename__ = 'etf_info'

    id = Column(Integer, primary_key=True)
    code = Column(String(10), unique=True, nullable=False, index=True)  # ETF 代码
    name = Column(String(50), nullable=False)  # ETF 名称
    etf_type = Column(String(20))  # ETF 类型：宽基、行业、跨境、商品、债券
    fund_manager = Column(String(100))  # 基金经理
    company = Column(String(100))  # 基金公司
    scale = Column(Float)  # 规模（亿元）
    list_date = Column(Date)  # 上市日期
    benchmark = Column(Text)  # 跟踪指数
    is_active = Column(Boolean, default=True)  # 是否活跃
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    def __repr__(self):
        return f"<ETFInfo(code='{self.code}', name='{self.name}')>"


# ============ ETF 日线数据表 ============
class ETFDailyData(Base):
    """ETF 日线行情数据"""
    __tablename__ = 'etf_daily_data'

    id = Column(Integer, primary_key=True)
    code = Column(String(10), nullable=False, index=True)  # ETF 代码
    date = Column(Date, nullable=False, index=True)  # 交易日期
    open = Column(Float)  # 开盘价
    high = Column(Float)  # 最高价
    low = Column(Float)  # 最低价
    close = Column(Float)  # 收盘价
    volume = Column(Float)  # 成交量（手）
    amount = Column(Float)  # 成交额（元）
    change_pct = Column(Float)  # 涨跌幅（%）
    turnover_rate = Column(Float)  # 换手率（%）

    # 唯一约束：同一 ETF 同一日期只能有一条记录
    __table_args__ = (
        {'sqlite_autoincrement': True},
    )

    def __repr__(self):
        return f"<ETFDailyData(code='{self.code}', date='{self.date}', close={self.close})>"


# ============ ETF 资金流向表 ============
class ETFCapitalFlow(Base):
    """ETF 资金流向数据"""
    __tablename__ = 'etf_capital_flow'

    id = Column(Integer, primary_key=True)
    code = Column(String(10), nullable=False, index=True)  # ETF 代码
    date = Column(Date, nullable=False, index=True)  # 日期
    main_net_inflow = Column(Float)  # 主力净流入（元）
    super_large_net = Column(Float)  # 超大单净流入
    large_net = Column(Float)  # 大单净流入
    medium_net = Column(Float)  # 中单净流入
    small_net = Column(Float)  # 小单净流入

    def __repr__(self):
        return f"<ETFCapitalFlow(code='{self.code}', date='{self.date}', main_net={self.main_net_inflow})>"


# ============ 因子得分表 ============
class FactorScore(Base):
    """ETF 因子得分"""
    __tablename__ = 'factor_score'

    id = Column(Integer, primary_key=True)
    code = Column(String(10), nullable=False, index=True)  # ETF 代码
    date = Column(Date, nullable=False, index=True)  # 日期
    momentum_score = Column(Float)  # 动量因子得分
    trend_score = Column(Float)  # 趋势因子得分
    volatility_score = Column(Float)  # 波动因子得分
    volume_score = Column(Float)  # 成交量因子得分
    capital_flow_score = Column(Float)  # 资金流向因子得分
    total_score = Column(Float)  # 综合得分
    rank = Column(Integer)  # 排名

    def __repr__(self):
        return f"<FactorScore(code='{self.code}', date='{self.date}', total={self.total_score})>"


# ============ 交易信号表 ============
class TradingSignal(Base):
    """交易信号"""
    __tablename__ = 'trading_signal'

    id = Column(Integer, primary_key=True)
    code = Column(String(10), nullable=False, index=True)  # ETF 代码
    name = Column(String(50))  # ETF 名称
    date = Column(Date, nullable=False, index=True)  # 信号日期
    signal_type = Column(String(10), nullable=False)  # 信号类型：buy/sell
    signal_price = Column(Float)  # 信号价格
    signal_score = Column(Float)  # 信号评分
    signal_reason = Column(Text)  # 信号原因（JSON 格式）
    suggestion = Column(Text)  # 操作建议
    is_read = Column(Boolean, default=False)  # 是否已读
    created_at = Column(DateTime, default=datetime.now)

    def __repr__(self):
        return f"<TradingSignal(code='{self.code}', type='{self.signal_type}', date='{self.date}')>"


# ============ 模拟交易持仓表 ============
class PaperPosition(Base):
    """模拟交易持仓"""
    __tablename__ = 'paper_position'

    id = Column(Integer, primary_key=True)
    code = Column(String(10), nullable=False, index=True)  # ETF 代码
    name = Column(String(50))  # ETF 名称
    buy_date = Column(Date, nullable=False)  # 买入日期
    buy_price = Column(Float, nullable=False)  # 买入价格
    quantity = Column(Integer, nullable=False)  # 持有数量
    cost_amount = Column(Float, nullable=False)  # 成本金额
    current_price = Column(Float)  # 当前价格
    current_value = Column(Float)  # 当前市值
    profit_loss = Column(Float)  # 盈亏金额
    profit_loss_pct = Column(Float)  # 盈亏比例（%）
    highest_price = Column(Float)  # 持仓期间最高价（用于移动止盈）
    status = Column(String(20), default='holding')  # 状态：holding/sold
    sell_date = Column(Date)  # 卖出日期
    sell_price = Column(Float)  # 卖出价格
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    def __repr__(self):
        return f"<PaperPosition(code='{self.code}', quantity={self.quantity}, status='{self.status}')>"


# ============ 模拟交易记录表 ============
class PaperTrade(Base):
    """模拟交易记录"""
    __tablename__ = 'paper_trade'

    id = Column(Integer, primary_key=True)
    code = Column(String(10), nullable=False, index=True)  # ETF 代码
    name = Column(String(50))  # ETF 名称
    trade_date = Column(Date, nullable=False, index=True)  # 交易日期
    trade_type = Column(String(10), nullable=False)  # 交易类型：buy/sell
    trade_price = Column(Float, nullable=False)  # 交易价格
    quantity = Column(Integer, nullable=False)  # 交易数量
    amount = Column(Float, nullable=False)  # 交易金额
    commission = Column(Float, default=0)  # 佣金
    profit_loss = Column(Float)  # 盈亏（卖出时计算）
    signal_id = Column(Integer)  # 关联的信号 ID
    note = Column(Text)  # 备注
    created_at = Column(DateTime, default=datetime.now)

    def __repr__(self):
        return f"<PaperTrade(code='{self.code}', type='{self.trade_type}', date='{self.trade_date}')>"


# ============ 新闻表 ============
class News(Base):
    """新闻数据"""
    __tablename__ = 'news'

    id = Column(Integer, primary_key=True)
    title = Column(String(200), nullable=False)  # 标题
    content = Column(Text)  # 内容
    source = Column(String(50))  # 来源
    pub_time = Column(DateTime)  # 发布时间
    category = Column(String(20))  # 分类：macro/industry/company/capital
    impact_type = Column(String(20))  # 影响：positive/negative/neutral
    impact_score = Column(Float)  # 影响评分
    related_sectors = Column(Text)  # 相关行业（JSON 数组）
    summary = Column(Text)  # 摘要
    url = Column(String(500))  # 原文链接
    created_at = Column(DateTime, default=datetime.now)

    def __repr__(self):
        return f"<News(title='{self.title[:30]}...', category='{self.category}')>"


# ============ 数据更新日志表 ============
class UpdateLog(Base):
    """数据更新日志"""
    __tablename__ = 'update_log'

    id = Column(Integer, primary_key=True)
    update_type = Column(String(50), nullable=False)  # 更新类型
    status = Column(String(20), nullable=False)  # 状态：success/failed
    message = Column(Text)  # 消息
    start_time = Column(DateTime)  # 开始时间
    end_time = Column(DateTime)  # 结束时间
    records_updated = Column(Integer, default=0)  # 更新记录数

    def __repr__(self):
        return f"<UpdateLog(type='{self.update_type}', status='{self.status}')>"


# ============ 数据库引擎和会话 ============
# 创建引擎
engine = create_engine(DATABASE_URL, echo=False)

# 创建会话工厂
SessionLocal = sessionmaker(bind=engine)


def init_db():
    """初始化数据库，创建所有表"""
    Base.metadata.create_all(bind=engine)
    print("✅ 数据库初始化完成")


def get_session():
    """获取数据库会话"""
    session = SessionLocal()
    try:
        return session
    except Exception as e:
        session.close()
        raise e


# 启动时自动创建表
if __name__ == "__main__":
    init_db()
