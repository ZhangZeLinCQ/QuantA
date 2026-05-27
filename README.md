# QuantA

QuantA 是一个面向 A 股 1 到 2 周持有周期的量化研究工具，第一版聚焦：

- 低吸信号筛选
- 结构化买入原因输出
- 单股票和多股票回测
- 每只股票独立参数寻优
- CSV / Markdown / JSON 结果落盘

本项目当前是规则可解释 MVP，不包含自动下单，也不构成投资建议。

## 快速开始

安装依赖：

```bash
pip install -r requirements.txt
pip install -e .
```

使用本地 K 线目录筛选：

```bash
python -m quanta.cli.screen --kline-dir D:\GitProject\dd\low_absorb_screener4_0\data\kline --top-n 20
```

单只股票回测：

```bash
python -m quanta.cli.backtest --code 600000 --kline-dir D:\GitProject\dd\low_absorb_screener4_0\data\kline
```

逐股参数寻优：

```bash
python -m quanta.cli.optimize --kline-dir D:\GitProject\dd\low_absorb_screener4_0\data\kline --limit 50
```

## 输出

默认输出到 `data/results/`：

- `latest_signals.csv`
- `latest_signals.md`
- `backtest/<run_id>/summary.json`
- `backtest/<run_id>/trades.csv`
- `optimization/per_stock_params.csv`

## 当前策略

第一版实现 `low_absorb`：

- 统计下跌日成交量低分位
- 识别近期地量下跌
- 检查当前缩量、结构未破、均线修复
- 计算参考止损、目标价和盈亏比
- 输出结构化买入原因
- 使用下一交易日开盘价模拟买入/卖出

## 风险边界

- 参数寻优必须关注样本数和验证区间表现。
- 历史回测不代表未来表现。
- 每日信号是研究辅助，不是自动交易指令。

