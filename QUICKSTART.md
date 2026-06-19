# ETF 量化交易系统 - 快速开始指南

## 🚀 5 分钟快速启动

### 步骤 1: 初始化系统

```bash
cd /root/.coze/agents/7652018557588472091/workspace/etf-quant-system
python main.py init
```

### 步骤 2: 更新 ETF 列表

```bash
python main.py etf-list
```

### 步骤 3: 更新所有数据

```bash
python main.py update
```

这会更新：
- 所有 ETF 的日线数据
- 资金流向数据
- 新闻舆情数据

### 步骤 4: 生成交易信号

```bash
python main.py signals
```

### 步骤 5: 启动 Web 界面

```bash
streamlit run web/app.py
```

浏览器会自动打开 `http://localhost:8501`

---

## 📊 查看结果

### 1. 概览页面

查看系统状态和今日信号摘要。

### 2. ETF 筛选页面

查看多因子评分排名前 50 的 ETF。

### 3. 信号监控页面

查看系统生成的买入/卖出信号。

### 4. 模拟交易页面

查看账户信息和持仓情况。

### 5. 回测分析页面

测试策略的历史表现。

---

## 🔄 每日流程

### 收盘后（15:00 - 16:00）

```bash
# 更新数据
python main.py update

# 生成信号
python main.py signals
```

### 开盘前（09:00 - 09:25）

1. 打开 Web 界面
2. 查看 "信号监控" 页面
3. 查看 "新闻舆情" 页面
4. 制定今日交易计划

---

## ⚙️ 常用命令

```bash
# 初始化数据库
python main.py init

# 更新 ETF 列表
python main.py etf-list

# 更新所有数据
python main.py update

# 生成交易信号
python main.py signals

# 获取新闻舆情
python main.py news

# 执行所有任务
python main.py all

# 启动 Web 界面
streamlit run web/app.py
```

---

## 📁 重要文件

- `database/etf_quant.db` - 数据库文件（44MB）
- `logs/app.log` - 应用日志
- `config.py` - 配置文件（可调整参数）

---

## 🎯 下一步

1. **熟悉 Web 界面**: 浏览所有 7 个页面
2. **调整参数**: 编辑 `config.py` 调整因子权重和信号阈值
3. **回测验证**: 使用 "回测分析" 页面测试策略效果
4. **模拟交易**: 在 "模拟交易" 页面记录交易，验证策略

---

## ❓ 常见问题

**Q: 数据更新失败怎么办？**  
A: AKShare 数据源可能暂时不可用，稍后重试即可。

**Q: 信号数量很少正常吗？**  
A: 正常。系统采用严格的多因子筛选，通常每天只有几个信号。

**Q: 如何修改止损线？**  
A: 编辑 `config.py`，修改 `RISK_CONFIG["stop_loss_pct"]`。

**Q: Web 界面打不开？**  
A: 检查是否在其他终端启动了 Streamlit，或尝试更换端口：
```bash
streamlit run web/app.py --server.port=8502
```

---

## 📚 更多文档

- `README.md` - 完整项目说明
- `DEPLOYMENT.md` - 部署到 Streamlit Cloud
- `PROJECT_SUMMARY.md` - 项目完成总结

---

**开始你的量化投资之旅吧！** 📈
