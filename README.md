# ETF 量化交易系统

一个基于多因子模型的 A 股 ETF 短线量化交易系统，提供 ETF 筛选、信号生成、模拟交易、策略回测和新闻舆情分析等功能。

## 功能特点

- **多因子量化筛选**：5 维度 15 因子综合评分模型，自动筛选优质 ETF
- **交易信号生成**：基于技术指标和因子得分生成买卖信号
- **模拟交易**：虚拟账户跟踪，支持分批建仓和风控管理
- **策略回测**：历史数据回测，计算夏普比率、最大回撤等指标
- **新闻舆情**：自动获取财经新闻，分析对市场的影响
- **Web 界面**：基于 Streamlit 的交互式界面

## 系统架构

```
etf-quant-system/
├── config.py              # 系统配置
├── main.py                # 主入口脚本
├── requirements.txt       # 依赖包
├── database/
│   └── models.py          # 数据库模型
├── data/
│   ├── fetcher.py         # 数据获取（AKShare）
│   └── manager.py         # 数据管理
├── engines/
│   ├── indicators.py      # 技术指标计算
│   ├── factor.py          # 因子计算
│   ├── stock_picker.py    # ETF 筛选
│   ├── signal.py          # 信号生成
│   ├── risk.py            # 风控管理
│   ├── paper_trading.py   # 模拟交易
│   ├── backtest.py        # 回测引擎
│   └── news.py            # 新闻分析
└── web/
    └── app.py             # Streamlit Web 界面
```

## 安装

```bash
# 安装依赖
pip install -r requirements.txt

# 初始化数据库
python main.py init
```

## 使用方法

### 命令行

```bash
# 更新 ETF 列表和日线数据
python main.py update

# 生成交易信号
python main.py signals

# 获取新闻舆情
python main.py news

# 执行所有日常操作
python main.py all
```

### Web 界面

```bash
# 启动 Web 服务
streamlit run web/app.py
```

访问 http://localhost:8501 查看系统界面。

## 部署到 Streamlit Cloud

1. 将代码推送到 GitHub 仓库
2. 访问 [Streamlit Cloud](https://share.streamlit.io)
3. 点击 "New app"
4. 选择仓库和分支
5. Main file path 填写：`web/app.py`
6. 点击 "Deploy"

## 配置说明

主要配置参数在 `config.py` 中，包括：

- **ETF 筛选条件**：最低成交额、上市天数等
- **因子权重**：5 维度因子权重配置
- **信号阈值**：买卖信号触发条件
- **风控参数**：止损、移动止盈等
- **模拟交易**：初始资金、佣金费率等
- **回测参数**：默认回测周期等

## 交易规则

- 最多同时持有 6 只 ETF
- 单只 ETF 买入金额 3000-10000 元
- 分批建仓：50% / 30% / 20%
- 止损：亏损 5% 触发
- 移动止盈：盈利 5% 激活，从最高点回撤 2% 触发

## 数据源

使用 [AKShare](https://github.com/akfamily/akshare) 获取免费数据：

- ETF 列表和基本信息
- 历史日线数据
- 实时行情数据
- 资金流向数据
- 财经新闻

## 注意事项

- 本系统仅供学习和研究使用，不构成投资建议
- 模拟交易结果不代表实际收益
- 数据来源为第三方，可能存在延迟或错误
- 请根据自己的风险承受能力谨慎决策

## 许可证

MIT License
