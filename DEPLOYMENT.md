# ETF 量化交易系统 - 部署指南

本指南介绍如何将 ETF 量化交易系统部署到 Streamlit Cloud。

## 目录

- [部署前准备](#部署前准备)
- [Streamlit Cloud 部署](#streamlit-cloud-部署)
- [本地部署](#本地部署)
- [日常使用流程](#日常使用流程)
- [常见问题](#常见问题)

---

## 部署前准备

### 1. 确保项目文件完整

项目应包含以下核心文件：

```
etf-quant-system/
├── main.py                 # CLI 入口
├── config.py               # 配置文件
├── requirements.txt        # Python 依赖
├── README.md              # 项目说明
├── .gitignore             # Git 忽略文件
├── .streamlit/
│   └── config.toml        # Streamlit 配置
├── data/
│   ├── fetcher.py         # 数据获取
│   └── manager.py         # 数据管理
├── database/
│   └── models.py          # 数据库模型
├── engines/
│   ├── indicators.py      # 技术指标
│   ├── factor.py          # 因子计算
│   ├── signal.py          # 信号生成
│   ├── risk.py            # 风险管理
│   ├── paper_trading.py   # 模拟交易
│   ├── backtest.py        # 回测引擎
│   └── news.py            # 新闻分析
└── web/
    └── app.py             # Streamlit Web 界面
```

### 2. 测试本地运行

在部署前，确保系统可以在本地正常运行：

```bash
# 初始化数据库
python main.py init

# 更新 ETF 列表
python main.py etf-list

# 更新所有数据（日线数据、资金流向、新闻）
python main.py update

# 生成交易信号
python main.py signals

# 启动 Web 界面
streamlit run web/app.py
```

如果以上命令都能成功执行，说明系统可以部署。

### 3. 检查 requirements.txt

确保 `requirements.txt` 包含所有必需的依赖：

```txt
streamlit==1.58.0
akshare>=1.14.0
pandas>=2.0.0
numpy>=1.24.0
SQLAlchemy>=2.0.0
plotly>=5.18.0
loguru>=0.7.0
TA-Lib>=0.4.28
python-dateutil>=2.8.0
pytz>=2023.3
```

**注意**：TA-Lib 需要系统安装 C 语言库。Streamlit Cloud 已预装 TA-Lib，无需额外配置。

---

## Streamlit Cloud 部署

### 步骤 1: 上传代码到 GitHub

1. 在 GitHub 创建新仓库（例如：`etf-quant-system`）

2. 初始化本地 Git 仓库并推送代码：

```bash
cd etf-quant-system
git init
git add .
git commit -m "Initial commit: ETF 量化交易系统"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/etf-quant-system.git
git push -u origin main
```

3. 确保 `.gitignore` 已配置，避免上传不必要的文件：
   - 数据库文件（`*.db`）
   - 日志文件（`logs/`）
   - 虚拟环境（`venv/`）
   - IDE 配置（`.vscode/`, `.idea/`）

### 步骤 2: 部署到 Streamlit Cloud

1. 访问 [Streamlit Cloud](https://share.streamlit.io/)

2. 使用 GitHub 账号登录

3. 点击 "New app"

4. 配置应用：
   - **Repository**: 选择你的 `etf-quant-system` 仓库
   - **Branch**: `main`
   - **Main file path**: `web/app.py`
   - **App URL**: 自定义应用名称（例如：`etf-quant`）

5. 点击 "Deploy"

6. 等待部署完成（通常需要 2-5 分钟）

### 步骤 3: 初始化云端数据库

部署完成后，首次使用需要初始化数据库：

**方法 1: 通过 Web 界面**

1. 访问你的 Streamlit 应用（例如：`https://etf-quant.streamlit.app/`）

2. 进入 "系统设置" 页面

3. 点击 "初始化数据库" 按钮

4. 等待初始化完成

**方法 2: 通过 Streamlit Cloud 控制台**

如果 Web 界面无法访问，可以在 Streamlit Cloud 控制台查看日志，确认数据库初始化是否成功。

### 步骤 4: 配置定时任务（可选）

Streamlit Cloud 不支持原生的定时任务（cron jobs）。有以下替代方案：

#### 方案 A: 手动更新（推荐新手）

每个交易日收盘后（15:00 之后），手动执行以下步骤：

1. 访问 Web 应用
2. 进入 "系统设置" 页面
3. 点击 "更新 ETF 列表"
4. 点击 "更新日线数据"
5. 点击 "生成交易信号"
6. 查看 "信号监控" 页面

#### 方案 B: 使用外部定时任务服务

使用 GitHub Actions、Zapier 或其他定时任务服务，定期调用 API 触发数据更新。

示例 GitHub Actions 配置（`.github/workflows/daily-update.yml`）：

```yaml
name: Daily ETF Data Update

on:
  schedule:
    - cron: '0 8 * * 1-5'  # UTC 时间 08:00，对应北京时间 16:00
  workflow_dispatch:  # 允许手动触发

jobs:
  update-data:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.13'
      
      - name: Install dependencies
        run: |
          pip install -r requirements.txt
      
      - name: Update ETF data
        run: |
          python main.py init
          python main.py etf-list
          python main.py update
          python main.py signals
```

**注意**：GitHub Actions 方案需要修改代码，将数据库从本地 SQLite 改为云端数据库（如 PostgreSQL）。这需要额外的配置工作。

---

## 本地部署

如果你更喜欢在本地运行系统，可以按照以下步骤操作。

### 步骤 1: 安装 Python 环境

```bash
# 安装 Python 3.13（如果尚未安装）
# macOS
brew install python@3.13

# Ubuntu/Debian
sudo apt-get install python3.13

# Windows
# 从 https://www.python.org/downloads/ 下载安装
```

### 步骤 2: 创建虚拟环境

```bash
cd etf-quant-system
python3.13 -m venv venv
source venv/bin/activate  # macOS/Linux
# 或
venv\Scripts\activate  # Windows
```

### 步骤 3: 安装依赖

```bash
pip install -r requirements.txt
```

**注意**：TA-Lib 需要系统安装 C 语言库：

```bash
# macOS
brew install ta-lib

# Ubuntu/Debian
sudo apt-get install ta-lib

# Windows
# 下载预编译的 wheel 文件：
# https://www.lfd.uci.edu/~gohlke/pythonlibs/#ta-lib
```

### 步骤 4: 初始化系统

```bash
# 初始化数据库
python main.py init

# 更新 ETF 列表
python main.py etf-list

# 更新所有数据
python main.py update

# 生成交易信号
python main.py signals
```

### 步骤 5: 启动 Web 界面

```bash
streamlit run web/app.py
```

浏览器会自动打开 `http://localhost:8501`。

### 步骤 6: 设置定时任务（可选）

创建定时任务脚本 `daily_update.sh`：

```bash
#!/bin/bash
cd /path/to/etf-quant-system
source venv/bin/activate
python main.py update
python main.py signals
```

设置 cron 定时任务（每个交易日 16:00 执行）：

```bash
crontab -e
```

添加以下行：

```
0 16 * * 1-5 /path/to/daily_update.sh >> /path/to/logs/daily_update.log 2>&1
```

---

## 日常使用流程

### 交易日流程

#### 收盘后（15:00 - 16:00）

1. **更新数据**
   ```bash
   python main.py update
   ```
   或点击 Web 界面 "系统设置" → "更新日线数据"

2. **生成信号**
   ```bash
   python main.py signals
   ```
   或点击 Web 界面 "系统设置" → "生成交易信号"

3. **查看信号**
   - 访问 "信号监控" 页面
   - 查看今日买入/卖出信号
   - 阅读信号原因和操作建议

#### 开盘前（09:00 - 09:25）

1. **查看隔夜信息**
   - 访问 "新闻舆情" 页面
   - 查看影响持仓 ETF 的新闻

2. **检查模拟交易**
   - 访问 "模拟交易" 页面
   - 查看当前持仓
   - 确认待执行订单

3. **制定交易计划**
   - 根据信号和新闻，决定今日操作
   - 记录计划买入/卖出的 ETF 和价格

#### 交易时间（09:30 - 15:00）

1. **执行交易**
   - 按照计划在实际券商账户下单
   - 在 "模拟交易" 页面记录交易

2. **监控持仓**
   - 查看实时行情
   - 关注止损/止盈触发情况

### 周末流程

1. **回测分析**
   - 访问 "回测分析" 页面
   - 测试不同参数的策略效果
   - 优化因子权重

2. **系统维护**
   - 检查日志文件，排查异常
   - 清理过期数据（可选）

---

## 常见问题

### Q1: Streamlit Cloud 部署失败

**问题**: 部署时出现 "ModuleNotFoundError"

**解决**:
- 检查 `requirements.txt` 是否包含所有依赖
- 确保 TA-Lib 版本正确（`TA-Lib>=0.4.28`）
- 查看 Streamlit Cloud 控制台的部署日志

### Q2: 数据库初始化失败

**问题**: 点击 "初始化数据库" 后报错

**解决**:
- 检查数据库文件权限
- 删除旧的 `database/etf_quant.db` 文件，重新初始化
- 查看日志文件 `logs/app.log` 获取详细错误信息

### Q3: 数据更新失败

**问题**: "更新日线数据" 时部分 ETF 失败

**解决**:
- AKShare 数据源可能暂时不可用，稍后重试
- 检查网络连接
- 查看日志，确认是哪些 ETF 失败（通常是新上市或停牌的 ETF）

### Q4: 信号生成数量过少

**问题**: 只生成了几个信号

**解决**:
- 这是正常的，系统采用严格的多因子筛选
- 检查 `config.py` 中的 `SIGNAL_CONFIG["buy_threshold"]`，可以适当降低（如 6.5）
- 确保日线数据已更新到最新

### Q5: Web 界面加载缓慢

**问题**: 页面加载需要很长时间

**解决**:
- 首次加载需要查询数据库，可能需要 10-30 秒
- 后续访问会使用缓存，速度会快很多
- 如果仍然很慢，检查数据库文件大小（超过 500MB 可能需要优化）

### Q6: Streamlit Cloud 数据不持久

**问题**: 每次重新部署后数据丢失

**解决**:
- Streamlit Cloud 的容器是临时的，重启后数据会丢失
- 解决方案：
  1. 使用云端数据库（PostgreSQL、MySQL）替代 SQLite
  2. 定期导出数据库文件到本地备份
  3. 使用本地部署方案

### Q7: TA-Lib 安装失败

**问题**: `pip install TA-Lib` 报错

**解决**:

**macOS**:
```bash
brew install ta-lib
pip install TA-Lib
```

**Ubuntu/Debian**:
```bash
sudo apt-get install ta-lib
pip install TA-Lib
```

**Windows**:
```bash
# 下载预编译的 wheel 文件
# https://www.lfd.uci.edu/~gohlke/pythonlibs/#ta-lib
pip install TA_Lib‑0.4.28‑cp313‑cp313‑win_amd64.whl
```

### Q8: 如何修改配置参数

**问题**: 想调整因子权重、信号阈值等参数

**解决**:
- 编辑 `config.py` 文件
- 修改对应的配置项（如 `FACTOR_CONFIG`、`SIGNAL_CONFIG`）
- 重启应用使配置生效

**注意**: 修改配置后，建议先进行回测验证效果。

---

## 技术支持

如果遇到问题无法解决，可以：

1. 查看日志文件 `logs/app.log` 获取详细错误信息
2. 检查 GitHub 仓库的 Issues 页面
3. 参考 AKShare 官方文档：https://akshare.akfamily.xyz/
4. 参考 Streamlit 官方文档：https://docs.streamlit.io/

---

## 附录：系统架构

```
用户
  ↓
Web 界面 (Streamlit)
  ↓
业务引擎层
  ├─ 信号引擎 (signal.py)
  ├─ 因子计算 (factor.py)
  ├─ 风险管理 (risk.py)
  ├─ 模拟交易 (paper_trading.py)
  ├─ 回测引擎 (backtest.py)
  └─ 新闻分析 (news.py)
  ↓
数据管理层
  ├─ 数据获取 (fetcher.py)
  └─ 数据管理 (manager.py)
  ↓
数据存储层
  ├─ SQLite 数据库 (etf_quant.db)
  └─ AKShare 数据源
```

---

**祝你投资顺利！** 📈
